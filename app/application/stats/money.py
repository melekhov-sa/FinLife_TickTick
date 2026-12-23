"""Статистика денег за период.

Доходы и расходы — операции INCOME/EXPENSE в рублях по бюджетному дню
(тот же, что в бюджете и аналитике). Переводы между кошельками — не доход
и не расход, в счёт не идут. Капитал — история «Фин. результата»
(app/application/capital_history.py).

Все операции периода и прошлых периодов для сравнения берутся одним
сгруппированным запросом, дальше — арифметика в Python.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.application.budget_day import BUDGET_DAY
from app.application.capital_history import capital_on_days
from app.application.stats.common import Insights, period_dict, plural, than_before
from app.application.stats.period import (
    WEEKDAYS_SHORT,
    Period,
    as_date,
    fmt_day,
    fmt_rub,
    pct_change,
)
from app.infrastructure.db.models import CategoryInfo, MandatoryCategory, TransactionFeed
from app.utils.clock import local_date_of

# Сколько прошлых полных периодов берём для «в среднем».
AVG_PERIODS = 3


def _rate(net: float, income: float) -> float | None:
    return round(net / income * 100, 1) if income > 0 else None


class _Cats:
    """Статьи счёта: подстатьи сворачиваются в верхнюю статью."""

    def __init__(self, db: Session, account_id: int):
        self.by_id = {
            c.category_id: c
            for c in db.query(CategoryInfo).filter(CategoryInfo.account_id == account_id).all()
        }

    def top_id(self, category_id: int | None) -> int | None:
        cat = self.by_id.get(category_id) if category_id is not None else None
        if cat is None:
            return None
        if cat.parent_id and cat.parent_id in self.by_id:
            return cat.parent_id
        return cat.category_id

    def info(self, top_id: int | None) -> dict:
        cat = self.by_id.get(top_id) if top_id is not None else None
        if cat is None:
            return {"id": None, "title": "Без статьи", "emoji": None, "color": None}
        return {"id": cat.category_id, "title": cat.title, "emoji": cat.emoji, "color": cat.color}


def money_stats(db: Session, account_id: int, period: Period) -> dict:
    cats = _Cats(db, account_id)
    prev_full = period.previous_full(AVG_PERIODS)
    lo = min(period.prev_start, *(s for s, _ in prev_full))

    # (день, тип, статья) → сумма — одним запросом на всё окно.
    day = BUDGET_DAY
    rows = (
        db.query(
            day.label("day"),
            TransactionFeed.operation_type,
            TransactionFeed.category_id,
            func.sum(TransactionFeed.amount).label("total"),
            func.count().label("n"),
        )
        .filter(
            TransactionFeed.account_id == account_id,
            TransactionFeed.currency == "RUB",
            TransactionFeed.operation_type.in_(("INCOME", "EXPENSE")),
            day >= lo,
            day <= period.end,
        )
        .group_by(day, TransactionFeed.operation_type, TransactionFeed.category_id)
        .all()
    )
    facts = [
        (as_date(r.day), r.operation_type, r.category_id, float(r.total or 0))
        for r in rows
    ]

    def total(kind: str, a: date, b: date) -> float:
        return sum(v for d, t, _, v in facts if t == kind and a <= d <= b)

    income = total("INCOME", period.start, period.to)
    expense = total("EXPENSE", period.start, period.to)
    prev_income = total("INCOME", period.prev_start, period.prev_to)
    prev_expense = total("EXPENSE", period.prev_start, period.prev_to)

    # «В среднем» — только по прошлым периодам, где вообще были операции:
    # пустые месяцы до начала учёта занизили бы среднее.
    avg_inc, avg_exp, avg_n = 0.0, 0.0, 0
    for s, e in prev_full:
        inc, exp = total("INCOME", s, e), total("EXPENSE", s, e)
        if inc or exp:
            avg_inc += inc
            avg_exp += exp
            avg_n += 1
    avg_income = avg_inc / avg_n if avg_n else None
    avg_expense = avg_exp / avg_n if avg_n else None

    net = income - expense
    prev_net = prev_income - prev_expense

    # ── По дням ───────────────────────────────────────────────────────────────
    exp_by_day: dict[date, float] = defaultdict(float)
    inc_by_day: dict[date, float] = defaultdict(float)
    for d, t, _, v in facts:
        (exp_by_day if t == "EXPENSE" else inc_by_day)[d] += v

    days = period.days()
    calendar = [{"date": d, "value": round(exp_by_day.get(d, 0.0), 2)} for d in days]
    # Сегодняшний день ещё не закончился — его не считаем.
    no_spend_days = sum(1 for d in days if d < period.today and not exp_by_day.get(d))

    series = []
    for a, b, label in period.buckets():
        future = a > period.to
        series.append({
            "label": label,
            "start": a,
            "end": b,
            "income": None if future else round(sum(v for d, v in inc_by_day.items() if a <= d <= b), 2),
            "expense": None if future else round(sum(v for d, v in exp_by_day.items() if a <= d <= b), 2),
        })

    # Накопленные расходы: этот период по сегодня против прошлого целиком.
    def cumulative(start: date, n_days: int) -> list[float]:
        acc, out = 0.0, []
        for k in range(n_days):
            acc += exp_by_day.get(start + timedelta(days=k), 0.0)
            out.append(round(acc, 2))
        return out

    prev_days = (period.prev_end - period.prev_start).days + 1

    # ── Прогноз до конца периода ──────────────────────────────────────────────
    forecast = None
    if period.is_current and period.to < period.end and period.days_elapsed >= 3:
        k = period.days_total / period.days_elapsed
        forecast = {
            "expense": round(expense * k, 2),
            "vs_avg_pct": pct_change(expense * k, avg_expense) if avg_expense else None,
        }

    # ── Статьи ────────────────────────────────────────────────────────────────
    def by_category(kind: str) -> list[dict]:
        cur: dict[int | None, float] = defaultdict(float)
        prev: dict[int | None, float] = defaultdict(float)
        for d, t, cid, v in facts:
            if t != kind:
                continue
            top = cats.top_id(cid)
            if period.start <= d <= period.to:
                cur[top] += v
            elif period.prev_start <= d <= period.prev_to:
                prev[top] += v
        grand = sum(cur.values())
        out = []
        for top in set(cur) | set(prev):
            amount = cur.get(top, 0.0)
            p = prev.get(top, 0.0)
            if not amount and not p:
                continue
            out.append({
                **cats.info(top),
                "amount": round(amount, 2),
                "share": round(amount / grand * 100, 1) if grand else 0.0,
                "prev_amount": round(p, 2),
                "change": round(amount - p, 2),
                "change_pct": pct_change(amount, p),
            })
        out.sort(key=lambda x: (-x["amount"], -x["prev_amount"]))
        return out

    categories = by_category("EXPENSE")
    income_sources = by_category("INCOME")

    # ── Обязательные расходы ─────────────────────────────────────────────────
    mandatory_ids = {
        r[0] for r in db.query(MandatoryCategory.category_id)
        .filter(MandatoryCategory.account_id == account_id).all()
    }
    mandatory = None
    if mandatory_ids:
        m_amount = 0.0
        for d, t, cid, v in facts:
            if t != "EXPENSE" or not (period.start <= d <= period.to):
                continue
            cat = cats.by_id.get(cid) if cid is not None else None
            if cid in mandatory_ids or (cat is not None and cat.parent_id in mandatory_ids):
                m_amount += v
        mandatory = {
            "amount": round(m_amount, 2),
            "share": round(m_amount / expense * 100, 1) if expense else None,
            "share_of_income": round(m_amount / income * 100, 1) if income else None,
        }

    # ── Дни недели ────────────────────────────────────────────────────────────
    wd_total = [0.0] * 7
    wd_count = [0] * 7
    for d in days:
        wd_total[d.weekday()] += exp_by_day.get(d, 0.0)
        wd_count[d.weekday()] += 1
    weekdays = [
        {
            "day": WEEKDAYS_SHORT[i],
            "total": round(wd_total[i], 2),
            "avg": round(wd_total[i] / wd_count[i], 2) if wd_count[i] else 0.0,
        }
        for i in range(7)
    ]

    # ── Крупнейшие траты ──────────────────────────────────────────────────────
    top_rows = (
        db.query(TransactionFeed)
        .filter(
            TransactionFeed.account_id == account_id,
            TransactionFeed.currency == "RUB",
            TransactionFeed.operation_type == "EXPENSE",
            BUDGET_DAY >= period.start,
            BUDGET_DAY <= period.to,
        )
        .order_by(TransactionFeed.amount.desc(), TransactionFeed.transaction_id.desc())
        .limit(5)
        .all()
    )
    top_expenses = []
    for op in top_rows:
        info = cats.info(cats.top_id(op.category_id))
        sub = cats.by_id.get(op.category_id) if op.category_id is not None else None
        top_expenses.append({
            "transaction_id": op.transaction_id,
            "date": local_date_of(op.occurred_at),
            "amount": float(op.amount),
            "description": op.description or "",
            "category": sub.title if sub else info["title"],
            "emoji": (sub.emoji if sub else None) or info["emoji"],
        })

    # ── Капитал за период ─────────────────────────────────────────────────────
    capital = _capital_block(db, account_id, period)

    # ── Наблюдения ────────────────────────────────────────────────────────────
    ins = Insights()
    cmp = than_before(period)
    exp_change = pct_change(expense, prev_expense)
    if exp_change is not None and abs(exp_change) >= 5:
        if exp_change < 0:
            ins.add("good", f"Расходы на {abs(exp_change):.0f} % меньше, {cmp}", 90)
        else:
            ins.add("bad", f"Расходы на {exp_change:.0f} % больше, {cmp}", 90)
    if income > 0:
        rate = _rate(net, income) or 0
        if net >= 0:
            ins.add("good", f"Отложено {rate:.0f} % дохода — {fmt_rub(net)}", 85)
        else:
            ins.add("bad", f"Расходы превысили доходы на {fmt_rub(-net)}", 95)
    elif expense > 0:
        ins.add("neutral", "Доходов за период пока нет", 40)

    # Сравнивать статьи есть смысл, только если в прошлом периоде траты были:
    # иначе «выросли» бы все статьи разом.
    material = max(1000.0, expense * 0.05)
    grew = [c for c in categories if c["change"] >= material] if prev_expense > 0 else []
    fell = [c for c in categories if c["change"] <= -material] if prev_expense > 0 else []
    if grew:
        c = max(grew, key=lambda x: x["change"])
        ins.add("bad", f"Больше всего выросли траты на «{c['title']}»: +{fmt_rub(c['change'])}", 80)
    if fell:
        c = min(fell, key=lambda x: x["change"])
        ins.add("good", f"Меньше потрачено на «{c['title']}»: −{fmt_rub(-c['change'])}", 70)
    if categories and expense > 0 and categories[0]["amount"] > 0:
        c = categories[0]
        ins.add("neutral", f"Главная статья — «{c['title']}»: {c['share']:.0f} % расходов", 50)
    if exp_by_day:
        in_period = {d: v for d, v in exp_by_day.items() if period.start <= d <= period.to}
        if in_period and period.kind != "week":
            d_max = max(in_period, key=lambda d: in_period[d])
            ins.add("neutral", f"Самый затратный день — {fmt_day(d_max)}: {fmt_rub(in_period[d_max])}", 45)
    if no_spend_days >= 2:
        ins.add("good", f"{no_spend_days} {plural(no_spend_days, 'день', 'дня', 'дней')} без трат", 55)
    if forecast and avg_expense:
        diff = forecast["vs_avg_pct"]
        if diff is not None and abs(diff) >= 5:
            more = "больше" if diff > 0 else "меньше"
            ins.add(
                "bad" if diff > 0 else "good",
                f"При таком темпе расходы к концу периода — около {fmt_rub(forecast['expense'])}, "
                f"на {abs(diff):.0f} % {more} среднего",
                75,
            )

    return {
        "period": period_dict(period),
        "totals": {
            "income": round(income, 2),
            "expense": round(expense, 2),
            "net": round(net, 2),
            "savings_rate": _rate(net, income),
            "prev_income": round(prev_income, 2),
            "prev_expense": round(prev_expense, 2),
            "prev_net": round(prev_net, 2),
            "prev_savings_rate": _rate(prev_net, prev_income),
            "avg_income": round(avg_income, 2) if avg_income is not None else None,
            "avg_expense": round(avg_expense, 2) if avg_expense is not None else None,
            "avg_periods": avg_n,
            "per_day_expense": round(expense / period.days_elapsed, 2),
            "no_spend_days": no_spend_days,
        },
        "forecast": forecast,
        "series": series,
        "cumulative": {
            "current": cumulative(period.start, period.days_elapsed),
            "previous": cumulative(period.prev_start, prev_days),
        },
        "calendar": calendar,
        "categories": categories,
        "income_sources": income_sources,
        "mandatory": mandatory,
        "weekdays": weekdays,
        "top_expenses": top_expenses,
        "capital": capital,
        "insights": ins.top(),
    }


def _capital_block(db: Session, account_id: int, period: Period) -> dict:
    """Капитал на начало и конец периода и по столбикам графика."""
    before = period.start - timedelta(days=1)
    if period.kind in ("week", "month"):
        points = period.days()
    else:
        points = [min(b, period.to) for _, b, _ in period.buckets(upto=period.to)]
    values = capital_on_days(db, account_id, [before, *points], period.today)
    start_value = values.get(before)
    end_value = values.get(period.to)
    return {
        "start": float(start_value) if start_value is not None else None,
        "end": float(end_value) if end_value is not None else None,
        "change": (
            float(end_value - start_value)
            if start_value is not None and end_value is not None else None
        ),
        "points": [{"date": d, "value": float(values[d])} for d in points if d in values],
    }
