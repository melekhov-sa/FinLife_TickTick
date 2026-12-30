"""Статистика денег за период — вкладка «Деньги» (docs/statistics/finance.md).

Правила (решения — docs/statistics/open-questions.md):
  • только рубли (В-16); переводы — не доход и не расход, погашение кредита
    тоже перевод (В-1);
  • итоги периода — доходы, расходы, сбережения, статьи, сравнение,
    средние — по месяцу бюджета, как в Бюджете (BUDGET_DAY);
  • дневная аналитика — календарь, дни недели, дни без расходов, самый
    затратный день, дата у крупнейших — по настоящей дате операции (В-6);
  • «в среднем» — три прошлых завершённых периода с данными, назад не
    дальше 12 (В-10);
  • капитал и кредитный долг — история капитала (money_capital.py).

Операции периода и истории берутся несколькими сгруппированными запросами
(их число не растёт с числом операций), дальше — арифметика в Python.
"""
from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.application.budget_day import BUDGET_DAY
from app.application.stats.common import period_dict
from app.application.stats.money_budget import (
    budget_line,
    daily_expense_plan,
    month_plans,
    regular_plan_for,
)
from app.application.stats.money_capital import (
    capital_block,
    credit_block,
    load_capital,
    structure_block,
)
from app.application.stats.money_insights import Snapshot, money_insights
from app.application.stats.money_regular import regular_block, regular_occurrences
from app.application.stats.period import WEEKDAYS_SHORT, Period, as_date, pct_change
from app.infrastructure.db.models import (
    CategoryInfo,
    MandatoryCategory,
    RegularCategory,
    TransactionFeed,
)
from app.utils.clock import local_date, local_date_of, local_midnight

# «В среднем» — столько прошлых периодов с данными; искать их — не дальше HISTORY.
AVG_PERIODS = 3
HISTORY = 12
TOP_N = 5


def _rate(net: float, income: float) -> float | None:
    return round(net / income * 100, 1) if income > 0 else None


def _r(x: float | None) -> float | None:
    return round(x, 2) if x is not None else None


class _Cats:
    """Статьи счёта. Уровней два: третий (если остался со старых времён)
    сворачивается во второй (решение В-15)."""

    def __init__(self, db: Session, account_id: int):
        self.by_id = {
            c.category_id: c
            for c in db.query(CategoryInfo).filter(CategoryInfo.account_id == account_id).all()
        }
        self._chains: dict[int | None, list[int]] = {}

    def chain(self, cid: int | None) -> list[int]:
        """Статья и её родители — снизу вверх."""
        if cid in self._chains:
            return self._chains[cid]
        out: list[int] = []
        cur = cid
        while cur is not None and cur in self.by_id and cur not in out:
            out.append(cur)
            cur = self.by_id[cur].parent_id
        self._chains[cid] = out
        return out

    def top_id(self, cid: int | None) -> int | None:
        ch = self.chain(cid)
        return ch[-1] if ch else None

    def sub_id(self, cid: int | None) -> int | None:
        """Подстатья второго уровня (или None, если операция — на самой статье)."""
        ch = self.chain(cid)
        return ch[-2] if len(ch) >= 2 else None

    def nearest(self, cid: int | None, ids: set[int]) -> int | None:
        """Ближайшая из ids по цепочке «статья → родители»."""
        return next((x for x in self.chain(cid) if x in ids), None)

    def info(self, cid: int | None) -> dict:
        cat = self.by_id.get(cid) if cid is not None else None
        if cat is None:
            return {"id": None, "title": "Без статьи", "emoji": None, "color": None}
        return {"id": cat.category_id, "title": cat.title, "emoji": cat.emoji, "color": cat.color}


