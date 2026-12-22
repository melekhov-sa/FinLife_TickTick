"""
Budget matrix service: multi-period plan-vs-fact view.

Builds a horizontal matrix of N consecutive period columns + totals.
Uses SQL CASE WHEN bucketing for single-query aggregation per data source.
"""
from datetime import datetime, date as date_type, timedelta
from decimal import Decimal
from typing import Dict, Any, List, Tuple

from sqlalchemy import func, case, and_, literal, cast, extract, TIMESTAMP
from sqlalchemy.orm import Session

from app.infrastructure.db.models import (
    BudgetMonth, BudgetLine, BudgetGoalPlan, BudgetGoalWithdrawalPlan, CategoryInfo, TransactionFeed,
    OperationTemplateModel, OperationOccurrence,
    GoalInfo, WalletBalance,
)
from app.application.occurrence_dates import OP_OCC_DATE
from app.application.budget import MONTH_NAMES, VALID_GRAINS, DAY_NAMES_SHORT, GRANULARITY_ORDER
from app.domain.category import SYSTEM_CREDIT_REPAYMENT_TITLE
from app.utils.clock import now_local, today_local

SHORT_MONTH_NAMES = {
    1: "Янв", 2: "Фев", 3: "Мар", 4: "Апр", 5: "Май", 6: "Июн",
    7: "Июл", 8: "Авг", 9: "Сен", 10: "Окт", 11: "Ноя", 12: "Дек",
}

RANGE_LIMITS = {"day": 60, "week": 26, "month": 24, "year": 10}

_ZERO = Decimal("0")

# Эффективная дата операции для бюджета: budget_month-переопределение
# (зарплата 31 янв → февраль) или обычная дата операции.
BUDGET_DT = func.coalesce(
    cast(TransactionFeed.budget_month, TIMESTAMP(timezone=True)),
    TransactionFeed.occurred_at,
)


def _goal_realloc_cutoff(db) -> int:
    """Рубеж: переносы цель→цель учитываем только для операций, созданных после
    обновления (id больше записанного при миграции максимума). Нет записи =
    не считаем ничего (безопасный дефолт)."""
    from app.infrastructure.db.models import AppConfigModel
    cfg = (
        db.query(AppConfigModel)
        .filter(AppConfigModel.key == "goal_realloc_cutoff_tx_id")
        .first()
    )
    return int(cfg.value) if cfg and (cfg.value or "").isdigit() else 2 ** 62



def _zero_cell() -> Dict[str, Decimal]:
    return {"plan": _ZERO, "plan_manual": _ZERO, "plan_planned": _ZERO, "fact": _ZERO, "deviation": _ZERO}


def _whole_months_in(start: date_type, end: date_type) -> List[Tuple[int, int]]:
    """Месяцы, целиком укладывающиеся в полуинтервал [start, end).

    Неделя внутри месяца не даёт ни одного такого месяца — и правильно:
    помесячную сумму нельзя честно разложить на недели.
    """
    y, m = start.year, start.month
    if start.day != 1:
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)

    out: List[Tuple[int, int]] = []
    while True:
        nxt = date_type(y + 1, 1, 1) if m == 12 else date_type(y, m + 1, 1)
        if nxt > end:
            return out
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


