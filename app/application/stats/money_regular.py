"""Регулярные платежи (Д-10) — по статьям, которые пользователь отметил.

Решение В-8 (docs/statistics/open-questions.md):
  • регулярные — расходы статей с отметкой «регулярный платёж» (и их
    подстатей); факт — операции этих статей по месяцу бюджета;
  • план — план Бюджета по этим статьям, поровну по дням месяца;
  • счётчики — по плановым операциям этих статей с датой в периоде:
    проведено (в том числе отмеченные без операции — у них нет суммы),
    ожидает (дата сегодня или позже), просрочено (дата прошла, не
    проведено), пропущено осознанно («Пропустить»);
  • погашение кредитов — перевод, в сумму и долю регулярных расходов не
    входит, показывается отдельной строкой.

Каждая операция считается один раз: принадлежность определяется статьёй
операции, а не подпиской или плановой операцией.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import date

from sqlalchemy.orm import Session

from app.application.budget_day import BUDGET_DAY
from app.application.capital_history import WalletInfo
from app.application.occurrence_amount import OP_OCC_AMOUNT
from app.application.occurrence_dates import OP_OCC_DATE
from app.application.stats.period import Period, as_date, pct_change
from app.infrastructure.db.models import (
    OperationOccurrence,
    OperationTemplateModel,
    TransactionFeed,
)


def occurrence_status(status: str, day: date, today: date) -> str:
    """done / pending / overdue / skipped для плановой операции."""
    if status == "DONE":
        return "done"
    if status == "SKIPPED":
        return "skipped"
    return "pending" if day >= today else "overdue"


def regular_occurrences(
    db: Session, account_id: int, period: Period, category_ids: list[int],
) -> list[dict]:
    """Плановые расходы регулярных статей с датой в периоде."""
    if not category_ids:
        return []
    rows = (
        db.query(
            OperationOccurrence.id,
            OP_OCC_DATE.label("day"),
            OperationOccurrence.status,
            OperationOccurrence.transaction_id,
            OP_OCC_AMOUNT.label("amount"),
            OperationTemplateModel.title,
            OperationTemplateModel.category_id,
        )
        .join(OperationTemplateModel, OperationOccurrence.template_id == OperationTemplateModel.template_id)
        .filter(
            OperationTemplateModel.account_id == account_id,
            OperationOccurrence.account_id == account_id,
            OperationTemplateModel.kind == "EXPENSE",
            OperationTemplateModel.is_archived == False,  # noqa: E712
            OperationTemplateModel.category_id.in_(category_ids),
            OP_OCC_DATE >= period.start,
            OP_OCC_DATE <= period.end,
        )
        .all()
    )
    out = []
    for r in rows:
        day = as_date(r.day)
        out.append({
            "id": r.id,
            "date": day,
            "status": occurrence_status(r.status, day, period.today),
            "transaction_id": r.transaction_id,
            "amount": float(r.amount) if r.amount is not None else None,
            "title": r.title,
            "category_id": r.category_id,
        })
    out.sort(key=lambda x: (x["date"], x["id"]))
    return out


def credit_repayments(
    db: Session, account_id: int, wallets: dict[int, WalletInfo], a: date, b: date,
) -> dict[date, float]:
    """Погашение кредитов: переводы с обычных кошельков на кредитные, по дням бюджета.

    Так же считает строку «Погашение кредитов» страница «Бюджет».
    """
    regular = [w for w, i in wallets.items() if i.wallet_type == "REGULAR"]
    credit = [w for w, i in wallets.items() if i.wallet_type == "CREDIT"]
    if not regular or not credit:
        return {}
    out: dict[date, float] = defaultdict(float)
    for day, amount in (
        db.query(BUDGET_DAY, TransactionFeed.amount)
        .filter(
            TransactionFeed.account_id == account_id,
            TransactionFeed.operation_type == "TRANSFER",
            TransactionFeed.from_wallet_id.in_(regular),
            TransactionFeed.to_wallet_id.in_(credit),
            BUDGET_DAY >= a,
            BUDGET_DAY <= b,
        )
        .all()
    ):
        out[as_date(day)] += float(amount)
    return out


def regular_block(
    *,
    db: Session,
    account_id: int,
    period: Period,
    regular_key: Callable[[int | None], int | None],
    category_ids: list[int],
    info: Callable[[int | None], dict],
    facts: list[tuple[date, str, int | None, float]],
    expense: float,
    plan_by_key: dict[int, float] | None,
    wallets: dict[int, WalletInfo],
    occurrences: list[dict],
) -> dict:
    configured = bool(category_ids)
    cur: dict[int, float] = defaultdict(float)
    prev = 0.0
    by_day: dict[date, float] = defaultdict(float)
    for d, t, cid, v in facts:
        if t != "EXPENSE":
            continue
        key = regular_key(cid)
        if key is None:
            continue
        if period.start <= d <= period.to:
            cur[key] += v
            by_day[d] += v
        elif period.prev_start <= d <= period.prev_to:
            prev += v
    fact = sum(cur.values())

    counts = {"done": 0, "done_without_op": 0, "pending": 0, "overdue": 0, "skipped": 0}
    overdue_amount = 0.0
    for occ in occurrences:
        counts[occ["status"]] += 1
        if occ["status"] == "done" and occ["transaction_id"] is None:
            counts["done_without_op"] += 1
        if occ["status"] == "overdue" and occ["amount"]:
            overdue_amount += occ["amount"]

    plans = plan_by_key or {}
    keys = set(cur) | {k for k, v in plans.items() if v}
    categories = []
    for key in keys:
        amount = cur.get(key, 0.0)
        categories.append({
            **info(key),
            "plan": round(plans[key], 2) if key in plans else None,
            "fact": round(amount, 2),
            "share": round(amount / fact * 100, 1) if fact else None,
        })
    categories.sort(key=lambda c: (-c["fact"], -(c["plan"] or 0)))

    repay = credit_repayments(db, account_id, wallets, period.prev_start, period.to)
    repay_cur = sum(v for d, v in repay.items() if period.start <= d <= period.to)
    repay_prev = sum(v for d, v in repay.items() if period.prev_start <= d <= period.prev_to)

    points = []
    for a, b, label in period.buckets():
        future = a > period.to
        points.append({
            "label": label, "start": a, "end": b,
            "value": None if future else round(sum(v for d, v in by_day.items() if a <= d <= b), 2),
        })

    plan_total = round(sum(plans.values()), 2) if plan_by_key is not None and plans else None
    return {
        "configured": configured,
        "plan": plan_total,
        "fact": round(fact, 2),
        "share": round(fact / expense * 100, 1) if expense and configured else None,
        "prev_fact": round(prev, 2),
        "change": round(fact - prev, 2),
        "change_pct": pct_change(fact, prev),
        "counts": counts,
        "overdue_amount": round(overdue_amount, 2),
        "categories": categories,
        "points": points,
        "credit_repayment": round(repay_cur, 2),
        "prev_credit_repayment": round(repay_prev, 2),
    }
