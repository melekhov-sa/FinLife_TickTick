"""
Аналитика: ручки, которыми ещё пользуются страницы.

GET /api/v2/analytics/productivity — задачи и привычки (страница «Привычки»)
GET /api/v2/analytics/budget-stats — «Статистика бюджета» и панель статьи
GET /api/v2/analytics/savings      — страница «Накопления»

24.12 вместе со страницами «Аналитика», «Прогресс» и «Капитал» удалены их
ручки (monthly-trend, category-breakdown, wallet-balances,
spending-by-weekday, subscriptions-analytics, goals-progress,
month-comparison, activity-feed, tasks-overview, net-worth): всё это теперь
в «Статистике» (/api/v2/stats).
"""
import logging
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Query

logger = logging.getLogger(__name__)
from sqlalchemy import func, case, and_, or_, extract
from sqlalchemy.orm import Session

from app.infrastructure.db.session import get_db
from app.api.v2.deps import get_user_id
from app.infrastructure.db.models import (
    TaskModel, HabitModel, HabitOccurrence,
    WalletBalance, TransactionFeed, CategoryInfo, BudgetLine, BudgetMonth, MandatoryCategory,
    OperationOccurrence, OperationTemplateModel,
)
from app.application.budget_day import BUDGET_DAY
from app.application.occurrence_dates import OP_OCC_DATE
from app.application.occurrence_amount import OP_OCC_AMOUNT
from app.utils.clock import (
    as_utc, local_date, local_midnight, today_local,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


# ── Productivity analytics (tasks + habits) ──────────────────────────────────

def _done_per_day(db: Session, user_id: int, since: date) -> dict[date, int]:
    """Сколько задач закрыто в каждый день (по Москве), начиная с since.

    Недели, месяцы и дни недели считаются из этого в Python: date_trunc и
    extract по completed_at брали их по UTC — задача, закрытая в 00:30
    понедельника по Москве, оказывалась воскресной.
    """
    day = local_date(TaskModel.completed_at)
    rows = (
        db.query(day.label("day"), func.count().label("cnt"))
        .filter(
            TaskModel.account_id == user_id,
            TaskModel.status == "DONE",
            TaskModel.completed_at >= local_midnight(since),
        )
        .group_by(day)
        .all()
    )
    return {date.fromisoformat(str(r.day)): r.cnt for r in rows if r.day}


def _per_week(per_day: dict[date, int]) -> dict[date, int]:
    """Те же счётчики по неделям; ключ — понедельник."""
    weeks: dict[date, int] = {}
    for d, cnt in per_day.items():
        monday = d - timedelta(days=d.weekday())
        weeks[monday] = weeks.get(monday, 0) + cnt
    return weeks


@router.get("/productivity")
def analytics_productivity(
    request: Request,
    db: Session = Depends(get_db),
):
    try:
        return _analytics_productivity_impl(request, db)
    except Exception as exc:
        logger.exception("analytics/productivity failed: %s", exc)
        raise


def _analytics_productivity_impl(request: Request, db: Session):
    user_id = get_user_id(request, db)
    today = today_local()
    d30 = today - timedelta(days=30)
    d7 = today - timedelta(days=7)

    # ── Tasks stats ──
    task_base = db.query(TaskModel).filter(TaskModel.account_id == user_id)

    total_active = task_base.filter(TaskModel.status == "ACTIVE").count()
    total_done_30d = task_base.filter(
        TaskModel.status == "DONE",
        TaskModel.completed_at >= local_midnight(d30),
    ).count()
    total_done_7d = task_base.filter(
        TaskModel.status == "DONE",
        TaskModel.completed_at >= local_midnight(d7),
    ).count()
    overdue = task_base.filter(
        TaskModel.status == "ACTIVE",
        TaskModel.due_date != None,
        TaskModel.due_date < today,
    ).count()

    # Tasks completed per week (last 12 weeks), неделя — по Москве
    w12 = today - timedelta(weeks=12)
    weekly_tasks = [
        {"week": monday.strftime("%d.%m"), "count": cnt}
        for monday, cnt in sorted(_per_week(_done_per_day(db, user_id, w12)).items())
    ]

    # ── Habits stats ──
    habit_ids = [
        h.habit_id for h in
        db.query(HabitModel.habit_id).filter(
            HabitModel.account_id == user_id,
            HabitModel.is_archived == False,
        ).all()
    ]

    habits_total = len(habit_ids)

    habits_today_done = 0
    habits_today_total = 0
    habits_7d_done = 0
    habits_7d_total = 0
    habits_30d_done = 0
    habits_30d_total = 0
    best_streak = 0

    if habit_ids:
        # Today
        habits_today_total = (
            db.query(func.count())
            .select_from(HabitOccurrence)
            .filter(
                HabitOccurrence.account_id == user_id,
                HabitOccurrence.habit_id.in_(habit_ids),
                HabitOccurrence.scheduled_date == today,
            ).scalar() or 0
        )
        habits_today_done = (
            db.query(func.count())
            .select_from(HabitOccurrence)
            .filter(
                HabitOccurrence.account_id == user_id,
                HabitOccurrence.habit_id.in_(habit_ids),
                HabitOccurrence.scheduled_date == today,
                HabitOccurrence.status == "DONE",
            ).scalar() or 0
        )

        # 7d
        habits_7d_total = (
            db.query(func.count())
            .select_from(HabitOccurrence)
            .filter(
                HabitOccurrence.account_id == user_id,
                HabitOccurrence.habit_id.in_(habit_ids),
                HabitOccurrence.scheduled_date >= d7,
                HabitOccurrence.scheduled_date <= today,
            ).scalar() or 0
        )
        habits_7d_done = (
            db.query(func.count())
            .select_from(HabitOccurrence)
            .filter(
                HabitOccurrence.account_id == user_id,
                HabitOccurrence.habit_id.in_(habit_ids),
                HabitOccurrence.scheduled_date >= d7,
                HabitOccurrence.scheduled_date <= today,
                HabitOccurrence.status == "DONE",
            ).scalar() or 0
        )

        # 30d
        habits_30d_total = (
            db.query(func.count())
            .select_from(HabitOccurrence)
            .filter(
                HabitOccurrence.account_id == user_id,
                HabitOccurrence.habit_id.in_(habit_ids),
                HabitOccurrence.scheduled_date >= d30,
                HabitOccurrence.scheduled_date <= today,
            ).scalar() or 0
        )
        habits_30d_done = (
            db.query(func.count())
            .select_from(HabitOccurrence)
            .filter(
                HabitOccurrence.account_id == user_id,
                HabitOccurrence.habit_id.in_(habit_ids),
                HabitOccurrence.scheduled_date >= d30,
                HabitOccurrence.scheduled_date <= today,
                HabitOccurrence.status == "DONE",
            ).scalar() or 0
        )

        best_streak = (
            db.query(func.max(HabitModel.best_streak))
            .filter(HabitModel.habit_id.in_(habit_ids))
            .scalar() or 0
        )

    # Daily habit completion (last 91 days = 13 weeks, covers heatmap)
    d91 = today - timedelta(days=90)
    daily_habits_raw = (
        db.query(
            HabitOccurrence.scheduled_date,
            func.count().label("total"),
            func.sum(case((HabitOccurrence.status == "DONE", 1), else_=0)).label("done"),
        )
        .filter(
            HabitOccurrence.account_id == user_id,
            HabitOccurrence.scheduled_date >= d91,
            HabitOccurrence.scheduled_date <= today,
        )
        .group_by(HabitOccurrence.scheduled_date)
        .order_by(HabitOccurrence.scheduled_date)
        .all()
    )
    daily_habits = [
        {"date": r.scheduled_date.isoformat(), "done": int(r.done), "total": int(r.total)}
        for r in daily_habits_raw
    ]

    # Top habits by streak
    top_habits = []
    if habit_ids:
        rows = (
            db.query(HabitModel.title, HabitModel.current_streak, HabitModel.best_streak, HabitModel.done_count_30d)
            .filter(HabitModel.habit_id.in_(habit_ids))
            .order_by(HabitModel.current_streak.desc())
            .limit(5)
            .all()
        )
        top_habits = [
            {"title": r.title, "current_streak": r.current_streak or 0, "best_streak": r.best_streak or 0, "done_30d": r.done_count_30d or 0}
            for r in rows
        ]

    return {
        "tasks": {
            "active": total_active,
            "done_7d": total_done_7d,
            "done_30d": total_done_30d,
            "overdue": overdue,
            "velocity_7d": round(total_done_7d / 7, 1) if total_done_7d else 0,
            "weekly_trend": weekly_tasks,
        },
        "habits": {
            "total": habits_total,
            "today_done": habits_today_done,
            "today_total": habits_today_total,
            "rate_7d": round(habits_7d_done / habits_7d_total * 100) if habits_7d_total else 0,
            "rate_30d": round(habits_30d_done / habits_30d_total * 100) if habits_30d_total else 0,
            "best_streak": best_streak,
            "daily_chart": daily_habits,
            "top_habits": top_habits,
        },
    }


# ── Budget stats (budget/stats page + category panel) ────────────────────────

_SHORT_MONTHS = {
    1: "Янв", 2: "Фев", 3: "Мар", 4: "Апр", 5: "Май", 6: "Июн",
    7: "Июл", 8: "Авг", 9: "Сен", 10: "Окт", 11: "Ноя", 12: "Дек",
}


def _months_back(today: date, n: int) -> list[tuple[int, int]]:
    """Return list of (year, month) for last n months, oldest first, including today's month."""
    result = []
    for i in range(n - 1, -1, -1):
        m = today.month - i
        y = today.year
        while m <= 0:
            m += 12
            y -= 1
        result.append((y, m))
    return result


@router.get("/budget-stats")
def budget_stats(
    request: Request,
    months: int = Query(6, ge=2, le=24),
    db: Session = Depends(get_db),
):
    user_id = get_user_id(request, db)
    today = today_local()

    # Window for KPI/categories; trend chart always shows 12M for context
    months_window = _months_back(today, months)
    months_12 = _months_back(today, 12)
    cur_month = months_window[-1]

    # Older vs newer halves for trend (split window in two)
    half = max(months // 2, 1)
    months_old = months_window[:half]
    months_new = months_window[half:]

    # Date range covers the larger of window / 12M for the chart
    all_months = months_12 if len(months_12) >= len(months_window) else months_window
    d_start = date(all_months[0][0], all_months[0][1], 1)
    next_m = cur_month[1] % 12 + 1
    next_y = cur_month[0] + (1 if cur_month[1] == 12 else 0)
    d_end = date(next_y, next_m, 1)

    # ── Fact per month per category ───────────────────────────────────────────
    # Бюджетный день: выбранный месяц бюджета или день операции по Москве
    _bdt = BUDGET_DAY
    _yr = extract("year", _bdt)
    _mo = extract("month", _bdt)
    fact_rows = (
        db.query(
            _yr.label("yr"),
            _mo.label("mo"),
            TransactionFeed.category_id,
            TransactionFeed.operation_type,
            func.sum(TransactionFeed.amount).label("total"),
        )
        .filter(
            TransactionFeed.account_id == user_id,
            TransactionFeed.operation_type.in_(["INCOME", "EXPENSE"]),
            _bdt >= d_start,
            _bdt < d_end,
        )
        .group_by(_yr, _mo, TransactionFeed.category_id, TransactionFeed.operation_type)
        .all()
    )

    fact_map: dict = {}
    monthly_totals: dict = {}
    for r in fact_rows:
        y, m = int(r.yr), int(r.mo)
        val = float(r.total)
        key4 = (y, m, r.category_id, r.operation_type)
        fact_map[key4] = fact_map.get(key4, 0.0) + val
        key3 = (y, m, r.operation_type)
        monthly_totals[key3] = monthly_totals.get(key3, 0.0) + val

    # ── Plan per month per category (window months) ───────────────────────────
    plan_conditions = or_(
        *[and_(BudgetMonth.year == y, BudgetMonth.month == m) for y, m in months_window]
    )
    plan_rows = (
        db.query(
            BudgetMonth.year,
            BudgetMonth.month,
            BudgetLine.category_id,
            BudgetLine.kind,
            func.sum(BudgetLine.plan_amount).label("total"),
        )
        .join(BudgetLine, BudgetLine.budget_month_id == BudgetMonth.id)
        .filter(BudgetMonth.account_id == user_id, plan_conditions)
        .group_by(BudgetMonth.year, BudgetMonth.month, BudgetLine.category_id, BudgetLine.kind)
        .all()
    )
    plan_map: dict = {}
    for r in plan_rows:
        plan_map[(r.year, r.month, r.category_id, r.kind)] = float(r.total)

    # ── Плановые операции как источник плана ─────────────────────────────────
    # Ипотека/подписки и т.п. живут плановыми операциями. Семантика плана:
    # план месяца по статье = плановые операции + строка бюджета (строка —
    # «добавка сверху», напр. счёт 100₽ операцией + 300₽ прочих трат строкой
    # = план 400₽). SKIPPED не считаем: пропуск осознанный.
    w_start = date(months_window[0][0], months_window[0][1], 1)
    # По перенесённой дате: план уезжает в тот месяц, куда перенесли.
    _po_yr = extract("year", OP_OCC_DATE)
    _po_mo = extract("month", OP_OCC_DATE)
    po_rows = (
        db.query(
            _po_yr.label("yr"),
            _po_mo.label("mo"),
            OperationTemplateModel.category_id,
            OperationTemplateModel.kind,
            func.sum(OP_OCC_AMOUNT).label("total"),
        )
        .join(
            OperationTemplateModel,
            OperationTemplateModel.template_id == OperationOccurrence.template_id,
        )
        .filter(
            OperationOccurrence.account_id == user_id,
            OperationOccurrence.status != "SKIPPED",
            OP_OCC_DATE >= w_start,
            OP_OCC_DATE < d_end,
            OperationTemplateModel.kind.in_(["INCOME", "EXPENSE"]),
            OperationTemplateModel.category_id != None,  # noqa: E711
            OP_OCC_AMOUNT.isnot(None),
        )
        .group_by(_po_yr, _po_mo, OperationTemplateModel.category_id, OperationTemplateModel.kind)
        .all()
    )
    plan_ops_map: dict = {}
    for r in po_rows:
        key = (int(r.yr), int(r.mo), r.category_id, r.kind)
        plan_ops_map[key] = float(r.total)
        # План = плановые операции + ручная строка бюджета (добавка сверху).
        plan_map[key] = plan_map.get(key, 0.0) + float(r.total)

    # ── Categories ────────────────────────────────────────────────────────────
    cats = (
        db.query(CategoryInfo)
        .filter(
            CategoryInfo.account_id == user_id,
            CategoryInfo.is_archived == False,
            CategoryInfo.is_system == False,
        )
        .all()
    )

    # ── Monthly trend (always 12M for chart context) ──────────────────────────
    monthly_trend = []
    for (y, m) in months_12:
        inc = monthly_totals.get((y, m, "INCOME"), 0.0)
        exp = monthly_totals.get((y, m, "EXPENSE"), 0.0)
        monthly_trend.append({
            "year": y, "month": m,
            "label": f"{_SHORT_MONTHS[m]} '{y % 100:02d}",
            "income": round(inc),
            "expense": round(exp),
            "savings": round(inc - exp),
        })

    # ── KPI — window averages (divide by months with any activity) ────────────
    inc_w = [monthly_totals.get((y, m, "INCOME"), 0.0) for y, m in months_window]
    exp_w = [monthly_totals.get((y, m, "EXPENSE"), 0.0) for y, m in months_window]
    active_inc = sum(1 for v in inc_w if v > 0) or 1
    active_exp = sum(1 for v in exp_w if v > 0) or 1
    avg_inc = sum(inc_w) / active_inc
    avg_exp = sum(exp_w) / active_exp
    avg_sav = avg_inc - avg_exp
    avg_sav_rate = round(avg_sav / avg_inc * 100) if avg_inc else None

    # ── Plan accuracy: коридор ±15% + ручные вердикты, без текущего месяца ────
    from app.application.plan_accuracy import classify as _classify, load_verdicts as _load_verdicts, load_closures as _load_closures
    _verdicts = _load_verdicts(db, user_id)
    _closures = _load_closures(db, user_id)
    _closed_months = [ym for ym in months_window if ym != cur_month]

    acc_ok = acc_miss = acc_pending = 0
    for (y, m) in _closed_months:
        for cat in cats:
            if cat.category_type != "EXPENSE":
                continue
            plan = plan_map.get((y, m, cat.category_id, "EXPENSE"), 0.0)
            if plan <= 0:
                continue
            fact = fact_map.get((y, m, cat.category_id, "EXPENSE"), 0.0)
            st = _classify(plan, fact, _verdicts.get((y, m, cat.category_id)), (y, m, cat.category_id) in _closures)
            if st == "accurate":
                acc_ok += 1
            elif st == "miss":
                acc_miss += 1
            elif st == "pending":
                acc_pending += 1
    _reviewed = acc_ok + acc_miss
    plan_accuracy = round(acc_ok / _reviewed * 100) if _reviewed else None

    # ── Per-category stats ────────────────────────────────────────────────────
    total_exp_w = sum(exp_w)
    total_inc_w = sum(inc_w)

    cat_results = []
    for cat in cats:
        op = cat.category_type

        facts_w = [fact_map.get((y, m, cat.category_id, op), 0.0) for y, m in months_window]
        total_w = sum(facts_w)
        if total_w == 0:
            continue

        # Full-period average: divide only by months that have data
        active_months = sum(1 for f in facts_w if f > 0) or 1
        avg_w = total_w / active_months

        # Short-term average: last 3 months from window, active only
        months_recent = months_window[-3:]
        facts_recent = [fact_map.get((y, m, cat.category_id, op), 0.0) for y, m in months_recent]
        recent_active = sum(1 for f in facts_recent if f > 0)
        avg_recent = sum(facts_recent) / recent_active if recent_active > 0 else avg_w

        # Trend: compare older half vs newer half — only show when both have data
        facts_old = [fact_map.get((y, m, cat.category_id, op), 0.0) for y, m in months_old]
        facts_new = [fact_map.get((y, m, cat.category_id, op), 0.0) for y, m in months_new]
        has_old = any(f > 0 for f in facts_old)
        has_new = any(f > 0 for f in facts_new)
        active_old = sum(1 for f in facts_old if f > 0) or 1
        active_new = sum(1 for f in facts_new if f > 0) or 1
        avg_old = sum(facts_old) / active_old
        avg_new = sum(facts_new) / active_new
        trend_pct = (
            round((avg_new - avg_old) / avg_old * 100)
            if has_old and has_new and avg_old
            else None
        )

        total_ref = total_exp_w if op == "EXPENSE" else total_inc_w
        pct = round(total_w / total_ref * 100) if total_ref else 0

        # Plan accuracy per category (тот же коридор + вердикты, без текущего месяца)
        cat_acc_ok = cat_acc_reviewed = 0
        for (y, m) in _closed_months:
            plan = plan_map.get((y, m, cat.category_id, op), 0.0)
            if plan <= 0:
                continue
            fact = fact_map.get((y, m, cat.category_id, op), 0.0)
            st = _classify(plan, fact, _verdicts.get((y, m, cat.category_id)), (y, m, cat.category_id) in _closures)
            if st == "accurate":
                cat_acc_ok += 1
                cat_acc_reviewed += 1
            elif st == "miss":
                cat_acc_reviewed += 1
        cat_plan_acc = round(cat_acc_ok / cat_acc_reviewed * 100) if cat_acc_reviewed else None

        months_data = [
            {
                "year": y, "month": m,
                "label": f"{_SHORT_MONTHS[m]} '{y % 100:02d}",
                "fact": round(fact_map.get((y, m, cat.category_id, op), 0.0)),
                "plan": round(plan_map.get((y, m, cat.category_id, op), 0.0)),
                "plan_ops": round(plan_ops_map.get((y, m, cat.category_id, op), 0.0)),
            }
            for (y, m) in months_window
        ]

        cat_results.append({
            "category_id": cat.category_id,
            "title": cat.title,
            "kind": op,
            "avg_period": round(avg_w),
            "active_months": active_months,
            "avg_recent": round(avg_recent),
            "recent_months": recent_active if recent_active > 0 else active_months,
            "avg_3m": round(avg_recent),  # compat alias
            "avg_6m": round(avg_w),       # compat alias
            "pct_of_total": pct,
            "pct_of_total_6m": pct,       # compat alias
            "trend_pct": trend_pct,
            "plan_accuracy_6m": cat_plan_acc,
            "months": months_data,
        })

    cat_results.sort(key=lambda x: -x["avg_period"])

    # ── Extra metrics ─────────────────────────────────────────────────────────
    win_start = date(months_window[0][0], months_window[0][1], 1)
    n_win = len(months_window)

    # Financial cushion: liquid SAVINGS (RUB) ÷ average monthly expense
    savings_total = int(
        db.query(func.coalesce(func.sum(WalletBalance.balance), 0))
        .filter(
            WalletBalance.account_id == user_id,
            WalletBalance.is_archived == False,  # noqa: E712
            WalletBalance.currency == "RUB",
            WalletBalance.wallet_type == "SAVINGS",
        ).scalar() or 0
    )
    runway_months = round(savings_total / avg_exp, 1) if avg_exp else None

    # Average expense check + monthly transaction frequency (window)
    exp_tx_count = (
        db.query(func.count(TransactionFeed.amount))
        .filter(
            TransactionFeed.account_id == user_id,
            TransactionFeed.operation_type == "EXPENSE",
            TransactionFeed.occurred_at >= local_midnight(win_start),
            TransactionFeed.occurred_at < local_midnight(d_end),
        ).scalar() or 0
    )
    avg_check = round(total_exp_w / exp_tx_count) if exp_tx_count else None
    tx_per_month = round(exp_tx_count / n_win, 1) if n_win else None

    # Out-of-plan expenses: categories with spend but no budget plan in the window
    out_of_plan_total = 0.0
    out_of_plan_cats = []
    for cat in cats:
        if cat.category_type != "EXPENSE":
            continue
        cat_fact = sum(fact_map.get((y, m, cat.category_id, "EXPENSE"), 0.0) for y, m in months_window)
        cat_plan = sum(plan_map.get((y, m, cat.category_id, "EXPENSE"), 0.0) for y, m in months_window)
        if cat_fact > 0 and cat_plan == 0:
            out_of_plan_total += cat_fact
            out_of_plan_cats.append({"title": cat.title, "avg": round(cat_fact / n_win)})
    out_of_plan_cats.sort(key=lambda x: -x["avg"])
    out_of_plan_avg = round(out_of_plan_total / n_win) if n_win else 0

    # Mandatory vs optional expenses (categories the user flagged as mandatory)
    mandatory_ids = {
        r[0] for r in db.query(MandatoryCategory.category_id)
        .filter(MandatoryCategory.account_id == user_id).all()
    }
    mandatory_avg = 0.0
    for cat in cats:
        if cat.category_type != "EXPENSE" or cat.category_id not in mandatory_ids:
            continue
        cat_fact = sum(fact_map.get((y, m, cat.category_id, "EXPENSE"), 0.0) for y, m in months_window)
        mandatory_avg += cat_fact / n_win if n_win else 0
    mandatory_avg = round(mandatory_avg)
    optional_avg = round(avg_exp) - mandatory_avg
    mandatory_pct_income = round(mandatory_avg / avg_inc * 100) if avg_inc else None
    free_money = round(avg_inc) - mandatory_avg  # доход после обязательных

    return {
        "months": months,
        "kpi": {
            "avg_income": round(avg_inc),
            "avg_expense": round(avg_exp),
            "avg_savings": round(avg_sav),
            "avg_savings_rate": avg_sav_rate,
            "plan_accuracy_expense": plan_accuracy,
            # extra
            "savings_total": savings_total,
            "runway_months": runway_months,
            "avg_check": avg_check,
            "tx_per_month": tx_per_month,
            "exp_tx_count": exp_tx_count,
            # kept for compatibility
            "avg_income_6m": round(avg_inc),
            "avg_expense_6m": round(avg_exp),
            "avg_savings_6m": round(avg_sav),
            "avg_savings_rate_6m": avg_sav_rate,
            "plan_accuracy_expense_6m": plan_accuracy,
            # Точность: коридор ±15% + ручные вердикты; текущий месяц не в расчёте
            "plan_accuracy_pending": acc_pending,
            "plan_accuracy_reviewed": _reviewed,
        },
        "monthly_trend": monthly_trend,
        "categories": cat_results,
        "out_of_plan": {
            "avg": out_of_plan_avg,
            "total": round(out_of_plan_total),
            "categories": out_of_plan_cats[:8],
        },
        "mandatory": {
            "configured": len(mandatory_ids) > 0,
            "mandatory_avg": mandatory_avg,
            "optional_avg": optional_avg,
            "mandatory_pct_income": mandatory_pct_income,
            "free_money": free_money,
        },
    }


# ── Savings report (накопления: взносы vs доход, доходность) ────────────────

@router.get("/savings")
def savings_report(
    request: Request,
    db: Session = Depends(get_db),
):
    """Отчёт по накопительным кошелькам.

    Семантика: TRANSFER на кошелёк — взнос своих денег, INCOME — доход
    (проценты). Доходность = доход за окно / средний баланс (по остаткам
    на конец месяца), в годовых.
    """
    from decimal import Decimal

    user_id = get_user_id(request, db)
    months_window = 12

    wallets = (
        db.query(WalletBalance)
        .filter(
            WalletBalance.account_id == user_id,
            WalletBalance.wallet_type == "SAVINGS",
            WalletBalance.is_archived == False,  # noqa: E712
        )
        .all()
    )
    if not wallets:
        return {"totals": None, "wallets": [], "months": []}

    wallet_ids = [w.wallet_id for w in wallets]
    ops = (
        db.query(TransactionFeed)
        .filter(
            TransactionFeed.account_id == user_id,
            or_(
                TransactionFeed.wallet_id.in_(wallet_ids),
                TransactionFeed.from_wallet_id.in_(wallet_ids),
                TransactionFeed.to_wallet_id.in_(wallet_ids),
            ),
        )
        .order_by(TransactionFeed.occurred_at.desc())
        .all()
    )

    # Метки последних 12 месяцев (старые -> новые) + границы (конец месяца)
    now = datetime.now(timezone.utc)
    month_labels: list[str] = []
    boundaries: list[datetime] = []  # начало СЛЕДУЮЩЕГО месяца = конец текущего
    y, m = now.year, now.month
    for _ in range(months_window):
        month_labels.append(f"{y:04d}-{m:02d}")
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        boundaries.append(datetime(ny, nm, 1, tzinfo=timezone.utc))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    month_labels.reverse()
    boundaries.reverse()

    def wallet_delta(op, wid: int) -> Decimal:
        """Влияние операции на баланс кошелька wid."""
        amt = Decimal(str(op.amount))
        d = Decimal("0")
        if op.operation_type == "INCOME" and op.wallet_id == wid:
            d += amt
        elif op.operation_type == "EXPENSE" and op.wallet_id == wid:
            d -= amt
        elif op.operation_type == "TRANSFER":
            if op.to_wallet_id == wid:
                d += amt
            if op.from_wallet_id == wid:
                d -= amt
        return d

    out_wallets = []
    total_balance = Decimal("0")
    total_income_all = Decimal("0")
    total_income_12m = Decimal("0")
    monthly_income_total = {lbl: Decimal("0") for lbl in month_labels}

    for w in wallets:
        wid = w.wallet_id
        w_ops = [
            op for op in ops
            if op.wallet_id == wid or op.from_wallet_id == wid or op.to_wallet_id == wid
        ]

        income_all = Decimal("0")
        expense_all = Decimal("0")
        contrib_in = Decimal("0")
        contrib_out = Decimal("0")
        monthly = {lbl: {"income": Decimal("0"), "contrib": Decimal("0")} for lbl in month_labels}

        for op in w_ops:
            amt = Decimal(str(op.amount))
            occ = op.occurred_at
            lbl = f"{occ.year:04d}-{occ.month:02d}"
            if op.operation_type == "INCOME" and op.wallet_id == wid:
                income_all += amt
                if lbl in monthly:
                    monthly[lbl]["income"] += amt
                    monthly_income_total[lbl] += amt
            elif op.operation_type == "EXPENSE" and op.wallet_id == wid:
                expense_all += amt
            elif op.operation_type == "TRANSFER":
                if op.to_wallet_id == wid:
                    contrib_in += amt
                    if lbl in monthly:
                        monthly[lbl]["contrib"] += amt
                if op.from_wallet_id == wid:
                    contrib_out += amt
                    if lbl in monthly:
                        monthly[lbl]["contrib"] -= amt

        # Баланс на конец каждого месяца: обратный проход от текущего баланса
        balance_now = Decimal(str(w.balance))
        month_end_balances: list[Decimal] = []
        running = balance_now
        ops_iter = iter(w_ops)  # уже отсортированы по occurred_at desc
        op_cur = next(ops_iter, None)
        for boundary in reversed(boundaries):  # от новых к старым
            while op_cur is not None and as_utc(op_cur.occurred_at) >= boundary:
                running -= wallet_delta(op_cur, wid)
                op_cur = next(ops_iter, None)
            month_end_balances.append(running)
        month_end_balances.reverse()

        income_12m = sum(
            (v["income"] for v in monthly.values()), Decimal("0")
        )
        active_balances = [b for b in month_end_balances if b > 0]
        avg_balance = (
            sum(active_balances, Decimal("0")) / len(active_balances)
            if active_balances else Decimal("0")
        )
        months_active = len(active_balances)
        apy = None
        if avg_balance > 0 and months_active > 0:
            apy = float(
                income_12m / avg_balance * Decimal(12) / Decimal(months_active) * 100
            )

        net_income = income_all - expense_all
        own_money = balance_now - net_income

        total_balance += balance_now
        total_income_all += net_income
        total_income_12m += income_12m

        out_wallets.append({
            "wallet_id": wid,
            "title": w.title,
            "currency": w.currency,
            "balance": float(balance_now),
            "own_money": float(own_money),
            "income_total": float(net_income),
            "income_12m": float(income_12m),
            "contrib_in": float(contrib_in),
            "contrib_out": float(contrib_out),
            "apy": round(apy, 2) if apy is not None else None,
            "monthly": [
                {
                    "month": lbl,
                    "income": float(monthly[lbl]["income"]),
                    "contrib": float(monthly[lbl]["contrib"]),
                }
                for lbl in month_labels
            ],
        })

    # Средневзвешенная доходность портфеля (по балансам)
    weighted = [
        (Decimal(str(w["balance"])), Decimal(str(w["apy"])))
        for w in out_wallets if w["apy"] is not None and w["balance"] > 0
    ]
    portfolio_apy = None
    if weighted:
        total_w = sum((b for b, _ in weighted), Decimal("0"))
        if total_w > 0:
            portfolio_apy = round(float(
                sum((b * r for b, r in weighted), Decimal("0")) / total_w
            ), 2)

    out_wallets.sort(key=lambda x: -x["balance"])
    return {
        "totals": {
            "balance": float(total_balance),
            "income_total": float(total_income_all),
            "income_12m": float(total_income_12m),
            "portfolio_apy": portfolio_apy,
        },
        "months": [
            {"month": lbl, "income": float(monthly_income_total[lbl])}
            for lbl in month_labels
        ],
        "wallets": out_wallets,
    }