def _drivers(rows: list[dict], prev_total: float) -> dict:
    """«Что повлияло»: статьи с наибольшим ростом и снижением."""
    if prev_total <= 0:
        return {"up": [], "down": []}
    pick = ("id", "title", "emoji", "color", "change", "change_pct")
    up = sorted((r for r in rows if r["change"] > 0), key=lambda r: -r["change"])[:3]
    down = sorted((r for r in rows if r["change"] < 0), key=lambda r: r["change"])[:3]
    return {
        "up": [{k: r[k] for k in pick} for r in up],
        "down": [{k: r[k] for k in pick} for r in down],
    }


def money_stats(db: Session, account_id: int, period: Period) -> dict:
    cats = _Cats(db, account_id)
    history_bounds = period.previous_full(HISTORY)       # от ближнего к дальнему
    hist_lo = history_bounds[-1][0]
    base = (
        TransactionFeed.account_id == account_id,
        TransactionFeed.currency == "RUB",
    )
    day = BUDGET_DAY

    # ── Итоги по дням бюджета — за всю историю (средние, тенденции, рекорды) ─
    by_day: dict[str, dict[date, float]] = {"INCOME": defaultdict(float), "EXPENSE": defaultdict(float)}
    for d, t, total_ in (
        db.query(day, TransactionFeed.operation_type, func.sum(TransactionFeed.amount))
        .filter(*base, TransactionFeed.operation_type.in_(("INCOME", "EXPENSE")),
                day >= hist_lo, day <= period.end)
        .group_by(day, TransactionFeed.operation_type)
        .all()
    ):
        by_day[t][as_date(d)] += float(total_ or 0)

    def total(kind: str, a: date, b: date) -> float:
        return sum(v for d, v in by_day[kind].items() if a <= d <= b)

    # ── По статьям — этот и прошлый периоды ───────────────────────────────────
    facts = [
        (as_date(d), t, cid, float(v or 0))
        for d, t, cid, v in (
            db.query(day, TransactionFeed.operation_type, TransactionFeed.category_id,
                     func.sum(TransactionFeed.amount))
            .filter(*base, TransactionFeed.operation_type.in_(("INCOME", "EXPENSE")),
                    day >= period.prev_start, day <= period.end)
            .group_by(day, TransactionFeed.operation_type, TransactionFeed.category_id)
            .all()
        )
    ]

    income = total("INCOME", period.start, period.to)
    expense = total("EXPENSE", period.start, period.to)
    prev_income = total("INCOME", period.prev_start, period.prev_to)
    prev_expense = total("EXPENSE", period.prev_start, period.prev_to)
    net, prev_net = income - expense, prev_income - prev_expense

    # ── Прошлые периоды: средние, тенденции, рекорды ──────────────────────────
    history = [
        Snapshot(income=total("INCOME", s, e), expense=total("EXPENSE", s, e), complete=True)
        for s, e in history_bounds
    ]
    with_data = [(b, h) for b, h in zip(history_bounds, history, strict=True) if h.has_data][:AVG_PERIODS]
    avg_n = len(with_data)
    avg_income = sum(h.income for _, h in with_data) / avg_n if avg_n else None
    avg_expense = sum(h.expense for _, h in with_data) / avg_n if avg_n else None

    # ── Капитал, кредиты, структура ───────────────────────────────────────────
    cap = load_capital(db, account_id, period, [e for _, e in history_bounds])
    for (_, e), h in zip(history_bounds, history, strict=True):
        if cap.known(e):
            h.capital = float(cap.net[e])
            h.credit = float(cap.parts[e].credit_debt)
    capital = capital_block(cap, period)
    credit = credit_block(cap, period)
    structure = structure_block(cap, period)
    before = period.start - timedelta(days=1)

    cur = Snapshot(
        income=income, expense=expense, complete=not period.is_current,
        capital=capital["end"], credit=credit["end"] if credit else None,
    )

    # ── Ряд по столбикам: доходы, расходы, результат ──────────────────────────
    series = []
    surplus = deficit = zero = 0
    for a, b, label in period.buckets():
        future = a > period.to
        inc = None if future else round(total("INCOME", a, b), 2)
        exp = None if future else round(total("EXPENSE", a, b), 2)
        res = None if future else round(inc - exp, 2)
        if res is not None:
            if res > 0:
                surplus += 1
            elif res < 0:
                deficit += 1
            else:
                zero += 1
        series.append({"label": label, "start": a, "end": b, "income": inc, "expense": exp, "net": res})

    # ── Темп расходов: накопленные суммы ──────────────────────────────────────
    def cumulative(start: date, n_days: int) -> list[float]:
        acc, out = 0.0, []
        for k in range(n_days):
            acc += by_day["EXPENSE"].get(start + timedelta(days=k), 0.0)
            out.append(round(acc, 2))
        return out

    prev_days = (period.prev_end - period.prev_start).days + 1
    average_line = None
    if avg_n:
        curves = [cumulative(s, (e - s).days + 1) for (s, e), _ in with_data]
        average_line = [
            round(sum(c[min(k, len(c) - 1)] for c in curves) / avg_n, 2)
            for k in range(period.days_total)
        ]

    # ── План бюджета ──────────────────────────────────────────────────────────
    marked = {
        r[0] for r in db.query(RegularCategory.category_id)
        .filter(RegularCategory.account_id == account_id).all()
    }

    def regular_key(cid: int | None) -> int | None:
        return cats.nearest(cid, marked) if marked else None

    plans = None
    if period.kind != "week" or marked:
        plans = month_plans(db, account_id, period.start, period.end, regular_key)
    budget = budget_line(period, plans) if plans is not None else None
    budget_fact = budget_plan_to_date = None
    if budget is not None and plans is not None:
        planned = [d for d in period.days() if daily_expense_plan(plans, d) is not None]
        budget_plan_to_date = round(sum(daily_expense_plan(plans, d) or 0 for d in planned), 2)
        budget_fact = round(sum(by_day["EXPENSE"].get(d, 0.0) for d in planned), 2)

    # ── Прогноз до конца периода ──────────────────────────────────────────────
    forecast = None
    if period.is_current and period.to < period.end and period.days_elapsed >= 3:
        projected = expense * period.days_total / period.days_elapsed
        full_plan = budget is not None and budget["months_with_plan"] == budget["months_total"]
        forecast = {
            "expense": round(projected, 2),
            "vs_avg_pct": pct_change(projected, avg_expense) if avg_expense else None,
            "vs_budget_pct": pct_change(projected, budget["total"]) if full_plan else None,
        }

    # ── Сбережения (Д-02) ─────────────────────────────────────────────────────
    savings_points = []
    acc_i = acc_e = 0.0
    for a, b, label in period.buckets():
        if a > period.to:
            savings_points.append({"label": label, "start": a, "end": b, "rate": None})
            continue
        bi, be = total("INCOME", a, b), total("EXPENSE", a, b)
        if period.kind in ("week", "month"):
            # Нарастающим итогом с начала периода (решение В-11).
            acc_i += bi
            acc_e += be
            bi, be = acc_i, acc_e
        savings_points.append({"label": label, "start": a, "end": b, "rate": _rate(bi - be, bi)})
    savings = {
        "amount": round(net, 2),
        "rate": _rate(net, income),
        "prev_amount": round(prev_net, 2),
        "prev_rate": _rate(prev_net, prev_income),
        "change": round(net - prev_net, 2),
        "spent_share": round(expense / income * 100, 1) if income > 0 else None,
        "is_deficit": net < 0,
        "points": savings_points,
    }

    # ── Статьи расходов и доходов (Д-07, Д-08) ────────────────────────────────
    def by_category(kind: str) -> list[dict]:
        cur_top: dict[int | None, float] = defaultdict(float)
        prev_top: dict[int | None, float] = defaultdict(float)
        cur_sub: dict[tuple, float] = defaultdict(float)
        prev_sub: dict[tuple, float] = defaultdict(float)
        for d, t, cid, v in facts:
            if t != kind:
                continue
            key = (cats.top_id(cid), cats.sub_id(cid))
            if period.start <= d <= period.to:
                cur_top[key[0]] += v
                cur_sub[key] += v
            elif period.prev_start <= d <= period.prev_to:
                prev_top[key[0]] += v
                prev_sub[key] += v
        grand = sum(cur_top.values())
        subs_of: dict[int | None, set] = defaultdict(set)
        for top, sub in set(cur_sub) | set(prev_sub):
            subs_of[top].add(sub)
        out = []
        for top in set(cur_top) | set(prev_top):
            amount, p = cur_top.get(top, 0.0), prev_top.get(top, 0.0)
            if not amount and not p:
                continue
            children = []
            if any(s is not None for s in subs_of[top]):
                for sub in subs_of[top]:
                    a2, p2 = cur_sub.get((top, sub), 0.0), prev_sub.get((top, sub), 0.0)
                    if not a2 and not p2:
                        continue
                    info = cats.info(sub) if sub is not None else {**cats.info(top), "title": "Без подстатьи"}
                    children.append({
                        **info,
                        "own": sub is None,
                        "amount": round(a2, 2),
                        "share": round(a2 / amount * 100, 1) if amount else 0.0,
                        "prev_amount": round(p2, 2),
                        "change": round(a2 - p2, 2),
                        "change_pct": pct_change(a2, p2),
                    })
                children.sort(key=lambda c: (c["own"], -c["amount"], -c["prev_amount"]))
            out.append({
                **cats.info(top),
                "amount": round(amount, 2),
                "share": round(amount / grand * 100, 1) if grand else 0.0,
                "prev_amount": round(p, 2),
                "change": round(amount - p, 2),
                "change_pct": pct_change(amount, p),
                "children": children,
            })
        out.sort(key=lambda x: (-x["amount"], -x["prev_amount"]))
        return out

    categories = by_category("EXPENSE")
    income_sources = by_category("INCOME")
    sources = [s for s in income_sources if s["amount"] > 0]
    income_summary = {
        "sources": len(sources),
        "top_id": sources[0]["id"] if sources else None,
        "top_title": sources[0]["title"] if sources else None,
        "top_share": sources[0]["share"] if sources else None,
        "without_top": round(income - sources[0]["amount"], 2) if sources else None,
    }

    # ── Обязательные расходы ─────────────────────────────────────────────────
    mandatory_ids = {
        r[0] for r in db.query(MandatoryCategory.category_id)
        .filter(MandatoryCategory.account_id == account_id).all()
    }
    mandatory = None
    if mandatory_ids:
        m_cur = m_prev = 0.0
        for d, t, cid, v in facts:
            if t != "EXPENSE" or cats.nearest(cid, mandatory_ids) is None:
                continue
            if period.start <= d <= period.to:
                m_cur += v
            elif period.prev_start <= d <= period.prev_to:
                m_prev += v
        mandatory = {
            "amount": round(m_cur, 2),
            "share": round(m_cur / expense * 100, 1) if expense else None,
            "share_of_income": round(m_cur / income * 100, 1) if income else None,
            "prev_share": round(m_prev / prev_expense * 100, 1) if prev_expense else None,
            "other_amount": round(expense - m_cur, 2),
        }

    # ── Расходы по настоящей дате — календарь и поведение (В-6) ───────────────
    real_day = local_date(TransactionFeed.occurred_at)
    spent: dict[date, float] = defaultdict(float)
    for d, v in (
        db.query(real_day, func.sum(TransactionFeed.amount))
        .filter(*base, TransactionFeed.operation_type == "EXPENSE",
                TransactionFeed.occurred_at >= local_midnight(period.prev_start),
                TransactionFeed.occurred_at < local_midnight(period.end + timedelta(days=1)))
        .group_by(real_day)
        .all()
    ):
        spent[as_date(d)] += float(v or 0)

    # Законченные дни: сегодняшний ещё идёт, будущие не наступили.
    complete = [d for d in period.days() if d < period.today]
    prev_complete = [
        period.prev_start + timedelta(days=k) for k in range(len(complete))
        if period.prev_start + timedelta(days=k) <= period.prev_end
    ]
    no_spend_days = sum(1 for d in complete if not spent.get(d))
    prev_no_spend_days = sum(1 for d in prev_complete if not spent.get(d))

    calendar = [
        {"date": d, "value": None if d > period.to else round(spent.get(d, 0.0), 2), "future": d > period.to}
        for d in period.all_days()
    ]
    in_period = {d: spent.get(d, 0.0) for d in period.days()}
    period_spent = sum(in_period.values())
    max_day = None
    if period_spent > 0:
        d_max = max(in_period, key=lambda d: (in_period[d], d))
        max_day = {
            "date": d_max,
            "amount": round(in_period[d_max], 2),
            "share": round(in_period[d_max] / period_spent * 100, 1),
        }
    avg_day = sum(spent.get(d, 0.0) for d in complete) / len(complete) if complete else None
    calendar_summary = {
        "no_spend_days": no_spend_days,
        "spend_days": sum(1 for d in complete if spent.get(d)),
        "max_day": max_day,
        "avg": _r(avg_day),
        "above_avg": sum(1 for d in complete if avg_day is not None and spent.get(d, 0.0) > avg_day),
        "below_avg": sum(
            1 for d in complete if avg_day is not None and 0 < spent.get(d, 0.0) < avg_day
        ),
        "total": round(period_spent, 2),
    }

    wd_total, wd_count = [0.0] * 7, [0] * 7
    for d in complete:
        wd_total[d.weekday()] += spent.get(d, 0.0)
        wd_count[d.weekday()] += 1
    weekdays = [
        {
            "day": WEEKDAYS_SHORT[i],
            "total": round(wd_total[i], 2),
            "avg": round(wd_total[i] / wd_count[i], 2) if wd_count[i] else 0.0,
        }
        for i in range(7)
    ]

    # ── Расходные операции: число, средняя, медиана (по дням бюджета) ─────────
    amounts: dict[str, list[float]] = {"cur": [], "prev": []}
    for d, amt in (
        db.query(day, TransactionFeed.amount)
        .filter(*base, TransactionFeed.operation_type == "EXPENSE",
                day >= period.prev_start, day <= period.to)
        .all()
    ):
        d = as_date(d)
        if period.start <= d <= period.to:
            amounts["cur"].append(float(amt))
        elif period.prev_start <= d <= period.prev_to:
            amounts["prev"].append(float(amt))

    def avg(xs: list[float]) -> float | None:
        return round(sum(xs) / len(xs), 2) if xs else None

    def median(xs: list[float]) -> float | None:
        return round(statistics.median(xs), 2) if xs else None

    behaviour = {
        "per_day": round(expense / period.days_elapsed, 2),
        "prev_per_day": round(prev_expense / ((period.prev_to - period.prev_start).days + 1), 2),
        "no_spend_days": no_spend_days,
        "prev_no_spend_days": prev_no_spend_days,
        "ops_count": len(amounts["cur"]),
        "prev_ops_count": len(amounts["prev"]),
        "avg_op": avg(amounts["cur"]),
        "prev_avg_op": avg(amounts["prev"]),
        "median_op": median(amounts["cur"]),
        "prev_median_op": median(amounts["prev"]),
        "max_day": max_day,
    }

    # ── Крупнейшие расходы (Д-11) ────────────────────────────────────────────
    top_rows = (
        db.query(TransactionFeed)
        .filter(*base, TransactionFeed.operation_type == "EXPENSE",
                BUDGET_DAY >= period.start, BUDGET_DAY <= period.to)
        .order_by(TransactionFeed.amount.desc(), TransactionFeed.transaction_id.desc())
        .limit(TOP_N)
        .all()
    )
    top_expenses = []
    for op in top_rows:
        info = cats.info(cats.top_id(op.category_id))
        own = cats.by_id.get(op.category_id) if op.category_id is not None else None
        top_expenses.append({
            "transaction_id": op.transaction_id,
            "date": local_date_of(op.occurred_at),
            "amount": float(op.amount),
            "share": round(float(op.amount) / expense * 100, 1) if expense else None,
            "description": op.description or "",
            "category": own.title if own else info["title"],
            "emoji": (own.emoji if own else None) or info["emoji"],
        })
    top_total = sum(t["amount"] for t in top_expenses)
    top_summary = {
        "total": round(top_total, 2),
        "share": round(top_total / expense * 100, 1) if expense else None,
        "rest_total": round(expense - top_total, 2),
        "rest_per_day": round((expense - top_total) / period.days_elapsed, 2),
    }

    # ── Регулярные платежи (Д-10) ────────────────────────────────────────────
    regular_ids = sorted(cid for cid in cats.by_id if regular_key(cid) is not None)
    regular = regular_block(
        db=db, account_id=account_id, period=period,
        regular_key=regular_key, category_ids=regular_ids, info=cats.info,
        facts=facts, expense=expense,
        plan_by_key=regular_plan_for(period, plans) if plans is not None and marked else None,
        wallets=cap.wallets,
        occurrences=regular_occurrences(db, account_id, period, regular_ids),
    )

    totals = {
        "income": round(income, 2),
        "expense": round(expense, 2),
        "net": round(net, 2),
        "savings_rate": _rate(net, income),
        "prev_income": round(prev_income, 2),
        "prev_expense": round(prev_expense, 2),
        "prev_net": round(prev_net, 2),
        "prev_savings_rate": _rate(prev_net, prev_income),
        "avg_income": _r(avg_income),
        "avg_expense": _r(avg_expense),
        "avg_periods": avg_n,
        "per_day_expense": round(expense / period.days_elapsed, 2),
        "no_spend_days": no_spend_days,
    }

    insights = money_insights(
        period=period, cur=cur, history=history, totals=totals,
        capital=capital,
        capital_start=cap.parts.get(before) if cap.known(before) else None,
        capital_end=cap.parts.get(period.to) if cap.known(period.to) else None,
        credit=credit, budget=budget, budget_fact=budget_fact,
        budget_plan_to_date=budget_plan_to_date, forecast=forecast, avg_expense=avg_expense,
        categories=categories, income_sources=income_sources,
        behaviour=behaviour, mandatory=mandatory, regular=regular,
        top_summary=top_summary, calendar_summary=calendar_summary,
    )

    return {
        "period": period_dict(period),
        "accounting_start": cap.start,
        "totals": totals,
        "forecast": forecast,
        "series": series,
        "series_summary": {"surplus": surplus, "deficit": deficit, "zero": zero},
        "cumulative": {
            "current": cumulative(period.start, period.days_elapsed),
            "previous": cumulative(period.prev_start, prev_days),
            "average": average_line,
            "budget": budget["values"] if budget else None,
            "budget_months": budget["months_with_plan"] if budget else 0,
            "budget_months_total": budget["months_total"] if budget else 0,
            "budget_total": budget["total"] if budget else None,
        },
        "budget_fact": budget_fact,
        "budget_plan_to_date": budget_plan_to_date,
        "savings": savings,
        "capital": capital,
        "credit": credit,
        "structure": structure,
        "calendar": calendar,
        "calendar_summary": calendar_summary,
        "categories": categories,
        "expense_drivers": _drivers(categories, prev_expense),
        "income_sources": income_sources,
        "income_drivers": _drivers(income_sources, prev_income),
        "income_summary": income_summary,
        "mandatory": mandatory,
        "weekdays": weekdays,
        "behaviour": behaviour,
        "regular": regular,
        "top_expenses": top_expenses,
        "top_summary": top_summary,
        "insights": insights,
    }