class BudgetMatrixService:
    """Build multi-period budget matrix view."""

    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build(
        self,
        account_id: int,
        grain: str = "month",
        range_count: int = 3,
        anchor_date: date_type | None = None,
        anchor_year: int | None = None,
        anchor_month: int | None = None,
        base_granularity: str = "MONTH",
        budget_variant_id: int | None = None,
        hidden_category_ids: set | None = None,
        hidden_goal_ids: set | None = None,
        hidden_withdrawal_goal_ids: set | None = None,
        avg_months: int = 0,
    ) -> Dict[str, Any]:
        if grain not in VALID_GRAINS:
            grain = "month"
        max_rc = RANGE_LIMITS.get(grain, 12)
        range_count = max(1, min(range_count, max_rc))

        now = now_local()
        if anchor_year is None:
            anchor_year = now.year
        if anchor_month is None:
            anchor_month = now.month
        if anchor_date is None:
            if grain in ("day", "week"):
                anchor_date = today_local()
            else:
                anchor_date = date_type(anchor_year, anchor_month, 1)

        # Normalize week anchor to Monday
        if grain == "week":
            anchor_date = anchor_date - timedelta(days=anchor_date.weekday())

        periods = self._compute_periods(grain, range_count, anchor_date, anchor_year, anchor_month)

        # --- Categories ---
        all_categories = self.db.query(CategoryInfo).filter(
            CategoryInfo.account_id == account_id,
        ).all()

        # Find system category IDs first so we can include credit in expense rows
        system_other_income_id = None
        system_other_expense_id = None
        system_credit_repayment_id = None
        for c in all_categories:
            if not c.is_system:
                continue
            if c.category_type == "INCOME":
                system_other_income_id = c.category_id
            elif c.title == SYSTEM_CREDIT_REPAYMENT_TITLE:
                system_credit_repayment_id = c.category_id
            elif c.category_type == "EXPENSE":
                system_other_expense_id = c.category_id

        active_income = [c for c in all_categories if c.category_type == "INCOME" and not c.is_archived and not c.is_system]
        # Include the credit repayment category so it sorts by sort_order alongside regular expenses
        active_expense = [
            c for c in all_categories
            if c.category_type == "EXPENSE" and not c.is_archived
            and (not c.is_system or c.category_id == system_credit_repayment_id)
        ]

        if hidden_category_ids:
            active_income = [c for c in active_income if c.category_id not in hidden_category_ids]
            active_expense = [c for c in active_expense if c.category_id not in hidden_category_ids]

        # --- Data aggregation (single query per source) ---
        fact_map = self._aggregate_fact_bucketed(account_id, periods)
        planned_map = self._aggregate_planned_bucketed(account_id, periods)
        # Статьи/периоды, где есть плановая операция без суммы (amount IS NULL)
        planned_unknown = self._aggregate_planned_unknown_bucketed(account_id, periods)
        credit_fact_map = self._aggregate_credit_fact_bucketed(account_id, periods)

        # Manual plans: available when base_granularity stores them (MONTH base → always)
        # For MONTH view: load per-month plans (1:1 mapping)
        # For YEAR view with MONTH base: aggregate monthly plans within year range
        base_lower = base_granularity.lower()
        has_manual = base_lower == "month"  # manual plans exist at month level
        if has_manual:
            manual_map, note_map = self._load_manual_plans_ranged(account_id, periods, budget_variant_id)
        else:
            manual_map = {}
            note_map = {}

        n = len(periods)

        # Плановые траты из накоплений: статья → период → сумма. Пусто,
        # пока ни одному плану не указали статью.
        saving_expense = self._computed_target_expenses(account_id, periods, has_manual)

        # --- Build rows ---
        consumed_fact: set = set()
        consumed_planned: set = set()

        def _build_row(cat: CategoryInfo, kind: str) -> Dict[str, Any]:
            cells = []
            total_plan = _ZERO
            total_plan_manual = _ZERO
            total_plan_planned = _ZERO
            total_fact = _ZERO
            for i in range(n):
                key_f = (cat.category_id, kind, i)
                key_p = (cat.category_id, kind, i)
                pm = manual_map.get(key_p, _ZERO)
                pp = planned_map.get(key_p, _ZERO)
                plan = (pm + pp) if has_manual else pp
                # Трата из накоплений в целевом месяце — подложка, а не
                # слагаемое: если на эту покупку уже есть плановая
                # операция или сумма вписана руками, прибавлять ещё раз
                # значит удвоить расход.
                is_computed = False
                if plan == _ZERO:
                    from_saving = saving_expense.get((cat.category_id, i), _ZERO)
                    if from_saving > _ZERO:
                        plan = from_saving
                        is_computed = True
                fact = fact_map.get(key_f, _ZERO)
                note = note_map.get(key_p, "")
                cells.append({
                    "plan": plan, "plan_manual": pm, "plan_planned": pp,
                    "fact": fact, "deviation": fact - plan, "note": note,
                    "plan_unknown": key_p in planned_unknown,
                    "is_computed": is_computed,
                })
                total_plan += plan
                total_plan_manual += pm
                total_plan_planned += pp
                total_fact += fact
                consumed_fact.add(key_f)
                consumed_planned.add(key_p)
            return {
                "category_id": cat.category_id,
                "title": cat.title,
                "is_system": cat.is_system,
                "is_credit": cat.category_id == system_credit_repayment_id,
                "kind": kind,
                "parent_id": cat.parent_id,
                "depth": 0 if (cat.parent_id is None or (hidden_category_ids and cat.parent_id in hidden_category_ids)) else 1,
                "cells": cells,
                "total": {
                    "plan": total_plan, "plan_manual": total_plan_manual,
                    "plan_planned": total_plan_planned,
                    "fact": total_fact, "deviation": total_fact - total_plan,
                },
            }

        def _sort_hierarchically(categories):
            parents = []
            children_by_parent = {}
            for cat in categories:
                if cat.parent_id is None:
                    parents.append(cat)
                else:
                    children_by_parent.setdefault(cat.parent_id, []).append(cat)
            parents.sort(key=lambda c: (c.sort_order, c.title))
            result = []
            parent_ids = {p.category_id for p in parents}
            for parent in parents:
                result.append(parent)
                if parent.category_id in children_by_parent:
                    children = sorted(children_by_parent[parent.category_id], key=lambda c: (c.sort_order, c.title))
                    result.extend(children)
            for pid, children in children_by_parent.items():
                if pid not in parent_ids:
                    result.extend(sorted(children, key=lambda c: (c.sort_order, c.title)))
            return result

        income_rows = [_build_row(c, "INCOME") for c in _sort_hierarchically(active_income)]
        expense_rows = [_build_row(c, "EXPENSE") for c in _sort_hierarchically(active_expense)]

        # Patch credit repayment row: its fact comes from REGULAR→CREDIT transfers, not expense txs
        if system_credit_repayment_id is not None:
            for row in expense_rows:
                if row["category_id"] == system_credit_repayment_id:
                    for i, cell in enumerate(row["cells"]):
                        cf = credit_fact_map.get(i, _ZERO)
                        cell["fact"] = cf
                        cell["deviation"] = cf - cell["plan"]
                    row["total"]["fact"] = sum(credit_fact_map.get(i, _ZERO) for i in range(n))
                    row["total"]["deviation"] = row["total"]["fact"] - row["total"]["plan"]
                    break

        # --- Parent aggregation: parent plan = sum(children), parent fact = own + children ---
        self._apply_parent_aggregation(income_rows, n)
        self._apply_parent_aggregation(expense_rows, n)

        # --- Average fact column (optional) ---
        # Считаем от текущего месяца, а не от первого показанного. Иначе
        # при листании бюджета вперёд «последние 3 месяца» попадали бы в
        # будущее и среднее молча обнулялось. Текущий месяц не берём — он
        # ещё не закончился.
        _today = today_local()
        avg_before_date = date_type(_today.year, _today.month, 1)

        if avg_months > 0:
            avg_map = self._aggregate_avg_fact(account_id, avg_months, avg_before_date)
            for row in income_rows + expense_rows:
                avg, used = avg_map.get((row["category_id"], row["kind"]), (_ZERO, 0))
                row["avg_fact"] = avg
                row["avg_months_used"] = used
            self._apply_avg_parent_aggregation(income_rows)
            self._apply_avg_parent_aggregation(expense_rows)
        else:
            for row in income_rows + expense_rows:
                row["avg_fact"] = _ZERO
                row["avg_months_used"] = 0

        # --- "Прочие" (uncategorized/system) ---
        other_income = self._build_other_row(
            fact_map, planned_map, manual_map, consumed_fact, consumed_planned,
            "INCOME", system_other_income_id, n, has_manual, planned_unknown,
        )
        other_expense = self._build_other_row(
            fact_map, planned_map, manual_map, consumed_fact, consumed_planned,
            "EXPENSE", system_other_expense_id, n, has_manual, planned_unknown,
        )

        # --- Section totals ---
        income_totals = self._sum_section(income_rows, other_income, n)
        expense_totals = self._sum_section(expense_rows, other_expense, n)

        # Attach avg totals (sum of top-level rows only — depth==0)
        income_totals["avg_total"] = sum(
            r["avg_fact"] for r in income_rows if r.get("depth", 0) == 0
        )
        expense_totals["avg_total"] = sum(
            r["avg_fact"] for r in expense_rows if r.get("depth", 0) == 0
        )

        # --- Result (income - expense) ---
        result_cells = []
        for i in range(n):
            rp = income_totals["cells"][i]["plan"] - expense_totals["cells"][i]["plan"]
            rf = income_totals["cells"][i]["fact"] - expense_totals["cells"][i]["fact"]
            result_cells.append({"plan": rp, "fact": rf})
        result_total = {
            "plan": income_totals["total"]["plan"] - expense_totals["total"]["plan"],
            "fact": income_totals["total"]["fact"] - expense_totals["total"]["fact"],
        }

        # --- Goals (savings) section ---
        goal_rows, goal_totals = self._build_goal_section(
            account_id, periods, n, has_manual, base_granularity, budget_variant_id, hidden_goal_ids,
        )

        # Средний взнос по цели — та же мерка, что у статей: с чем сверять
        # план, когда решаешь, сколько откладывать в этом месяце.
        if avg_months > 0:
            goal_avg = self._aggregate_goal_avg_fact(account_id, avg_months, avg_before_date)
            for row in goal_rows:
                avg, used = goal_avg.get(row["goal_id"], (_ZERO, 0))
                row["avg_fact"] = avg
                row["avg_months_used"] = used
            goal_totals["avg_total"] = sum(
                (r["avg_fact"] for r in goal_rows), _ZERO
            )
        else:
            for row in goal_rows:
                row["avg_fact"] = _ZERO
                row["avg_months_used"] = 0

        # Credit repayment is now included in expense_rows (sorted by sort_order)
        credit_row = None

        # --- Долги со сроком: «вернут» и «отдать» ---
        debt_lent, debt_borrowed = self._build_debt_sections(account_id, periods, n)

        # --- Withdrawal (SAVINGS→REGULAR) section ---
        withdrawal_rows, withdrawal_totals = self._build_withdrawal_section(
            account_id, periods, n, has_manual, budget_variant_id, hidden_withdrawal_goal_ids,
        )

        # --- Wallet balance (REGULAR wallets only, for balance forecast row) ---
        wallet_balance = int(
            self.db.query(func.coalesce(func.sum(WalletBalance.balance), 0))
            .filter(
                WalletBalance.account_id == account_id,
                WalletBalance.wallet_type == "REGULAR",
                WalletBalance.is_archived == False,
            )
            .scalar() or 0
        )

        # Есть ли в периоде хоть какой-то факт. Нужно интерфейсу: будущая
        # колонка по умолчанию показывает только план, и внесённые заранее
        # деньги в ней негде было увидеть.
        sections_with_fact = (income_totals, expense_totals, goal_totals, withdrawal_totals)
        for i, period in enumerate(periods):
            has_fact = False
            for section in sections_with_fact:
                cells = (section or {}).get("cells") or []
                if i < len(cells) and (cells[i].get("fact") or _ZERO) != _ZERO:
                    has_fact = True
                    break
            period["has_fact"] = has_fact

        return {
            "grain": grain,
            "range_count": range_count,
            "periods": periods,
            "income_rows": income_rows,
            "expense_rows": expense_rows,
            "other_income": other_income,
            "other_expense": other_expense,
            "income_totals": income_totals,
            "expense_totals": expense_totals,
            "result": {"cells": result_cells, "total": result_total},
            "goal_rows": goal_rows,
            "goal_totals": goal_totals,
            "credit_row": credit_row,
            "withdrawal_rows": withdrawal_rows,
            "withdrawal_totals": withdrawal_totals,
            "debt_lent": debt_lent,
            "debt_borrowed": debt_borrowed,
            "avg_months": avg_months,
            "wallet_balance": wallet_balance,
        }

    # ------------------------------------------------------------------
    # Долги людям и от людей
    # ------------------------------------------------------------------

    def _build_debt_sections(
        self, account_id: int, periods: List[Dict], n: int,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Долги со сроком — отдельными строками в бюджете.

        «Мне вернут 25 000 в марте» было видно только на странице долгов:
        в бюджете марта этих денег не было, и месяц выглядел беднее, чем
        он есть.

        План ставится в месяц срока и равен непогашенному остатку: уже
        отданное показано фактом в своих месяцах, и складывать их заново
        значило бы задвоить. Долги без срока не показываем вовсе — ставить
        их некуда.

        Возвращает (мне вернут, я отдам).
        """
        from app.infrastructure.db.models import DebtModel, DebtPaymentModel

        debts = (
            self.db.query(DebtModel)
            .filter(DebtModel.account_id == account_id)
            .all()
        )
        if not debts:
            empty = self._empty_debt_section(n)
            return empty, dict(empty)

        paid_rows = (
            self.db.query(
                DebtPaymentModel.debt_id,
                DebtPaymentModel.paid_date,
                DebtPaymentModel.amount,
            )
            .filter(DebtPaymentModel.account_id == account_id)
            .all()
        )

        paid_total: Dict[int, Decimal] = {}
        paid_by_period: Dict[Tuple[int, int], Decimal] = {}
        for debt_id, paid_date, amount in paid_rows:
            val = Decimal(str(amount))
            paid_total[debt_id] = paid_total.get(debt_id, _ZERO) + val
            for p in periods:
                if p["range_start"] <= paid_date < p["range_end"]:
                    key = (debt_id, p["index"])
                    paid_by_period[key] = paid_by_period.get(key, _ZERO) + val
                    break

        sections: Dict[str, List[Dict[str, Any]]] = {"LENT": [], "BORROWED": []}
        for d in debts:
            remaining = max(_ZERO, Decimal(str(d.amount)) - paid_total.get(d.debt_id, _ZERO))

            due_idx = None
            if d.due_date is not None:
                for p in periods:
                    if p["range_start"] <= d.due_date < p["range_end"]:
                        due_idx = p["index"]
                        break

            cells = []
            total_plan = _ZERO
            total_fact = _ZERO
            for i in range(n):
                fact = paid_by_period.get((d.debt_id, i), _ZERO)
                # Остаток уже без всех платежей. Но платёж, сделанный в
                # месяце срока, показан здесь же фактом — и «план минус
                # факт» вычел бы его второй раз: по долгу в 14 720 с
                # возвратом 4 720 выходило, что отдать осталось 5 280
                # вместо 10 000. Поэтому в план месяца срока такие
                # платежи возвращаются, и строка говорит то же, что
                # карточка долга: «10 000 из 14 720».
                plan = (remaining + fact) if i == due_idx else _ZERO
                cells.append({"plan": plan, "fact": fact, "deviation": fact - plan})
                total_plan += plan
                total_fact += fact

            if total_plan == _ZERO and total_fact == _ZERO:
                continue

            sections[d.direction].append({
                "debt_id": d.debt_id,
                "title": d.counterparty,
                "due_date": d.due_date,
                "is_closed": d.status != "OPEN",
                "cells": cells,
                "total": {
                    "plan": total_plan, "fact": total_fact,
                    "deviation": total_fact - total_plan,
                },
            })

        return (
            self._debt_totals(sections["LENT"], n),
            self._debt_totals(sections["BORROWED"], n),
        )

    @staticmethod
    def _empty_debt_section(n: int) -> Dict[str, Any]:
        return {
            "rows": [],
            "cells": [{"plan": _ZERO, "fact": _ZERO, "deviation": _ZERO} for _ in range(n)],
            "total": {"plan": _ZERO, "fact": _ZERO, "deviation": _ZERO},
        }

    @staticmethod
    def _debt_totals(rows: List[Dict[str, Any]], n: int) -> Dict[str, Any]:
        cells = []
        total_plan = _ZERO
        total_fact = _ZERO
        for i in range(n):
            plan = sum((r["cells"][i]["plan"] for r in rows), _ZERO)
            fact = sum((r["cells"][i]["fact"] for r in rows), _ZERO)
            cells.append({"plan": plan, "fact": fact, "deviation": fact - plan})
            total_plan += plan
            total_fact += fact
        return {
            "rows": rows,
            "cells": cells,
            "total": {
                "plan": total_plan, "fact": total_fact,
                "deviation": total_fact - total_plan,
            },
        }

    # ------------------------------------------------------------------
    # Разбор строки «Прочие»
    # ------------------------------------------------------------------

    def other_breakdown(
        self,
        account_id: int,
        *,
        kind: str,
        year: int,
        month: int,
        budget_variant_id: int | None = None,
        hidden_category_ids: set | None = None,
    ) -> List[Dict[str, Any]]:
        """Из чего складывается «Прочие» за месяц: статья → план и факт.

        В «Прочие» попадает всё, чему в таблице не досталось строки:
        скрытые статьи и архивные. Сумма там видна, а что внутри — нет,
        и редкий расход вроде годового интернета становился безымянным.

        Считается теми же агрегаторами, что и сама строка, иначе разбивка
        разошлась бы с итогом при первой же правке.
        """
        periods = self._compute_periods("month", 1, date_type(year, month, 1), year, month)

        fact_map = self._aggregate_fact_bucketed(account_id, periods)
        planned_map = self._aggregate_planned_bucketed(account_id, periods)
        manual_map, _notes = self._load_manual_plans_ranged(account_id, periods, budget_variant_id)

        categories = self.db.query(CategoryInfo).filter(
            CategoryInfo.account_id == account_id,
        ).all()
        by_id = {c.category_id: c for c in categories}

        # Строку в таблице получают активные несистемные статьи, кроме
        # скрытых. Всё остальное сливается в «Прочие».
        hidden = hidden_category_ids or set()
        shown = {
            c.category_id for c in categories
            if c.category_type == kind
            and not c.is_archived
            and (not c.is_system or c.title == SYSTEM_CREDIT_REPAYMENT_TITLE)
            and c.category_id not in hidden
        }

        # Системная статья «Прочие»: её собственная вписанная руками сумма
        # — единственная ручная часть строки.
        system_other_id = next(
            (c.category_id for c in categories
             if c.is_system and c.category_type == kind
             and c.title != SYSTEM_CREDIT_REPAYMENT_TITLE),
            None,
        )

        acc: Dict[int, Dict[str, Decimal]] = {}

        def _slot(cat_id: int) -> Dict[str, Decimal]:
            return acc.setdefault(cat_id, {"plan_manual": _ZERO, "plan_planned": _ZERO, "fact": _ZERO})

        for (cat_id, k, idx), val in planned_map.items():
            if k == kind and idx == 0 and cat_id not in shown:
                _slot(cat_id)["plan_planned"] += val
        for (cat_id, k, idx), val in fact_map.items():
            if k == kind and idx == 0 and cat_id not in shown:
                _slot(cat_id)["fact"] += val

        # Ручные суммы берём только у самой «Прочие»: строка так и
        # считается. Ручной план скрытой статьи в бюджет не попадает
        # вовсе — это отдельная дыра, и подменять её здесь нельзя,
        # иначе разбивка разойдётся с итогом.
        if system_other_id is not None:
            manual_own = manual_map.get((system_other_id, kind, 0), _ZERO)
            if manual_own != _ZERO:
                _slot(system_other_id)["plan_manual"] += manual_own

        rows: List[Dict[str, Any]] = []
        for cat_id, v in acc.items():
            plan = v["plan_manual"] + v["plan_planned"]
            if plan == _ZERO and v["fact"] == _ZERO:
                continue
            cat = by_id.get(cat_id)
            rows.append({
                "category_id": cat_id,
                "title": cat.title if cat else "Без статьи",
                "plan": plan,
                "plan_manual": v["plan_manual"],
                "plan_planned": v["plan_planned"],
                "fact": v["fact"],
                "is_hidden": cat_id in hidden,
                "is_archived": bool(cat and cat.is_archived),
                "is_system": bool(cat and cat.is_system),
            })

        # Крупное сверху: обычно ищут глазами самую заметную сумму
        rows.sort(key=lambda r: (max(r["plan"], r["fact"])), reverse=True)
        return rows

    # ------------------------------------------------------------------
    # Period computation
    # ------------------------------------------------------------------

    def _compute_periods(
        self,
        grain: str,
        range_count: int,
        anchor_date: date_type,
        anchor_year: int,
        anchor_month: int,
    ) -> List[Dict[str, Any]]:
        periods = []
        for i in range(range_count):
            shifted, y, m = self._shift_anchor(grain, anchor_date, anchor_year, anchor_month, i)
            start, end = self._date_range(grain, shifted, y, m)
            periods.append({
                "index": i,
                "label": self._period_label(grain, start, end, y, m),
                "short_label": self._short_label(grain, start, y, m),
                "range_start": start,
                "range_end": end,
                "year": y,
                "month": m,
                "has_manual_plan": grain == "month",
            })
        return periods

    @staticmethod
    def _shift_anchor(
        grain: str, anchor: date_type, year: int, month: int, offset: int,
    ) -> Tuple[date_type, int, int]:
        if grain == "day":
            d = anchor + timedelta(days=offset)
            return d, d.year, d.month
        elif grain == "week":
            d = anchor + timedelta(weeks=offset)
            return d, d.year, d.month
        elif grain == "month":
            total = year * 12 + (month - 1) + offset
            y = total // 12
            m = total % 12 + 1
            return date_type(y, m, 1), y, m
        else:  # year
            y = year + offset
            return date_type(y, 1, 1), y, 1

    @staticmethod
    def _date_range(grain: str, d: date_type, year: int, month: int) -> Tuple[date_type, date_type]:
        if grain == "day":
            return d, d + timedelta(days=1)
        elif grain == "week":
            monday = d - timedelta(days=d.weekday())
            return monday, monday + timedelta(days=7)
        elif grain == "month":
            start = date_type(year, month, 1)
            end = date_type(year + 1, 1, 1) if month == 12 else date_type(year, month + 1, 1)
            return start, end
        else:  # year
            return date_type(year, 1, 1), date_type(year + 1, 1, 1)

    @staticmethod
    def _period_label(grain: str, start: date_type, end: date_type, year: int, month: int) -> str:
        if grain == "day":
            wd = DAY_NAMES_SHORT[start.weekday()]
            return f"{wd}, {start.strftime('%d.%m.%Y')}"
        elif grain == "week":
            end_day = end - timedelta(days=1)
            return f"{start.strftime('%d.%m')} – {end_day.strftime('%d.%m.%Y')}"
        elif grain == "month":
            return f"{MONTH_NAMES.get(month, str(month))} {year}"
        else:
            return str(year)

    @staticmethod
    def _short_label(grain: str, start: date_type, year: int, month: int) -> str:
        if grain == "day":
            return start.strftime("%d.%m")
        elif grain == "week":
            end_day = start + timedelta(days=6)
            return f"{start.strftime('%d.%m')}–{end_day.strftime('%d.%m')}"
        elif grain == "month":
            return f"{SHORT_MONTH_NAMES.get(month, str(month))} {year % 100:02d}"
        else:
            return str(year)

    # ------------------------------------------------------------------
    # Data aggregation — single query per source
    # ------------------------------------------------------------------

    def _aggregate_fact_bucketed(
        self, account_id: int, periods: List[Dict],
    ) -> Dict[Tuple, Decimal]:
        if not periods:
            return {}
        global_start = periods[0]["range_start"]
        global_end = periods[-1]["range_end"]
        dt_start = datetime(global_start.year, global_start.month, global_start.day)
        dt_end = datetime(global_end.year, global_end.month, global_end.day)

        whens = []
        for p in periods:
            s = p["range_start"]
            e = p["range_end"]
            cond = and_(
                BUDGET_DT >= datetime(s.year, s.month, s.day),
                BUDGET_DT < datetime(e.year, e.month, e.day),
            )
            whens.append((cond, literal(p["index"])))

        period_col = case(*whens, else_=literal(-1)).label("period_idx")

        rows = (
            self.db.query(
                TransactionFeed.category_id,
                TransactionFeed.operation_type,
                period_col,
                func.sum(TransactionFeed.amount).label("total"),
            )
            .filter(
                TransactionFeed.account_id == account_id,
                TransactionFeed.operation_type.in_(["INCOME", "EXPENSE"]),
                BUDGET_DT >= dt_start,
                BUDGET_DT < dt_end,
            )
            .group_by(
                TransactionFeed.category_id,
                TransactionFeed.operation_type,
                period_col,
            )
            .all()
        )

        result: Dict[Tuple, Decimal] = {}
        for row in rows:
            if row.period_idx >= 0:
                result[(row.category_id, row.operation_type, row.period_idx)] = row.total or _ZERO
        return result

    def _aggregate_avg_fact(
        self, account_id: int, lookback_months: int, before_date: date_type,
    ) -> Dict[Tuple[int, str], Tuple[Decimal, int]]:
        """Средний месячный факт по (статья, тип) за N закрытых месяцев.

        Возвращает (среднее, в скольких месяцах из N факт вообще был).
        Второе число нужно подписи: статья, по которой тратили один
        месяц из трёх, иначе молча выглядела бы втрое дешевле.

        Делим всегда на N, а не на число месяцев с тратами: вопрос
        «сколько в среднем уходит в месяц», а месяц без трат — такой же
        месяц.
        """
        total_m = before_date.year * 12 + (before_date.month - 1) - lookback_months
        start = date_type(total_m // 12, total_m % 12 + 1, 1)
        dt_start = datetime(start.year, start.month, start.day)
        dt_end = datetime(before_date.year, before_date.month, before_date.day)

        rows = (
            self.db.query(
                TransactionFeed.category_id,
                TransactionFeed.operation_type,
                extract("year", BUDGET_DT).label("yr"),
                extract("month", BUDGET_DT).label("mo"),
                func.sum(TransactionFeed.amount).label("total"),
            )
            .filter(
                TransactionFeed.account_id == account_id,
                TransactionFeed.operation_type.in_(["INCOME", "EXPENSE"]),
                BUDGET_DT >= dt_start,
                BUDGET_DT < dt_end,
            )
            .group_by(
                TransactionFeed.category_id,
                TransactionFeed.operation_type,
                extract("year", BUDGET_DT),
                extract("month", BUDGET_DT),
            )
            .all()
        )

        sums: Dict[Tuple[int, str], Decimal] = {}
        months_used: Dict[Tuple[int, str], int] = {}
        for r in rows:
            key = (r.category_id, r.operation_type)
            val = r.total or _ZERO
            sums[key] = sums.get(key, _ZERO) + val
            if val != _ZERO:
                months_used[key] = months_used.get(key, 0) + 1

        n = Decimal(lookback_months)
        return {
            key: (total / n, months_used.get(key, 0))
            for key, total in sums.items()
        }

    def _aggregate_goal_avg_fact(
        self, account_id: int, lookback_months: int, before_date: date_type,
    ) -> Dict[int, Tuple[Decimal, int]]:
        """Средний месячный взнос по каждой цели за N закрытых месяцев.

        Факт по цели — это перевод с обычного кошелька на накопительный,
        тот же источник, что и в основной таблице (_aggregate_goal_fact_
        bucketed). Возврат из накоплений факт не уменьшает: решение
        отложить и решение потратить отложенное — разные события, и
        второе живёт в разделе «Взять из отложенного».

        Делим на N, а не на число месяцев со взносами: вопрос «сколько
        в среднем откладываю в месяц», и месяц без взноса — такой же месяц.
        """
        total_m = before_date.year * 12 + (before_date.month - 1) - lookback_months
        start = date_type(total_m // 12, total_m % 12 + 1, 1)
        dt_start = datetime(start.year, start.month, start.day)
        dt_end = datetime(before_date.year, before_date.month, before_date.day)

        from_wallet = self.db.query(
            WalletBalance.wallet_id, WalletBalance.wallet_type,
        ).subquery("from_wallet_avg")

        rows = (
            self.db.query(
                TransactionFeed.to_goal_id,
                extract("year", BUDGET_DT).label("yr"),
                extract("month", BUDGET_DT).label("mo"),
                func.sum(TransactionFeed.amount).label("total"),
            )
            .join(from_wallet, TransactionFeed.from_wallet_id == from_wallet.c.wallet_id)
            .filter(
                TransactionFeed.account_id == account_id,
                TransactionFeed.operation_type == "TRANSFER",
                TransactionFeed.to_goal_id.isnot(None),
                from_wallet.c.wallet_type == "REGULAR",
                BUDGET_DT >= dt_start,
                BUDGET_DT < dt_end,
            )
            .group_by(
                TransactionFeed.to_goal_id,
                extract("year", BUDGET_DT),
                extract("month", BUDGET_DT),
            )
            .all()
        )

        sums: Dict[int, Decimal] = {}
        months_used: Dict[int, int] = {}
        for r in rows:
            val = r.total or _ZERO
            sums[r.to_goal_id] = sums.get(r.to_goal_id, _ZERO) + val
            if val != _ZERO:
                months_used[r.to_goal_id] = months_used.get(r.to_goal_id, 0) + 1

        n = Decimal(lookback_months)
        return {
            goal_id: (total / n, months_used.get(goal_id, 0))
            for goal_id, total in sums.items()
        }

    @staticmethod
    def _apply_avg_parent_aggregation(rows: List[Dict]) -> None:
        """Parent avg_fact += sum of children avg_fact (mirrors _apply_parent_aggregation)."""
        by_id = {r["category_id"]: r for r in rows}
        for row in rows:
            if row.get("depth", 0) == 1 and row.get("parent_id"):
                parent = by_id.get(row["parent_id"])
                if parent is not None:
                    parent["avg_fact"] = parent["avg_fact"] + row["avg_fact"]
                    # У группы «месяцев с данными» — лучшее из детей:
                    # подпись отвечает «насколько полна история», а не
                    # складывается.
                    parent["avg_months_used"] = max(
                        parent.get("avg_months_used", 0),
                        row.get("avg_months_used", 0),
                    )

    def _aggregate_planned_bucketed(
        self, account_id: int, periods: List[Dict],
    ) -> Dict[Tuple, Decimal]:
        if not periods:
            return {}
        global_start = periods[0]["range_start"]
        global_end = periods[-1]["range_end"]

        whens = []
        for p in periods:
            cond = and_(
                OP_OCC_DATE >= p["range_start"],
                OP_OCC_DATE < p["range_end"],
            )
            whens.append((cond, literal(p["index"])))

        period_col = case(*whens, else_=literal(-1)).label("period_idx")

        rows = (
            self.db.query(
                OperationTemplateModel.category_id,
                OperationTemplateModel.kind,
                period_col,
                func.sum(OperationTemplateModel.amount).label("total"),
            )
            .join(
                OperationOccurrence,
                OperationOccurrence.template_id == OperationTemplateModel.template_id,
            )
            .filter(
                OperationTemplateModel.account_id == account_id,
                OperationTemplateModel.is_archived == False,
                OperationTemplateModel.kind.in_(["INCOME", "EXPENSE"]),
                OperationTemplateModel.category_id.isnot(None),
                OP_OCC_DATE >= global_start,
                OP_OCC_DATE < global_end,
                OperationOccurrence.status != "SKIPPED",
            )
            .group_by(
                OperationTemplateModel.category_id,
                OperationTemplateModel.kind,
                period_col,
            )
            .all()
        )

        result: Dict[Tuple, Decimal] = {}
        for row in rows:
            if row.period_idx >= 0:
                result[(row.category_id, row.kind, row.period_idx)] = row.total or _ZERO
        return result

    def _aggregate_planned_unknown_bucketed(
        self, account_id: int, periods: List[Dict],
    ) -> set:
        """(category_id, kind, period_idx) со ЗАПЛАНИРОВАННОЙ операцией без суммы.

        amount IS NULL → сумма не задана. В план такие операции дают 0, но по
        статье движение ожидается — фронт рисует точку вместо «—».
        """
        if not periods:
            return set()
        global_start = periods[0]["range_start"]
        global_end = periods[-1]["range_end"]

        whens = []
        for p in periods:
            cond = and_(
                OP_OCC_DATE >= p["range_start"],
                OP_OCC_DATE < p["range_end"],
            )
            whens.append((cond, literal(p["index"])))
        period_col = case(*whens, else_=literal(-1)).label("period_idx")

        rows = (
            self.db.query(
                OperationTemplateModel.category_id,
                OperationTemplateModel.kind,
                period_col,
            )
            .join(
                OperationOccurrence,
                OperationOccurrence.template_id == OperationTemplateModel.template_id,
            )
            .filter(
                OperationTemplateModel.account_id == account_id,
                OperationTemplateModel.is_archived == False,
                OperationTemplateModel.kind.in_(["INCOME", "EXPENSE"]),
                OperationTemplateModel.category_id.isnot(None),
                OperationTemplateModel.amount.is_(None),
                OP_OCC_DATE >= global_start,
                OP_OCC_DATE < global_end,
                OperationOccurrence.status != "SKIPPED",
            )
            .group_by(
                OperationTemplateModel.category_id,
                OperationTemplateModel.kind,
                period_col,
            )
            .all()
        )
        return {(r.category_id, r.kind, r.period_idx) for r in rows if r.period_idx >= 0}

    def _load_manual_plans_ranged(
        self, account_id: int, periods: List[Dict],
        budget_variant_id: int | None = None,
    ) -> Tuple[Dict[Tuple, Decimal], Dict[Tuple, str]]:
        """Load monthly budget plans and notes, mapped into period buckets.

        Returns (plan_map, note_map).
        """
        if not periods:
            return {}, {}

        # Find the global month range spanned by all periods
        global_start = periods[0]["range_start"]
        global_end = periods[-1]["range_end"]

        # Load all budget months in the date range
        q = (
            self.db.query(BudgetMonth)
            .filter(
                BudgetMonth.account_id == account_id,
                # month start >= global_start and month start < global_end
                BudgetMonth.year * 100 + BudgetMonth.month >= global_start.year * 100 + global_start.month,
                BudgetMonth.year * 100 + BudgetMonth.month <= global_end.year * 100 + global_end.month,
            )
        )
        if budget_variant_id is not None:
            q = q.filter(BudgetMonth.budget_variant_id == budget_variant_id)
        budget_months = q.all()
        if not budget_months:
            return {}, {}

        # Map each budget_month to the period(s) it falls into
        bm_to_periods: Dict[int, List[int]] = {}
        for bm in budget_months:
            bm_start = date_type(bm.year, bm.month, 1)
            for p in periods:
                if p["range_start"] <= bm_start < p["range_end"]:
                    bm_to_periods.setdefault(bm.id, []).append(p["index"])
                    break

        if not bm_to_periods:
            return {}, {}

        lines = (
            self.db.query(BudgetLine)
            .filter(BudgetLine.budget_month_id.in_(list(bm_to_periods.keys())))
            .all()
        )

        result: Dict[Tuple, Decimal] = {}
        notes: Dict[Tuple, str] = {}
        for line in lines:
            for period_idx in bm_to_periods.get(line.budget_month_id, []):
                key = (line.category_id, line.kind, period_idx)
                result[key] = result.get(key, _ZERO) + line.plan_amount
                if line.note:
                    notes[key] = line.note
        return result, notes

    # ------------------------------------------------------------------
    # Row helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_other_row(
        fact_map: Dict, planned_map: Dict, manual_map: Dict,
        consumed_fact: set, consumed_planned: set,
        kind: str, system_cat_id: int | None,
        n: int, has_manual: bool, planned_unknown: set | None = None,
    ) -> Dict[str, Any]:
        cells = []
        total_plan = _ZERO
        total_pm = _ZERO
        total_pp = _ZERO
        total_fact = _ZERO
        for i in range(n):
            # Разбор по статьям нужен для остатка: «Прочие» это мешок из
            # нескольких статей, и вычитать факт одной из плана другой
            # нельзя (см. plan_rest ниже).
            fact_by_cat: Dict[Any, Decimal] = {}
            for key, val in fact_map.items():
                if key not in consumed_fact and key[1] == kind and key[2] == i:
                    fact_by_cat[key[0]] = fact_by_cat.get(key[0], _ZERO) + val
            plan_by_cat: Dict[Any, Decimal] = {}
            for key, val in planned_map.items():
                if key not in consumed_planned and key[1] == kind and key[2] == i:
                    plan_by_cat[key[0]] = plan_by_cat.get(key[0], _ZERO) + val

            fact = sum(fact_by_cat.values(), _ZERO)
            planned = sum(plan_by_cat.values(), _ZERO)
            manual = _ZERO
            if has_manual and system_cat_id is not None:
                manual = manual_map.get((system_cat_id, kind, i), _ZERO)
            plan = (manual + planned) if has_manual else planned
            unknown = bool(planned_unknown) and any(
                k not in consumed_planned and k[1] == kind and k[2] == i
                for k in planned_unknown
            )

            # Остаток считаем по каждой статье отдельно и складываем
            # только положительные. Иначе неоплаченная плановая операция
            # на 12 000 по скрытой статье «съедалась» фактом 6 911 по
            # другим статьям, и выходило, что платить осталось 5 089, —
            # хотя те 12 000 не тронуты. Та же конвенция, что у строки-
            # группы: перерасход по статье даёт 0, а не минус.
            rest_planned = sum(
                (max(_ZERO, p - fact_by_cat.get(cid, _ZERO)) for cid, p in plan_by_cat.items()),
                _ZERO,
            )
            # Ручная сумма — резерв на мелочь, а не план конкретной статьи:
            # её гасит любой факт, которому своего плана не нашлось.
            loose_fact = sum(
                (max(_ZERO, f - plan_by_cat.get(cid, _ZERO)) for cid, f in fact_by_cat.items()),
                _ZERO,
            )
            plan_rest = rest_planned + max(_ZERO, manual - loose_fact)

            cells.append({
                "plan": plan, "plan_manual": manual, "plan_planned": planned,
                "fact": fact, "deviation": fact - plan, "plan_unknown": unknown,
                "plan_rest": plan_rest,
            })
            total_plan += plan
            total_pm += manual
            total_pp += planned
            total_fact += fact
        return {
            "cells": cells,
            "total": {
                "plan": total_plan, "plan_manual": total_pm, "plan_planned": total_pp,
                "fact": total_fact, "deviation": total_fact - total_plan,
            },
        }

    @staticmethod
    def _apply_parent_aggregation(rows: List[Dict], n: int) -> None:
        """Aggregate parent rows: plan = sum(children plans), fact = own + children facts.

        Parent rows that have children in the list become group headers.
        Children are marked is_child=True and excluded from section totals.
        """
        row_by_id = {r["category_id"]: r for r in rows}
        children_by_parent: Dict[int, List[Dict]] = {}
        for r in rows:
            if r["parent_id"] is not None and r["parent_id"] in row_by_id:
                children_by_parent.setdefault(r["parent_id"], []).append(r)

        for parent_id, children in children_by_parent.items():
            parent_row = row_by_id[parent_id]
            parent_row["is_group"] = True
            for child in children:
                child["is_child"] = True

            for i in range(n):
                own_fact = parent_row["cells"][i]["fact"]
                own_pm = parent_row["cells"][i]["plan_manual"]
                own_pp = parent_row["cells"][i]["plan_planned"]
                child_plan = sum(ch["cells"][i]["plan"] for ch in children)
                child_pm = sum(ch["cells"][i]["plan_manual"] for ch in children)
                child_pp = sum(ch["cells"][i]["plan_planned"] for ch in children)
                child_fact = sum(ch["cells"][i]["fact"] for ch in children)
                agg_fact = own_fact + child_fact
                agg_pm = own_pm + child_pm
                agg_pp = own_pp + child_pp
                agg_plan = agg_pm + agg_pp
                parent_row["cells"][i]["plan"] = agg_plan
                parent_row["cells"][i]["plan_manual"] = agg_pm
                parent_row["cells"][i]["plan_planned"] = agg_pp
                parent_row["cells"][i]["fact"] = agg_fact
                parent_row["cells"][i]["deviation"] = agg_fact - agg_plan
                # Точка «без суммы» поднимается на группу, если она есть у своей строки или у детей
                parent_row["cells"][i]["plan_unknown"] = (
                    parent_row["cells"][i].get("plan_unknown", False)
                    or any(ch["cells"][i].get("plan_unknown", False) for ch in children)
                )

            # Update totals
            parent_row["total"]["plan"] = sum(parent_row["cells"][i]["plan"] for i in range(n))
            parent_row["total"]["plan_manual"] = sum(parent_row["cells"][i]["plan_manual"] for i in range(n))
            parent_row["total"]["plan_planned"] = sum(parent_row["cells"][i]["plan_planned"] for i in range(n))
            parent_row["total"]["fact"] = sum(parent_row["cells"][i]["fact"] for i in range(n))
            parent_row["total"]["deviation"] = parent_row["total"]["fact"] - parent_row["total"]["plan"]

    @staticmethod
    def _sum_section(
        rows: List[Dict], other: Dict, n: int,
    ) -> Dict[str, Any]:
        # Exclude is_child rows to avoid double counting with parent groups
        summed = [r for r in rows if not r.get("is_child")]
        cells = []
        total_plan = _ZERO
        total_pm = _ZERO
        total_pp = _ZERO
        total_fact = _ZERO
        for i in range(n):
            p = sum((r["cells"][i]["plan"] for r in summed), _ZERO) + other["cells"][i]["plan"]
            pm = sum((r["cells"][i]["plan_manual"] for r in summed), _ZERO) + other["cells"][i]["plan_manual"]
            pp = sum((r["cells"][i]["plan_planned"] for r in summed), _ZERO) + other["cells"][i]["plan_planned"]
            f = sum((r["cells"][i]["fact"] for r in summed), _ZERO) + other["cells"][i]["fact"]
            cells.append({"plan": p, "plan_manual": pm, "plan_planned": pp, "fact": f, "deviation": f - p})
            total_plan += p
            total_pm += pm
            total_pp += pp
            total_fact += f
        return {
            "cells": cells,
            "total": {
                "plan": total_plan, "plan_manual": total_pm, "plan_planned": total_pp,
                "fact": total_fact, "deviation": total_fact - total_plan,
            },
        }

    # ------------------------------------------------------------------
    # Goals (savings) section
    # ------------------------------------------------------------------

    def _computed_goal_plans(
        self, account_id: int, periods: List[Dict], has_manual: bool
    ) -> Dict[int, Dict[int, Decimal]]:
        """index периода → {goal_id: расчётный взнос за весь период}.

        Период шире месяца (квартал, год) набирается из всех своих
        месяцев: иначе в годовой колонке стоял бы взнос за один месяц
        вместо суммы за год.

        Период уже месяца (неделя, день) не получает ничего: планы
        заданы помесячно, и дробить их по неделям было бы выдумыванием
        цифр. Поэтому месяц учитывается, только если целиком помещается
        в период.

        Вариант бюджета не на месячной основе планов по месяцам вообще
        не хранит — там и расчётным взяться неоткуда.
        """
        if not has_manual:
            return {}
        from app.application.goal_saving_plans import load_active_plans, plans_for_month

        # Планы грузим один раз: иначе на годовом обзоре выходило по
        # запросу на каждый месяц, все с одинаковым результатом.
        plans = load_active_plans(self.db, account_id)
        if not plans:
            return {}

        out: Dict[int, Dict[int, Decimal]] = {}
        for p in periods:
            acc: Dict[int, Decimal] = {}
            for y, m in _whole_months_in(p["range_start"], p["range_end"]):
                for goal_id, amount in plans_for_month(plans, y, m).items():
                    acc[goal_id] = acc.get(goal_id, _ZERO) + amount
            out[p["index"]] = acc
        return out

    def _computed_target_expenses(
        self, account_id: int, periods: List[Dict], has_manual: bool
    ) -> Dict[Tuple[int, int], Decimal]:
        """(category_id, index периода) → плановый расход из накоплений."""
        if not has_manual:
            return {}
        from app.application.goal_saving_plans import (
            load_active_plans, target_expenses_for_month,
        )

        plans = [p for p in load_active_plans(self.db, account_id)
                 if p.expense_category_id is not None]
        if not plans:
            return {}

        out: Dict[Tuple[int, int], Decimal] = {}
        for p in periods:
            for y, m in _whole_months_in(p["range_start"], p["range_end"]):
                for cat_id, amount in target_expenses_for_month(plans, y, m).items():
                    key = (cat_id, p["index"])
                    out[key] = out.get(key, _ZERO) + amount
        return out

    def _computed_withdrawals(
        self, account_id: int, periods: List[Dict], has_manual: bool
    ) -> Dict[int, Dict[int, Decimal]]:
        """index периода → {goal_id: сколько забрать из отложенного}.

        Как и взносы, собирается из месяцев, целиком попадающих в период.
        """
        if not has_manual:
            return {}
        from app.application.goal_saving_plans import load_active_plans, withdrawals_for_month

        plans = load_active_plans(self.db, account_id)
        if not plans:
            return {}

        out: Dict[int, Dict[int, Decimal]] = {}
        for p in periods:
            acc: Dict[int, Decimal] = {}
            for y, m in _whole_months_in(p["range_start"], p["range_end"]):
                for goal_id, amount in withdrawals_for_month(plans, y, m).items():
                    acc[goal_id] = acc.get(goal_id, _ZERO) + amount
            out[p["index"]] = acc
        return out

    def _build_goal_section(
        self,
        account_id: int,
        periods: List[Dict],
        n: int,
        has_manual: bool,
        base_granularity: str = "MONTH",
        budget_variant_id: int | None = None,
        hidden_goal_ids: set | None = None,
    ) -> Tuple[List[Dict], Dict]:
        """Build goal rows and totals for the savings section."""
        # Load active non-system goals
        goals = (
            self.db.query(GoalInfo)
            .filter(
                GoalInfo.account_id == account_id,
                GoalInfo.is_archived == False,
                GoalInfo.is_system == False,
            )
            .order_by(GoalInfo.sort_order, GoalInfo.title)
            .all()
        )

        if hidden_goal_ids:
            goals = [g for g in goals if g.goal_id not in hidden_goal_ids]

        if not goals:
            empty_totals = {
                "cells": [_zero_cell() for _ in range(n)],
                "total": {"plan": _ZERO, "fact": _ZERO, "deviation": _ZERO},
            }
            return [], empty_totals

        # Aggregate fact: REGULAR→SAVINGS transfers by to_goal_id, bucketed by period
        goal_fact_map, goal_prepaid_map = self._aggregate_goal_fact_bucketed(account_id, periods)

        # Load manual goal plans (available when base stores them)
        if has_manual:
            goal_plan_map, goal_note_map = self._load_goal_plans_ranged(account_id, periods, budget_variant_id)
        else:
            goal_plan_map, goal_note_map = {}, {}

        # Расчётные взносы по накопительным планам — подложка под ручной
        # план: вписанная руками сумма всегда главнее. Считаются на лету,
        # нигде не хранятся (см. app/application/goal_saving_plans.py).
        computed_by_period = self._computed_goal_plans(account_id, periods, has_manual)

        # Build rows
        goal_rows = []
        for goal in goals:
            cells = []
            total_plan = _ZERO
            total_fact = _ZERO
            for i in range(n):
                key = (goal.goal_id, i)
                manual = goal_plan_map.get(key)
                note = goal_note_map.get(key, "")
                # Ноль без комментария — это не «решил не откладывать», а
                # пустая клетка: в таблице она и так выглядит пустой.
                # Считать её ручной правкой нельзя — одна такая строка
                # (а они остаются от прежних правок) навсегда глушила бы
                # накопительный план.
                overridden = manual is not None and (manual != _ZERO or bool(note))
                computed = computed_by_period.get(i, {}).get(goal.goal_id, _ZERO)
                is_computed = not overridden and computed > _ZERO
                if overridden:
                    plan = manual
                elif computed > _ZERO:
                    plan = computed
                else:
                    plan = manual if manual is not None else _ZERO
                fact = goal_fact_map.get(key, _ZERO)
                cells.append({
                    "plan": plan, "fact": fact, "deviation": fact - plan, "note": note,
                    # Фронту нужно показать расчётное иначе, чем вписанное:
                    # иначе непонятно, откуда взялось число.
                    "is_computed": is_computed,
                    # Сколько из факта переведено до начала этого месяца
                    "fact_prepaid": goal_prepaid_map.get(key, _ZERO),
                })
                total_plan += plan
                total_fact += fact
            goal_rows.append({
                "goal_id": goal.goal_id,
                "title": goal.title,
                "currency": goal.currency,
                "cells": cells,
                "total": {"plan": total_plan, "fact": total_fact, "deviation": total_fact - total_plan},
            })

        # Section totals
        totals_cells = []
        t_plan = _ZERO
        t_fact = _ZERO
        for i in range(n):
            p = sum((r["cells"][i]["plan"] for r in goal_rows), _ZERO)
            f = sum((r["cells"][i]["fact"] for r in goal_rows), _ZERO)
            totals_cells.append({"plan": p, "fact": f, "deviation": f - p})
            t_plan += p
            t_fact += f
        goal_totals = {
            "cells": totals_cells,
            "total": {"plan": t_plan, "fact": t_fact, "deviation": t_fact - t_plan},
        }

        return goal_rows, goal_totals

    def _aggregate_goal_fact_bucketed(
        self, account_id: int, periods: List[Dict],
    ) -> Tuple[Dict[Tuple, Decimal], Dict[Tuple, Decimal]]:
        """Aggregate REGULAR→SAVINGS transfers by (to_goal_id, period_idx).

        Возвращает (факт, внесено заранее).

        Only counts transfers FROM REGULAR wallets TO SAVINGS wallets.
        SAVINGS→REGULAR does NOT reduce fact.
        SAVINGS→SAVINGS doesn't affect budget.
        """
        if not periods:
            return {}

        global_start = periods[0]["range_start"]
        global_end = periods[-1]["range_end"]
        dt_start = datetime(global_start.year, global_start.month, global_start.day)
        dt_end = datetime(global_end.year, global_end.month, global_end.day)

        # Build period buckets
        whens = []
        for p in periods:
            s = p["range_start"]
            e = p["range_end"]
            cond = and_(
                BUDGET_DT >= datetime(s.year, s.month, s.day),
                BUDGET_DT < datetime(e.year, e.month, e.day),
            )
            whens.append((cond, literal(p["index"])))

        period_col = case(*whens, else_=literal(-1)).label("period_idx")

        # Alias for wallet type check
        from_wallet = self.db.query(WalletBalance.wallet_id, WalletBalance.wallet_type).subquery("from_wallet")

        # Внесено заранее: перевод сделан раньше того месяца, в который
        # его зачли. Нужно, чтобы в будущем месяце было видно, что часть
        # суммы уже лежит, и остаток не пугал.
        prepaid_col = func.sum(
            case(
                (
                    cast(TransactionFeed.budget_month, TIMESTAMP(timezone=True))
                    > TransactionFeed.occurred_at,
                    TransactionFeed.amount,
                ),
                else_=literal(0),
            )
        ).label("prepaid")

        rows = (
            self.db.query(
                TransactionFeed.to_goal_id,
                period_col,
                func.sum(TransactionFeed.amount).label("total"),
                prepaid_col,
            )
            .join(from_wallet, TransactionFeed.from_wallet_id == from_wallet.c.wallet_id)
            .filter(
                TransactionFeed.account_id == account_id,
                TransactionFeed.operation_type == "TRANSFER",
                TransactionFeed.to_goal_id.isnot(None),
                from_wallet.c.wallet_type == "REGULAR",
                BUDGET_DT >= dt_start,
                BUDGET_DT < dt_end,
            )
            .group_by(TransactionFeed.to_goal_id, period_col)
            .all()
        )

        result: Dict[Tuple, Decimal] = {}
        prepaid: Dict[Tuple, Decimal] = {}
        for row in rows:
            if row.period_idx >= 0:
                key = (row.to_goal_id, row.period_idx)
                result[key] = row.total or _ZERO
                if row.prepaid:
                    prepaid[key] = Decimal(str(row.prepaid))

        # ── Переносы цель→цель (SAVINGS→SAVINGS): ПОЛУЧАТЕЛЬ +N в «Отложить» ──
        # Источник учитывается в «Взять из отложенного» (см. _aggregate_withdrawal…).
        # Считаем только НОВЫЕ переносы (id > рубежа) — историю юзер свёл вручную.
        realloc_cutoff = _goal_realloc_cutoff(self.db)
        to_wallet = self.db.query(
            WalletBalance.wallet_id, WalletBalance.wallet_type,
        ).subquery("to_wallet_realloc")
        realloc_rows = (
            self.db.query(
                TransactionFeed.to_goal_id,
                period_col,
                func.sum(TransactionFeed.amount).label("total"),
                prepaid_col,
            )
            .join(from_wallet, TransactionFeed.from_wallet_id == from_wallet.c.wallet_id)
            .join(to_wallet, TransactionFeed.to_wallet_id == to_wallet.c.wallet_id)
            .filter(
                TransactionFeed.account_id == account_id,
                TransactionFeed.operation_type == "TRANSFER",
                TransactionFeed.from_goal_id.isnot(None),
                TransactionFeed.to_goal_id.isnot(None),
                TransactionFeed.from_goal_id != TransactionFeed.to_goal_id,
                from_wallet.c.wallet_type == "SAVINGS",
                to_wallet.c.wallet_type == "SAVINGS",
                TransactionFeed.transaction_id > realloc_cutoff,
                BUDGET_DT >= dt_start,
                BUDGET_DT < dt_end,
            )
            .group_by(TransactionFeed.to_goal_id, period_col)
            .all()
        )
        for row in realloc_rows:
            if row.period_idx < 0:
                continue
            k_to = (row.to_goal_id, row.period_idx)
            result[k_to] = result.get(k_to, _ZERO) + (row.total or _ZERO)
            # Перенос между целями тоже можно отнести на будущий месяц —
            # пометка должна работать и здесь, иначе одна и та же сумма
            # помечалась бы по-разному в зависимости от источника.
            if row.prepaid:
                prepaid[k_to] = prepaid.get(k_to, _ZERO) + Decimal(str(row.prepaid))

        return result, prepaid

    def _load_goal_plans_ranged(
        self, account_id: int, periods: List[Dict],
        budget_variant_id: int | None = None,
    ) -> Tuple[Dict[Tuple, Decimal], Dict[Tuple, str]]:
        """Load goal plan amounts and notes from budget_goal_plans, aggregated into period buckets.

        Returns (plan_map, note_map).
        """
        if not periods:
            return {}, {}

        global_start = periods[0]["range_start"]
        global_end = periods[-1]["range_end"]

        q = (
            self.db.query(BudgetMonth)
            .filter(
                BudgetMonth.account_id == account_id,
                BudgetMonth.year * 100 + BudgetMonth.month >= global_start.year * 100 + global_start.month,
                BudgetMonth.year * 100 + BudgetMonth.month <= global_end.year * 100 + global_end.month,
            )
        )
        if budget_variant_id is not None:
            q = q.filter(BudgetMonth.budget_variant_id == budget_variant_id)
        budget_months = q.all()
        if not budget_months:
            # Вернуть один {} нельзя: вызов распаковывается в две переменные,
            # и аккаунт без сохранённых месяцев бюджета ронял всю матрицу.
            return {}, {}

        bm_to_periods: Dict[int, List[int]] = {}
        for bm in budget_months:
            bm_start = date_type(bm.year, bm.month, 1)
            for p in periods:
                if p["range_start"] <= bm_start < p["range_end"]:
                    bm_to_periods.setdefault(bm.id, []).append(p["index"])
                    break

        if not bm_to_periods:
            return {}, {}

        plans = (
            self.db.query(BudgetGoalPlan)
            .filter(BudgetGoalPlan.budget_month_id.in_(list(bm_to_periods.keys())))
            .all()
        )

        result: Dict[Tuple, Decimal] = {}
        notes: Dict[Tuple, str] = {}
        for plan in plans:
            for period_idx in bm_to_periods.get(plan.budget_month_id, []):
                key = (plan.goal_id, period_idx)
                result[key] = result.get(key, _ZERO) + plan.plan_amount
                if plan.note:
                    notes[key] = plan.note
        return result, notes

    # ------------------------------------------------------------------
    # Credit repayment section (REGULAR → CREDIT transfers)
    # ------------------------------------------------------------------

    def _build_credit_section(
        self,
        account_id: int,
        periods: List[Dict],
        n: int,
        has_manual: bool,
        manual_map: Dict[Tuple, Decimal],
        note_map: Dict[Tuple, str],
        system_credit_id: int | None,
        hidden_category_ids: set | None,
    ) -> Tuple[Dict | None, Dict]:
        """Build credit repayment row and totals."""
        empty_totals = {
            "cells": [_zero_cell() for _ in range(n)],
            "total": {"plan": _ZERO, "fact": _ZERO, "deviation": _ZERO},
        }

        if system_credit_id is None:
            return None, empty_totals

        if hidden_category_ids and system_credit_id in hidden_category_ids:
            return None, empty_totals

        # Aggregate fact: REGULAR → CREDIT transfers
        credit_fact = self._aggregate_credit_fact_bucketed(account_id, periods)

        cells = []
        total_plan = _ZERO
        total_plan_manual = _ZERO
        total_fact = _ZERO
        for i in range(n):
            key = (system_credit_id, "EXPENSE", i)
            pm = manual_map.get(key, _ZERO) if has_manual else _ZERO
            fact = credit_fact.get(i, _ZERO)
            plan = pm
            note = note_map.get(key, "") if has_manual else ""
            cells.append({
                "plan": plan, "plan_manual": pm, "plan_planned": _ZERO,
                "fact": fact, "deviation": fact - plan, "note": note,
            })
            total_plan += plan
            total_plan_manual += pm
            total_fact += fact

        row = {
            "category_id": system_credit_id,
            "title": SYSTEM_CREDIT_REPAYMENT_TITLE,
            "kind": "EXPENSE",
            "is_system": True,
            "cells": cells,
            "total": {
                "plan": total_plan, "plan_manual": total_plan_manual,
                "plan_planned": _ZERO,
                "fact": total_fact, "deviation": total_fact - total_plan,
            },
        }

        totals = {
            "cells": [dict(c) for c in cells],
            "total": dict(row["total"]),
        }

        return row, totals

    def _aggregate_credit_fact_bucketed(
        self, account_id: int, periods: List[Dict],
    ) -> Dict[int, Decimal]:
        """Aggregate REGULAR→CREDIT transfers by period index.

        Counts transfers FROM REGULAR wallets TO CREDIT wallets.
        """
        if not periods:
            return {}

        global_start = periods[0]["range_start"]
        global_end = periods[-1]["range_end"]
        dt_start = datetime(global_start.year, global_start.month, global_start.day)
        dt_end = datetime(global_end.year, global_end.month, global_end.day)

        whens = []
        for p in periods:
            s = p["range_start"]
            e = p["range_end"]
            cond = and_(
                BUDGET_DT >= datetime(s.year, s.month, s.day),
                BUDGET_DT < datetime(e.year, e.month, e.day),
            )
            whens.append((cond, literal(p["index"])))

        period_col = case(*whens, else_=literal(-1)).label("period_idx")

        from_wallet = self.db.query(
            WalletBalance.wallet_id, WalletBalance.wallet_type,
        ).subquery("from_w")
        to_wallet = self.db.query(
            WalletBalance.wallet_id, WalletBalance.wallet_type,
        ).subquery("to_w")

        rows = (
            self.db.query(
                period_col,
                func.sum(TransactionFeed.amount).label("total"),
            )
            .join(from_wallet, TransactionFeed.from_wallet_id == from_wallet.c.wallet_id)
            .join(to_wallet, TransactionFeed.to_wallet_id == to_wallet.c.wallet_id)
            .filter(
                TransactionFeed.account_id == account_id,
                TransactionFeed.operation_type == "TRANSFER",
                from_wallet.c.wallet_type == "REGULAR",
                to_wallet.c.wallet_type == "CREDIT",
                BUDGET_DT >= dt_start,
                BUDGET_DT < dt_end,
            )
            .group_by(period_col)
            .all()
        )

        result: Dict[int, Decimal] = {}
        for row in rows:
            if row.period_idx >= 0:
                result[row.period_idx] = row.total or _ZERO
        return result

    # ------------------------------------------------------------------
    # Withdrawal (SAVINGS → REGULAR) section
    # ------------------------------------------------------------------

    def _build_withdrawal_section(
        self,
        account_id: int,
        periods: List[Dict],
        n: int,
        has_manual: bool = False,
        budget_variant_id: int | None = None,
        hidden_withdrawal_goal_ids: set | None = None,
    ) -> Tuple[List[Dict], Dict]:
        """Build 'Взять из отложенного' rows: SAVINGS→REGULAR transfers grouped by from_goal_id."""
        empty_totals = {
            "cells": [_zero_cell() for _ in range(n)],
            "total": {"plan": _ZERO, "plan_manual": _ZERO, "plan_planned": _ZERO, "fact": _ZERO, "deviation": _ZERO},
        }

        goals = (
            self.db.query(GoalInfo)
            .filter(
                GoalInfo.account_id == account_id,
                GoalInfo.is_archived == False,
                GoalInfo.is_system == False,
            )
            .order_by(GoalInfo.sort_order, GoalInfo.title)
            .all()
        )

        if hidden_withdrawal_goal_ids:
            goals = [g for g in goals if g.goal_id not in hidden_withdrawal_goal_ids]

        if not goals:
            return [], empty_totals

        withdrawal_fact_map = self._aggregate_withdrawal_fact_bucketed(account_id, periods)

        if has_manual:
            withdrawal_plan_map, withdrawal_note_map = self._load_goal_withdrawal_plans_ranged(
                account_id, periods, budget_variant_id,
            )
        else:
            withdrawal_plan_map, withdrawal_note_map = {}, {}

        # Подложка: в целевом месяце накопительный план сам предлагает
        # забрать накопленное. Копить — половина дела, деньги ещё надо
        # взять и потратить, и раньше это вписывалось руками.
        computed_withdrawals = self._computed_withdrawals(account_id, periods, has_manual)

        rows = []
        for goal in goals:
            cells = []
            total_plan = _ZERO
            total_plan_manual = _ZERO
            total_fact = _ZERO
            for i in range(n):
                key = (goal.goal_id, i)
                manual = withdrawal_plan_map.get(key, _ZERO)
                note = withdrawal_note_map.get(key, "")
                computed = computed_withdrawals.get(i, {}).get(goal.goal_id, _ZERO)
                # Тот же порядок, что и в «Отложить»: пустая клетка без
                # комментария — это не решение, а просто пусто.
                overridden = manual != _ZERO or bool(note)
                is_computed = not overridden and computed > _ZERO
                plan = manual if overridden else (computed if computed > _ZERO else manual)
                fact = withdrawal_fact_map.get(key, _ZERO)
                cells.append({
                    "plan": plan, "plan_manual": manual, "plan_planned": _ZERO,
                    "fact": fact, "deviation": fact - plan, "note": note,
                    "is_computed": is_computed,
                })
                total_plan += plan
                total_plan_manual += plan
                total_fact += fact
            rows.append({
                "goal_id": goal.goal_id,
                "title": goal.title,
                "cells": cells,
                "total": {
                    "plan": total_plan, "plan_manual": total_plan_manual, "plan_planned": _ZERO,
                    "fact": total_fact, "deviation": total_fact - total_plan,
                },
            })

        totals_cells = []
        t_plan = _ZERO
        t_fact = _ZERO
        for i in range(n):
            p = sum((r["cells"][i]["plan"] for r in rows), _ZERO)
            f = sum((r["cells"][i]["fact"] for r in rows), _ZERO)
            totals_cells.append({"plan": p, "plan_manual": p, "plan_planned": _ZERO, "fact": f, "deviation": f - p})
            t_plan += p
            t_fact += f

        return rows, {
            "cells": totals_cells,
            "total": {
                "plan": t_plan, "plan_manual": t_plan, "plan_planned": _ZERO,
                "fact": t_fact, "deviation": t_fact - t_plan,
            },
        }

    def _load_goal_withdrawal_plans_ranged(
        self, account_id: int, periods: List[Dict],
        budget_variant_id: int | None = None,
    ) -> Tuple[Dict[Tuple, Decimal], Dict[Tuple, str]]:
        """Load goal withdrawal plan amounts and notes, aggregated into period buckets."""
        if not periods:
            return {}, {}

        global_start = periods[0]["range_start"]
        global_end = periods[-1]["range_end"]

        q = (
            self.db.query(BudgetMonth)
            .filter(
                BudgetMonth.account_id == account_id,
                BudgetMonth.year * 100 + BudgetMonth.month >= global_start.year * 100 + global_start.month,
                BudgetMonth.year * 100 + BudgetMonth.month <= global_end.year * 100 + global_end.month,
            )
        )
        if budget_variant_id is not None:
            q = q.filter(BudgetMonth.budget_variant_id == budget_variant_id)
        budget_months = q.all()
        if not budget_months:
            return {}, {}

        bm_to_periods: Dict[int, List[int]] = {}
        for bm in budget_months:
            bm_start = date_type(bm.year, bm.month, 1)
            for p in periods:
                if p["range_start"] <= bm_start < p["range_end"]:
                    bm_to_periods.setdefault(bm.id, []).append(p["index"])
                    break

        if not bm_to_periods:
            return {}, {}

        plans = (
            self.db.query(BudgetGoalWithdrawalPlan)
            .filter(BudgetGoalWithdrawalPlan.budget_month_id.in_(list(bm_to_periods.keys())))
            .all()
        )

        result: Dict[Tuple, Decimal] = {}
        notes: Dict[Tuple, str] = {}
        for plan in plans:
            for period_idx in bm_to_periods.get(plan.budget_month_id, []):
                key = (plan.goal_id, period_idx)
                result[key] = result.get(key, _ZERO) + plan.plan_amount
                if plan.note:
                    notes[key] = plan.note
        return result, notes

    def _aggregate_withdrawal_fact_bucketed(
        self, account_id: int, periods: List[Dict],
    ) -> Dict[Tuple, Decimal]:
        """Aggregate SAVINGS→REGULAR transfers by (from_goal_id, period_idx)."""
        if not periods:
            return {}

        global_start = periods[0]["range_start"]
        global_end = periods[-1]["range_end"]
        dt_start = datetime(global_start.year, global_start.month, global_start.day)
        dt_end = datetime(global_end.year, global_end.month, global_end.day)

        whens = []
        for p in periods:
            s = p["range_start"]
            e = p["range_end"]
            cond = and_(
                BUDGET_DT >= datetime(s.year, s.month, s.day),
                BUDGET_DT < datetime(e.year, e.month, e.day),
            )
            whens.append((cond, literal(p["index"])))

        period_col = case(*whens, else_=literal(-1)).label("period_idx")

        from_wallet = self.db.query(
            WalletBalance.wallet_id, WalletBalance.wallet_type,
        ).subquery("from_w")
        to_wallet = self.db.query(
            WalletBalance.wallet_id, WalletBalance.wallet_type,
        ).subquery("to_w")

        rows = (
            self.db.query(
                TransactionFeed.from_goal_id,
                period_col,
                func.sum(TransactionFeed.amount).label("total"),
            )
            .join(from_wallet, TransactionFeed.from_wallet_id == from_wallet.c.wallet_id)
            .join(to_wallet, TransactionFeed.to_wallet_id == to_wallet.c.wallet_id)
            .filter(
                TransactionFeed.account_id == account_id,
                TransactionFeed.operation_type == "TRANSFER",
                TransactionFeed.from_goal_id.isnot(None),
                from_wallet.c.wallet_type == "SAVINGS",
                to_wallet.c.wallet_type == "REGULAR",
                BUDGET_DT >= dt_start,
                BUDGET_DT < dt_end,
            )
            .group_by(TransactionFeed.from_goal_id, period_col)
            .all()
        )

        result: Dict[Tuple, Decimal] = {}
        for row in rows:
            if row.period_idx >= 0:
                result[(row.from_goal_id, row.period_idx)] = row.total or _ZERO

        # ── Переносы цель→цель: ИСТОЧНИК +N в «Взять из отложенного» ──────────
        # (получатель учитывается в «Отложить»). Только новые переносы (id > рубежа).
        realloc_cutoff = _goal_realloc_cutoff(self.db)
        to_wallet2 = self.db.query(
            WalletBalance.wallet_id, WalletBalance.wallet_type,
        ).subquery("to_wallet_realloc_wd")
        realloc_rows = (
            self.db.query(
                TransactionFeed.from_goal_id,
                period_col,
                func.sum(TransactionFeed.amount).label("total"),
            )
            .join(from_wallet, TransactionFeed.from_wallet_id == from_wallet.c.wallet_id)
            .join(to_wallet2, TransactionFeed.to_wallet_id == to_wallet2.c.wallet_id)
            .filter(
                TransactionFeed.account_id == account_id,
                TransactionFeed.operation_type == "TRANSFER",
                TransactionFeed.from_goal_id.isnot(None),
                TransactionFeed.to_goal_id.isnot(None),
                TransactionFeed.from_goal_id != TransactionFeed.to_goal_id,
                from_wallet.c.wallet_type == "SAVINGS",
                to_wallet2.c.wallet_type == "SAVINGS",
                TransactionFeed.transaction_id > realloc_cutoff,
                BUDGET_DT >= dt_start,
                BUDGET_DT < dt_end,
            )
            .group_by(TransactionFeed.from_goal_id, period_col)
            .all()
        )
        for row in realloc_rows:
            if row.period_idx < 0:
                continue
            k_from = (row.from_goal_id, row.period_idx)
            result[k_from] = result.get(k_from, _ZERO) + (row.total or _ZERO)

        return result
