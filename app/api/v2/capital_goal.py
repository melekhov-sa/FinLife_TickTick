"""
GET    /api/v2/capital-goal  — чистый капитал, его динамика и цель (прогресс, темп, прогноз)
GET    /api/v2/capital-goal/history?period=3m|6m|1y|3y — график капитала за период
PUT    /api/v2/capital-goal  — поставить или изменить цель
DELETE /api/v2/capital-goal  — снять цель

Капитал берётся ровно тот же, что в финансовом блоке дашборда
(`financial_result`), чтобы цифра в цели и цифра на карточке не расходились.
История по дням — app/application/capital_history.py.

Прогресс — доля пути от точки старта к цели:
    (сейчас − старт) / (цель − старт).
Он может быть отрицательным (капитал ушёл ниже старта) и больше 100 %.
Цель может быть и в минусе («выйти из долгов до −100 000»), лишь бы
она была выше старта.
"""
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v2.deps import get_user_id
from app.application.capital_history import capital_on_days, current_capital
from app.infrastructure.db.models import CapitalGoalModel
from app.infrastructure.db.session import get_db
from app.utils.clock import today_local

router = APIRouter()

# Сколько полных месяцев берём в расчёт темпа. Три — компромисс: один месяц
# слишком скачет от крупной покупки, полгода слишком инертны к новой привычке.
PACE_MONTHS = 3
# Сколько дней истории отдаём вместе с карточкой: полгода — период графика
# по умолчанию. «1 мес», «3 мес» и «Полгода» фронт нарезает из неё без
# второго запроса; «Год» и «3 года» — отдельно, /capital-goal/history.
# Считается тем же одним проходом по ленте, что и 90 дней.
CARD_HISTORY_DAYS = 183
# Кнопки периода на карточке: (дней назад, шаг в днях). Шаг растёт с
# периодом, чтобы на маленьком графике было 90–160 точек, а не тысяча.
HISTORY_PERIODS: dict[str, tuple[int, int]] = {
    "3m": (90, 1),
    "6m": (CARD_HISTORY_DAYS, 1),
    "1y": (365, 3),
    "3y": (1095, 7),
}
# Предел суммы: столбец Numeric(14, 2).
_MAX_AMOUNT = Decimal("999999999999")


# ── Schemas ───────────────────────────────────────────────────────────────────

class CapitalGoalIn(BaseModel):
    target_amount: Decimal = Field(ge=-_MAX_AMOUNT, le=_MAX_AMOUNT)
    target_date: date
    # Начать отсчёт заново: старт = сегодняшний капитал.
    restart: bool = False


class CapitalGoalOut(BaseModel):
    target_amount: float
    target_date: date
    start_amount: float
    start_date: date


class CapitalPoint(BaseModel):
    date: date
    value: float


class CapitalGoalState(BaseModel):
    goal: Optional[CapitalGoalOut]
    current_capital: float
    # Изменение капитала: к концу вчерашнего дня, неделю и 30 дней назад.
    delta_day: Optional[float] = None
    delta_week: Optional[float] = None
    delta_month: Optional[float] = None
    history: list[CapitalPoint] = []
    # Темп — средний прирост капитала за последние закрытые месяцы.
    pace_per_month: Optional[float] = None
    pace_months_used: Optional[int] = None
    # Ниже — только когда цель стоит.
    remaining: Optional[float] = None
    progress: Optional[float] = None         # % пути, без обрезки, 1 знак
    progress_pct: Optional[int] = None       # то же, обрезано в 0..100 (для старых клиентов)
    delta_day_pp: Optional[float] = None     # изменение прогресса, п.п.
    delta_week_pp: Optional[float] = None
    delta_month_pp: Optional[float] = None
    days_left: Optional[int] = None
    months_left: Optional[float] = None
    need_per_month: Optional[float] = None
    forecast_date: Optional[date] = None
    on_track: Optional[bool] = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _month_start(d: date, months_back: int) -> date:
    """Первое число месяца, отстоящего на months_back месяцев назад."""
    y, m = d.year, d.month
    for _ in range(months_back):
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return date(y, m, 1)


