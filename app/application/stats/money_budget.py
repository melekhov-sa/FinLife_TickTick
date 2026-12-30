"""План бюджета для Статистики: бюджетная линия темпа и план регулярных платежей.

План берётся из той же матрицы, что страница «Бюджет» (BudgetMatrixService):
ручной план статьи плюс плановые операции месяца. Отсюда — два числа на
каждый месяц:

  • план расходов всех статей без строки «Погашение кредитов» — погашение
    кредита перевод, а не расход (решения В-1, В-9);
  • план регулярных статей — для виджета «Регулярные платежи» (В-8).

Месячный план раскладывается по дням месяца поровну (Д-03.1): это ориентир,
а не расписание платежей. Месяц без плана (план расходов 0) — разрыв линии.
"""
from __future__ import annotations

import calendar
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.application.stats.period import Period


@dataclass
class MonthPlan:
    expense: float = 0.0                                   # без погашения кредитов
    regular: dict[int, float] = field(default_factory=dict)  # отмеченная статья → план


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _months_between(first: date, last: date) -> int:
    return (last.year - first.year) * 12 + (last.month - first.month) + 1


def month_plans(
    db: Session, account_id: int, first: date, last: date,
    regular_key: Callable[[int | None], int | None],
) -> dict[date, MonthPlan]:
    """План каждого месяца с first по last (первые числа месяцев).

    regular_key(статья) — отмеченная регулярной статья, к которой она
    относится (сама или её родитель), или None.
    """
    from app.application.budget_matrix import BudgetMatrixService

    first, last = _month_start(first), _month_start(last)
    n = _months_between(first, last)
    matrix = BudgetMatrixService(db).build(
        account_id=account_id, grain="month", range_count=n,
        anchor_year=first.year, anchor_month=first.month,
    )
    rows = matrix["expense_rows"]
    children: dict[int, list[dict]] = defaultdict(list)
    for r in rows:
        if r.get("is_child") and r.get("parent_id") is not None:
            children[r["parent_id"]].append(r)

    out: dict[date, MonthPlan] = {}
    for i, p in enumerate(matrix["periods"]):
        total = float(matrix["expense_totals"]["cells"][i]["plan"])
        credit = sum(
            float(r["cells"][i]["plan"]) for r in rows
            if r.get("is_credit") and not r.get("is_child")
        )
        regular: dict[int, float] = defaultdict(float)
        for r in rows:
            key = regular_key(r["category_id"])
            if key is None:
                continue
            # Своя часть строки: у группы план — сумма подстатей вместе со своим.
            own = Decimal(r["cells"][i]["plan"]) - sum(
                (Decimal(ch["cells"][i]["plan"]) for ch in children.get(r["category_id"], ())),
                Decimal(0),
            )
            regular[key] += float(own)
        out[date(p["year"], p["month"], 1)] = MonthPlan(
            expense=max(0.0, total - credit),
            regular={k: v for k, v in regular.items() if v},
        )
    return out


def daily_expense_plan(plans: dict[date, MonthPlan], d: date) -> float | None:
    """План расходов на день: месячный поровну по дням. Нет плана — None."""
    mp = plans.get(_month_start(d))
    if mp is None or mp.expense <= 0:
        return None
    return mp.expense / calendar.monthrange(d.year, d.month)[1]


def budget_line(period: Period, plans: dict[date, MonthPlan]) -> dict | None:
    """Накопленный план расходов по дням периода (бюджетная линия темпа).

    Только месяц, квартал и год. Дни месяцев без плана — None (разрыв);
    в накопленную сумму такие месяцы не входят.
    """
    if period.kind == "week":
        return None
    months = sorted({_month_start(d) for d in period.all_days()})
    with_plan = [m for m in months if (plans.get(m) or MonthPlan()).expense > 0]
    if not with_plan:
        return None
    acc, values = 0.0, []
    for d in period.all_days():
        daily = daily_expense_plan(plans, d)
        if daily is None:
            values.append(None)
            continue
        acc += daily
        values.append(round(acc, 2))
    total = sum(plans[m].expense for m in with_plan)
    return {
        "values": values,
        "months_with_plan": len(with_plan),
        "months_total": len(months),
        "total": round(total, 2),
    }


def regular_plan_for(period: Period, plans: dict[date, MonthPlan]) -> dict[int, float]:
    """План регулярных статей на весь период: месячный план поровну по дням."""
    out: dict[int, float] = defaultdict(float)
    for d in period.all_days():
        mp = plans.get(_month_start(d))
        if mp is None:
            continue
        dim = calendar.monthrange(d.year, d.month)[1]
        for key, v in mp.regular.items():
            out[key] += v / dim
    return {k: round(v, 2) for k, v in out.items()}
