"""
GET /api/v2/stats/money   — деньги за период
GET /api/v2/stats/money/breakdown — из каких записей сложен показатель «Денег»
GET /api/v2/stats/tasks   — задачи за период
GET /api/v2/stats/events  — события за период
GET /api/v2/stats/habits  — привычки за период

Параметры: period = week | month | quarter | year, offset = 0 (текущий),
−1 (прошлый) … Каждый ответ сравнивает период с тем же отрезком прошлого
и содержит короткие наблюдения (insights). Расчёты — app/application/stats.
"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v2.deps import get_user_id
from app.application.stats.events import event_stats
from app.application.stats.habits import habit_stats
from app.application.stats.money import money_stats
from app.application.stats.money_breakdown import BreakdownError, money_breakdown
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
    # К плану бюджета на весь период — только когда план есть за все месяцы.
    vs_budget_pct: float | None = None


class MoneySeriesPointOut(BaseModel):
    label: str
    start: date
    end: date
    income: float | None
    expense: float | None
    net: float | None          # финансовый результат интервала; будущее — None


class MoneySeriesSummaryOut(BaseModel):
    surplus: int
    deficit: int
    zero: int


class MoneyCumulativeOut(BaseModel):
    current: list[float]
    previous: list[float]
    # Средний темп трёх прошлых периодов с данными — на все дни периода.
    average: list[float] | None = None
    # Бюджетная линия: накопленный план по дням; None — разрыв (месяц без плана).
    budget: list[float | None] | None = None
    budget_months: int = 0
    budget_months_total: int = 0
    budget_total: float | None = None


class MoneySavingsPointOut(BaseModel):
    label: str
    start: date
    end: date
    rate: float | None


class MoneySavingsOut(BaseModel):
    amount: float
    rate: float | None
    prev_amount: float
    prev_rate: float | None
    change: float
    spent_share: float | None
    is_deficit: bool
    points: list[MoneySavingsPointOut]


class MoneySubcategoryOut(BaseModel):
    id: int | None
    title: str
    emoji: str | None
    color: str | None
    own: bool                  # траты на самой статье, без подстатьи
    amount: float
    share: float               # доля от родительской статьи
    prev_amount: float
    change: float
    change_pct: float | None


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
    children: list[MoneySubcategoryOut] = []


class MoneyDriverOut(BaseModel):
    id: int | None
    title: str
    emoji: str | None
    color: str | None
    change: float
    change_pct: float | None


class MoneyDriversOut(BaseModel):
    up: list[MoneyDriverOut]
    down: list[MoneyDriverOut]


class MoneyIncomeSummaryOut(BaseModel):
    sources: int
    top_id: int | None
    top_title: str | None
    top_share: float | None
    without_top: float | None


class MoneyMandatoryOut(BaseModel):
    amount: float
    share: float | None
    share_of_income: float | None
    prev_share: float | None = None
    other_amount: float = 0


class MoneyWeekdayOut(BaseModel):
    day: str
    total: float
    avg: float


class MoneyMaxDayOut(BaseModel):
    date: date
    amount: float
    share: float


class MoneyBehaviourOut(BaseModel):
    per_day: float
    prev_per_day: float
    no_spend_days: int
    prev_no_spend_days: int
    ops_count: int
    prev_ops_count: int
    avg_op: float | None
    prev_avg_op: float | None
    median_op: float | None
    prev_median_op: float | None
    max_day: MoneyMaxDayOut | None


class MoneyCalendarDayOut(BaseModel):
    date: date
    value: float | None        # будущий день — None
    future: bool


class MoneyCalendarSummaryOut(BaseModel):
    no_spend_days: int
    spend_days: int
    max_day: MoneyMaxDayOut | None
    avg: float | None
    above_avg: int
    below_avg: int
    total: float


class MoneyTopExpenseOut(BaseModel):
    transaction_id: int
    date: date
    amount: float
    share: float | None = None
    description: str
    category: str
    emoji: str | None


class MoneyTopSummaryOut(BaseModel):
    total: float
    share: float | None
    rest_total: float
    rest_per_day: float


class MoneyCapitalOut(BaseModel):
    start: float | None
    end: float | None
    change: float | None
    points: list[DayValueOut]


class MoneyCreditWalletOut(BaseModel):
    wallet_id: int
    title: str
    is_archived: bool
    start: float | None
    end: float


class MoneyCreditPointOut(BaseModel):
    date: date
    total: float
    values: list[float]        # по картам — в порядке wallets


class MoneyCreditOut(BaseModel):
    start: float | None
    end: float
    change: float | None
    change_pct: float | None
    wallets: list[MoneyCreditWalletOut]
    points: list[MoneyCreditPointOut]


class MoneyStructureItemOut(BaseModel):
    key: Literal["regular", "savings", "collection", "lent", "credit_overpay", "credit", "borrowed"]
    title: str
    amount: float
    share: float | None        # доля внутри своей группы


class MoneyStructureOut(BaseModel):
    date: date
    assets_total: float
    liabilities_total: float
    net: float
    assets: list[MoneyStructureItemOut]
    liabilities: list[MoneyStructureItemOut]


class MoneyRegularCountsOut(BaseModel):
    done: int
    done_without_op: int
    pending: int
    overdue: int
    skipped: int


class MoneyRegularCategoryOut(BaseModel):
    id: int | None
    title: str
    emoji: str | None
    color: str | None
    plan: float | None
    fact: float
    share: float | None


class MoneyRegularPointOut(BaseModel):
    label: str
    start: date
    end: date
    value: float | None


class MoneyRegularOut(BaseModel):
    configured: bool           # отмечена ли хоть одна статья
    plan: float | None
    fact: float
    share: float | None
    prev_fact: float
    change: float
    change_pct: float | None
    counts: MoneyRegularCountsOut
    overdue_amount: float
    categories: list[MoneyRegularCategoryOut]
    points: list[MoneyRegularPointOut]
    credit_repayment: float
    prev_credit_repayment: float


class MoneyStatsOut(_StatsBase):
    accounting_start: date | None
    totals: MoneyTotalsOut
    forecast: MoneyForecastOut | None
    series: list[MoneySeriesPointOut]
    series_summary: MoneySeriesSummaryOut
    cumulative: MoneyCumulativeOut
    budget_fact: float | None
    budget_plan_to_date: float | None
    savings: MoneySavingsOut
    capital: MoneyCapitalOut
    credit: MoneyCreditOut | None
    structure: MoneyStructureOut | None
    calendar: list[MoneyCalendarDayOut]
    calendar_summary: MoneyCalendarSummaryOut
    categories: list[MoneyCategoryOut]
    expense_drivers: MoneyDriversOut
    income_sources: list[MoneyCategoryOut]
    income_drivers: MoneyDriversOut
    income_summary: MoneyIncomeSummaryOut
    mandatory: MoneyMandatoryOut | None
    weekdays: list[MoneyWeekdayOut]
    behaviour: MoneyBehaviourOut
    regular: MoneyRegularOut
    top_expenses: list[MoneyTopExpenseOut]
    top_summary: MoneyTopSummaryOut


class MoneyBreakdownRowOut(BaseModel):
    kind: Literal["operation", "wallet", "item", "debt", "payment", "day", "group"]
    id: int | None
    date: date | None
    title: str
    subtitle: str | None
    amount: float | None
    operation_type: str | None


class MoneyBreakdownLinkOut(BaseModel):
    """Те же фильтры для раздела «Операции»."""
    operation_type: str | None = None
    category_id: int | None = None
    wallet_id: int | None = None
    date_from: date | None = None
    date_to: date | None = None      # включительно
    budget_dates: bool = False       # даты — по месяцу бюджета


class MoneyBreakdownOut(BaseModel):
    title: str
    subtitle: str
    total: float | None
    count: int
    truncated: bool
    rows: list[MoneyBreakdownRowOut]
    link: MoneyBreakdownLinkOut | None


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


@router.get("/money/breakdown", response_model=MoneyBreakdownOut)
def stats_money_breakdown(
    metric: str = Query(..., max_length=32),
    key: str | None = Query(None, max_length=64),
    kind: Literal["INCOME", "EXPENSE"] | None = None,
    own: bool = False,
    period: PeriodParam = "month",
    offset: int = _OFFSET,
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """Записи, из которых сложен показатель: только просмотр."""
    try:
        return money_breakdown(
            db, account_id, resolve_period(period, offset, today_local()),
            metric, key=key, kind=kind, own=own,
        )
    except BreakdownError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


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
