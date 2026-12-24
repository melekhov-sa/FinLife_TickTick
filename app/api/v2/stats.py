"""
GET /api/v2/stats/money   — деньги за период
GET /api/v2/stats/tasks   — задачи за период
GET /api/v2/stats/events  — события за период
GET /api/v2/stats/habits  — привычки за период

Параметры: period = week | month | quarter | year, offset = 0 (текущий),
−1 (прошлый) … Каждый ответ сравнивает период с тем же отрезком прошлого
и содержит короткие наблюдения (insights). Расчёты — app/application/stats.
"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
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


# ── Модели ответов (из них сайт получает типы — types/openapi.generated.ts) ───

class StatsPeriodOut(BaseModel):
    kind: Literal["week", "month", "quarter", "year"]
    offset: int
    label: str
    prev_label: str
    start: date
    end: date
    to: date
    prev_start: date
    prev_to: date
    is_current: bool
    days_elapsed: int
    days_total: int


class InsightOut(BaseModel):
    tone: Literal["good", "bad", "neutral"]
    text: str


class DayValueOut(BaseModel):
    date: date
    value: float


class _StatsBase(BaseModel):
    period: StatsPeriodOut
    insights: list[InsightOut]


# Деньги

class MoneyTotalsOut(BaseModel):
    income: float
    expense: float
    net: float
    savings_rate: float | None
    prev_income: float
    prev_expense: float
    prev_net: float
    prev_savings_rate: float | None
    avg_income: float | None
    avg_expense: float | None
    avg_periods: int
    per_day_expense: float
    no_spend_days: int


class MoneyForecastOut(BaseModel):
    expense: float
    vs_avg_pct: float | None


class MoneySeriesPointOut(BaseModel):
    label: str
    start: date
    end: date
    income: float | None
    expense: float | None


class MoneyCumulativeOut(BaseModel):
    current: list[float]
    previous: list[float]


class MoneyCategoryOut(BaseModel):
    id: int | None
    title: str
    emoji: str | None
    color: str | None
    amount: float
    share: float
    prev_amount: float
    change: float
    change_pct: float | None


class MoneyMandatoryOut(BaseModel):
    amount: float
    share: float | None
    share_of_income: float | None


class MoneyWeekdayOut(BaseModel):
    day: str
    total: float
    avg: float


class MoneyTopExpenseOut(BaseModel):
    transaction_id: int
    date: date
    amount: float
    description: str
    category: str
    emoji: str | None


class MoneyCapitalOut(BaseModel):
    start: float | None
    end: float | None
    change: float | None
    points: list[DayValueOut]


class MoneyStatsOut(_StatsBase):
    totals: MoneyTotalsOut
    forecast: MoneyForecastOut | None
    series: list[MoneySeriesPointOut]
    cumulative: MoneyCumulativeOut
    calendar: list[DayValueOut]
    categories: list[MoneyCategoryOut]
    income_sources: list[MoneyCategoryOut]
    mandatory: MoneyMandatoryOut | None
    weekdays: list[MoneyWeekdayOut]
    top_expenses: list[MoneyTopExpenseOut]
    capital: MoneyCapitalOut


# Задачи и события — общие разбивки

class CountItemOut(BaseModel):
    id: int | None
    title: str
    emoji: str | None
    count: int
    share: float


class WeekdayCountOut(BaseModel):
    day: str
    count: int


class TaskTotalsOut(BaseModel):
    done: int
    prev_done: int
    one_off: int
    recurring: int
    created: int
    prev_created: int
    on_time_rate: float | None
    prev_on_time_rate: float | None
    with_due: int
    avg_per_day: float
    reschedules: int
    prev_reschedules: int


class OverdueTaskOut(BaseModel):
    task_id: int
    title: str
    due_date: date
    days: int


class TaskOverdueOut(BaseModel):
    count: int
    items: list[OverdueTaskOut]


class RecurringScheduleOut(BaseModel):
    scheduled: int
    done: int
    skipped: int
    missed: int
    rate: float | None


class TaskSeriesPointOut(BaseModel):
    label: str
    start: date
    end: date
    done: int | None
    created: int | None


class HourCountOut(BaseModel):
    hour: int
    count: int


class StreakOut(BaseModel):
    current: int
    best: int


class RescheduleTopOut(BaseModel):
    task_id: int
    title: str
    count: int


class TaskStatsOut(_StatsBase):
    totals: TaskTotalsOut
    overdue: TaskOverdueOut
    recurring_schedule: RecurringScheduleOut
    series: list[TaskSeriesPointOut]
    calendar: list[DayValueOut]
    weekdays: list[WeekdayCountOut]
    hours: list[HourCountOut]
    categories: list[CountItemOut]
    streak: StreakOut
    reschedule_top: list[RescheduleTopOut]


# События

class EventTotalsOut(BaseModel):
    total: int
    past: int
    upcoming: int
    completed: int
    cancelled: int
    compared: int
    prev_compared: int
    free_days: int


class EventSeriesPointOut(BaseModel):
    label: str
    start: date
    end: date
    count: int
    future: bool


class StatsEventItemOut(BaseModel):
    event_id: int
    title: str
    date: date
    time: str | None
    days_until: int
    emoji: str | None
    birthday_age: int | None


class EventStatsOut(_StatsBase):
    totals: EventTotalsOut
    series: list[EventSeriesPointOut]
    calendar: list[DayValueOut]
    weekdays: list[WeekdayCountOut]
    categories: list[CountItemOut]
    upcoming: list[StatsEventItemOut]
    birthdays: list[StatsEventItemOut]


# Привычки

class HabitTotalsOut(BaseModel):
    rate: float | None
    prev_rate: float | None
    done: int
    missed: int
    skipped: int
    perfect_days: int
    habits: int


class HabitRowOut(BaseModel):
    habit_id: int
    title: str
    emoji: str | None
    done: int
    due: int
    skipped: int
    rate: float | None
    prev_rate: float | None
    current_streak: int
    best_streak: int
    archived: bool


class HabitSeriesPointOut(BaseModel):
    label: str
    start: date
    end: date
    rate: float | None
    done: int | None


class HabitDayOut(BaseModel):
    date: date
    value: int
    due: int
    rate: float | None


class WeekdayRateOut(BaseModel):
    day: str
    rate: float | None


class HabitStatsOut(_StatsBase):
    totals: HabitTotalsOut
    habits: list[HabitRowOut]
    series: list[HabitSeriesPointOut]
    calendar: list[HabitDayOut]
    weekdays: list[WeekdayRateOut]

PeriodParam = Literal["week", "month", "quarter", "year"]
# Назад — не дальше 20 лет (для недель это ~1000 шагов).
_OFFSET = Query(0, ge=-1040, le=0)


@router.get("/money", response_model=MoneyStatsOut)
def stats_money(
    period: PeriodParam = "month",
    offset: int = _OFFSET,
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    return money_stats(db, account_id, resolve_period(period, offset, today_local()))


@router.get("/tasks", response_model=TaskStatsOut)
def stats_tasks(
    period: PeriodParam = "month",
    offset: int = _OFFSET,
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    return task_stats(db, account_id, resolve_period(period, offset, today_local()))


@router.get("/events", response_model=EventStatsOut)
def stats_events(
    period: PeriodParam = "month",
    offset: int = _OFFSET,
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    return event_stats(db, account_id, resolve_period(period, offset, today_local()))


@router.get("/habits", response_model=HabitStatsOut)
def stats_habits(
    period: PeriodParam = "month",
    offset: int = _OFFSET,
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    return habit_stats(db, account_id, resolve_period(period, offset, today_local()))
