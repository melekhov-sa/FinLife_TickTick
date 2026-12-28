"""
Budget domain entity (Event Sourcing)

Generates event payloads for budget plan management.
Fact is computed from TransactionFeed — no domain events needed for fact.
"""
from typing import Dict, Any
from app.utils.clock import now_utc


class Budget:

    @staticmethod
    def create_month(
        account_id: int,
        budget_month_id: int,
        year: int,
        month: int,
        budget_variant_id: int | None = None,
    ) -> Dict[str, Any]:
        """
        Create budget_month_created event payload.
        """
        return {
            "budget_month_id": budget_month_id,
            "account_id": account_id,
            "year": year,
            "month": month,
            "budget_variant_id": budget_variant_id,
            "created_at": now_utc().isoformat(),
        }

    @staticmethod
    def set_plan(
        budget_month_id: int,
        line_id: int,
        category_id: int,
        kind: str,
        plan_amount: str,
        note: str | None = None,
    ) -> Dict[str, Any]:
        """
        Create budget_line_set event payload.

        Uses upsert semantics — setting the same category+kind again updates the amount.
        """
        return {
            "budget_month_id": budget_month_id,
            "line_id": line_id,
            "category_id": category_id,
            "kind": kind,
            "plan_amount": plan_amount,
            "note": note,
            "updated_at": now_utc().isoformat(),
        }

    @staticmethod
    def set_split(
        budget_month_id: int,
        line_id: int,
        category_id: int,
        kind: str,
        plan_part1: str | None,
    ) -> Dict[str, Any]:
        """
        Create budget_line_split_set event payload.

        Бюджет по половинам: plan_part1 — сумма 1-й части месяца, None —
        статья не разбита. line_id нужен, если строки плана ещё нет (план
        клетки целиком из плановых операций) — тогда она заводится с нулём.
        """
        return {
            "budget_month_id": budget_month_id,
            "line_id": line_id,
            "category_id": category_id,
            "kind": kind,
            "plan_part1": plan_part1,
            "updated_at": now_utc().isoformat(),
        }
