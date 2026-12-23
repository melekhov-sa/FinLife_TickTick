"""
GET /api/v2/stats/money   — деньги за период
GET /api/v2/stats/tasks   — задачи за период
GET /api/v2/stats/events  — события за период
GET /api/v2/stats/habits  — привычки за период

Параметры: period = week | month | quarter | year, offset = 0 (текущий),
−1 (прошлый) … Каждый ответ сравнивает период с тем же отрезком прошлого
и содержит короткие наблюдения (insights). Расчёты — app/application/stats.
"""
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.v2.deps import get_user_id
from app.application.stats.events import event_stats
from app.application.stats.habits import habit_stats
from app.application.stats.money import money_stats
from app.application.stats.period import resolve_period
from app.application.stats.tasks import task_stats
from app.infrastructure.db.session import get_db
from app.utils.clock import today_local

router = APIRouter(prefix="/stats", tags=["stats"])

PeriodParam = Literal["week", "month", "quarter", "year"]
# Назад — не дальше 20 лет (для недель это ~1000 шагов).
_OFFSET = Query(0, ge=-1040, le=0)


@router.get("/money")
def stats_money(
    period: PeriodParam = "month",
    offset: int = _OFFSET,
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    return money_stats(db, account_id, resolve_period(period, offset, today_local()))


@router.get("/tasks")
def stats_tasks(
    period: PeriodParam = "month",
    offset: int = _OFFSET,
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    return task_stats(db, account_id, resolve_period(period, offset, today_local()))


@router.get("/events")
def stats_events(
    period: PeriodParam = "month",
    offset: int = _OFFSET,
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    return event_stats(db, account_id, resolve_period(period, offset, today_local()))


@router.get("/habits")
def stats_habits(
    period: PeriodParam = "month",
    offset: int = _OFFSET,
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    return habit_stats(db, account_id, resolve_period(period, offset, today_local()))