def _build_state(db: Session, account_id: int, goal: CapitalGoalModel | None) -> CapitalGoalState:
    today = today_local()

    # Все нужные дни — одним проходом по истории.
    pace_end = _month_start(today, 0) - timedelta(days=1)            # конец прошлого месяца
    pace_start = _month_start(today, PACE_MONTHS) - timedelta(days=1)  # конец месяца до окна
    history_days = [today - timedelta(days=k) for k in range(CARD_HISTORY_DAYS, -1, -1)]
    marks = {
        "day": today - timedelta(days=1),
        "week": today - timedelta(days=7),
        "month": today - timedelta(days=30),
    }
    values = capital_on_days(
        db, account_id, [*history_days, *marks.values(), pace_start, pace_end], today,
    )
    capital = values[today]

    def delta(key: str) -> float:
        return float(capital - values[marks[key]])

    pace = float(values[pace_end] - values[pace_start]) / PACE_MONTHS

    state = CapitalGoalState(
        goal=None,
        current_capital=float(capital),
        delta_day=delta("day"),
        delta_week=delta("week"),
        delta_month=delta("month"),
        history=[CapitalPoint(date=d, value=float(values[d])) for d in history_days],
        pace_per_month=pace,
        pace_months_used=PACE_MONTHS,
    )
    if goal is None:
        return state

    target = float(goal.target_amount)
    start = float(goal.start_amount)
    cap = float(capital)
    remaining = target - cap

    # Прогресс от точки старта: пройденный путь / весь путь.
    span = target - start
    if span > 0:
        progress = (cap - start) / span * 100
        pp = {k: delta(k) / span * 100 for k in marks}
    else:
        # Цель была достигнута уже в момент постановки — пути нет.
        progress = 100.0 if cap >= target else 0.0
        pp = {k: 0.0 for k in marks}

    days_left = (goal.target_date - today).days
    months_left = days_left / 30.44 if days_left > 0 else 0.0
    need_per_month = remaining / months_left if months_left > 0 and remaining > 0 else 0.0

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

    state.goal = CapitalGoalOut(
        target_amount=target,
        target_date=goal.target_date,
        start_amount=start,
        start_date=goal.start_date,
    )
    state.remaining = remaining
    state.progress = round(progress, 1)
    state.progress_pct = int(max(0.0, min(100.0, progress)))
    state.delta_day_pp = round(pp["day"], 2)
    state.delta_week_pp = round(pp["week"], 2)
    state.delta_month_pp = round(pp["month"], 2)
    state.days_left = days_left
    state.months_left = round(months_left, 1)
    state.need_per_month = need_per_month
    state.forecast_date = forecast
    state.on_track = on_track
    return state


def _rub(x: Decimal) -> str:
    return f"{int(x):,}".replace(",", " ") + " ₽"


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
    today = today_local()
    if payload.target_date <= today:
        raise HTTPException(status_code=400, detail="Дата цели должна быть в будущем")

    goal = db.query(CapitalGoalModel).filter(CapitalGoalModel.account_id == account_id).first()
    new_start = goal is None or payload.restart
    if new_start:
        # Точку старта фиксируем при постановке цели (или по просьбе — заново).
        start = current_capital(db, account_id, today)
        if payload.target_amount <= start:
            raise HTTPException(
                status_code=400,
                detail=f"Цель должна быть больше текущего капитала — сейчас {_rub(start)}",
            )
    elif payload.target_amount <= goal.start_amount:
        raise HTTPException(
            status_code=400,
            detail=f"Цель должна быть больше суммы на старте — {_rub(goal.start_amount)}",
        )

    if goal is None:
        goal = CapitalGoalModel(
            account_id=account_id,
            target_amount=payload.target_amount,
            target_date=payload.target_date,
            start_amount=start,
            start_date=today,
        )
        db.add(goal)
    else:
        # Правка суммы или срока не сбрасывает прогресс, если не просили.
        goal.target_amount = payload.target_amount
        goal.target_date = payload.target_date
        if payload.restart:
            goal.start_amount = start
            goal.start_date = today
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


@router.get("/capital-goal/history", response_model=list[CapitalPoint])
def get_capital_history(
    period: str = "3m",
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """Капитал на конец дня ровным шагом до сегодня. Запросов к базе столько
    же, сколько за 3 месяца: история считается одним проходом по ленте.

    Считаем каждый день, а отдаём каждый step-й — плюс день максимума и
    день минимума: их суммы подписаны на графике, и шаг не должен прятать
    настоящий пик (иначе максимум за 3 года выходил меньше, чем за 3 месяца).
    """
    if period not in HISTORY_PERIODS:
        raise HTTPException(400, "Период: 3m, 6m, 1y или 3y")
    span, step = HISTORY_PERIODS[period]
    today = today_local()
    first = today - timedelta(days=(span // step) * step)
    every_day = [first + timedelta(days=k) for k in range((today - first).days + 1)]
    values = capital_on_days(db, account_id, every_day, today)
    shown = {today - timedelta(days=k * step) for k in range(span // step + 1)}
    shown.add(max(every_day, key=values.__getitem__))
    shown.add(min(every_day, key=values.__getitem__))
    return [CapitalPoint(date=d, value=float(values[d])) for d in sorted(shown)]
