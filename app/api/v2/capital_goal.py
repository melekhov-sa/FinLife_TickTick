"""
GET    /api/v2/capital-goal  — цель по капиталу + расчёт темпа и прогноза
PUT    /api/v2/capital-goal  — поставить или изменить цель
DELETE /api/v2/capital-goal  — снять цель

Капитал берётся ровно тот же, что в финансовом блоке дашборда
(`financial_result`), чтобы цифра в цели и цифра на карточке не расходились.
"""
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.v2.deps import get_user_id
from app.application.dashboard import DashboardService
from app.infrastructure.db.models import CapitalGoalModel, TransactionFeed, WalletBalance
from app.infrastructure.db.session import get_db
from app.utils.clock import today_local

router = APIRouter()

# Сколько полных месяцев берём в расчёт темпа. Три — компромисс: один месяц
# слишком скачет от крупной покупки, полгода слишком инертны к новой привычке.
PACE_MONTHS = 3


# ── Schemas ───────────────────────────────────────────────────────────────────

class CapitalGoalIn(BaseModel):
    target_amount: Decimal = Field(gt=0)
    target_date: date


class CapitalGoalOut(BaseModel):
    target_amount: float
    target_date: date
    start_amount: float
    start_date: date


class CapitalGoalState(BaseModel):
    goal: Optional[CapitalGoalOut]
    current_capital: float
    # Ниже — только когда цель стоит.
    remaining: Optional[float] = None
    progress_pct: Optional[int] = None
    days_left: Optional[int] = None
    months_left: Optional[float] = None
    need_per_month: Optional[float] = None
    pace_per_month: Optional[float] = None
    pace_months_used: Optional[int] = None
    forecast_date: Optional[date] = None
    on_track: Optional[bool] = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _current_capital(db: Session, account_id: int) -> float:
    """Тот же «финансовый результат», что показывает дашборд."""
    state = DashboardService(db).get_fin_state_summary(account_id, today_local())
    return float(state["financial_result"])


def _month_start(d: date, months_back: int) -> date:
    """Первое число месяца, отстоящего на months_back месяцев назад."""
    y, m = d.year, d.month
    for _ in range(months_back):
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return date(y, m, 1)


def _pace_per_month(db: Session, account_id: int, today: date) -> tuple[float, int]:
    """Средний чистый денежный поток за последние полные месяцы.

    Прирост капитала = доходы минус расходы: переводы между кошельками
    капитал не меняют, поэтому в расчёт не идут. Текущий месяц не берём —
    он ещё неполный и занижал бы темп.
    """
    period_start = _month_start(today, PACE_MONTHS)
    period_end = date(today.year, today.month, 1)
    if period_start >= period_end:
        return 0.0, 0

    start_dt = datetime(period_start.year, period_start.month, period_start.day, tzinfo=timezone.utc)
    end_dt = datetime(period_end.year, period_end.month, period_end.day, tzinfo=timezone.utc)

    wallet_ids = [
        w.wallet_id for w in db.query(WalletBalance).filter(
            WalletBalance.account_id == account_id,
            WalletBalance.currency == "RUB",
        ).all()
    ]
    if not wallet_ids:
        return 0.0, 0

    rows = (
        db.query(TransactionFeed.operation_type, func.coalesce(func.sum(TransactionFeed.amount), 0))
        .filter(
            TransactionFeed.account_id == account_id,
            TransactionFeed.currency == "RUB",
            TransactionFeed.wallet_id.in_(wallet_ids),
            TransactionFeed.operation_type.in_(("INCOME", "EXPENSE")),
            TransactionFeed.occurred_at >= start_dt,
            TransactionFeed.occurred_at < end_dt,
        )
        .group_by(TransactionFeed.operation_type)
        .all()
    )
    net = Decimal("0")
    for op_type, total in rows:
        net += Decimal(str(total)) if op_type == "INCOME" else -Decimal(str(total))
    return float(net) / PACE_MONTHS, PACE_MONTHS


def _build_state(db: Session, account_id: int, goal: CapitalGoalModel | None) -> CapitalGoalState:
    capital = _current_capital(db, account_id)
    if goal is None:
        return CapitalGoalState(goal=None, current_capital=capital)

    today = today_local()
    target = float(goal.target_amount)
    start = float(goal.start_amount)
    remaining = target - capital

    # Прогресс считаем от точки старта: пройденный путь / весь путь.
    span = target - start
    if span > 0:
        progress = int(max(0.0, min(100.0, (capital - start) / span * 100)))
    else:
        # Цель уже была достигнута в момент постановки (или ниже старта).
        progress = 100 if capital >= target else 0

    days_left = (goal.target_date - today).days
    months_left = days_left / 30.44 if days_left > 0 else 0.0
    need_per_month = remaining / months_left if months_left > 0 and remaining > 0 else 0.0

    pace, pace_months = _pace_per_month(db, account_id, today)

    forecast: date | None = None
    if remaining <= 0:
        forecast = today
    elif pace > 0:
        months_needed = remaining / pace
        # 3650 дней — предел, дальше прогноз всё равно ни о чём не говорит.
        forecast = today + timedelta(days=min(round(months_needed * 30.44), 3650))

    if remaining <= 0:
        on_track = True
    elif pace <= 0:
        on_track = False
    else:
        on_track = pace >= need_per_month

    return CapitalGoalState(
        goal=CapitalGoalOut(
            target_amount=target,
            target_date=goal.target_date,
            start_amount=start,
            start_date=goal.start_date,
        ),
        current_capital=capital,
        remaining=remaining,
        progress_pct=progress,
        days_left=days_left,
        months_left=round(months_left, 1),
        need_per_month=need_per_month,
        pace_per_month=pace,
        pace_months_used=pace_months,
        forecast_date=forecast,
        on_track=on_track,
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/capital-goal", response_model=CapitalGoalState)
def get_capital_goal(
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    goal = db.query(CapitalGoalModel).filter(CapitalGoalModel.account_id == account_id).first()
    return _build_state(db, account_id, goal)


@router.put("/capital-goal", response_model=CapitalGoalState)
def set_capital_goal(
    payload: CapitalGoalIn,
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    if payload.target_date <= today_local():
        raise HTTPException(status_code=400, detail="Дата цели должна быть в будущем")

    goal = db.query(CapitalGoalModel).filter(CapitalGoalModel.account_id == account_id).first()
    if goal is None:
        # Точку старта фиксируем один раз — при постановке цели.
        goal = CapitalGoalModel(
            account_id=account_id,
            target_amount=payload.target_amount,
            target_date=payload.target_date,
            start_amount=Decimal(str(_current_capital(db, account_id))),
            start_date=today_local(),
        )
        db.add(goal)
    else:
        # Правка суммы или срока не сбрасывает прогресс: старт прежний.
        goal.target_amount = payload.target_amount
        goal.target_date = payload.target_date
    db.commit()
    db.refresh(goal)
    return _build_state(db, account_id, goal)


@router.delete("/capital-goal", status_code=204)
def delete_capital_goal(
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    goal = db.query(CapitalGoalModel).filter(CapitalGoalModel.account_id == account_id).first()
    if goal is not None:
        db.delete(goal)
        db.commit()
    return None
