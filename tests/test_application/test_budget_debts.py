"""Долги со сроком в бюджете.

«Мне вернут 25 000 в марте» было видно только на странице долгов: в
бюджете марта этих денег не было, и месяц выглядел беднее, чем есть.
"""
from datetime import date, datetime
from decimal import Decimal

import pytest

from app.application.budget_matrix import BudgetMatrixService
from app.infrastructure.db.models import DebtModel, DebtPaymentModel

ACCOUNT = 1
_NOW = datetime(2026, 1, 1)


def _debt(db, debt_id, direction, amount, due=None, *, status="OPEN",
          counterparty="Кто-то", account_id=ACCOUNT):
    db.add(DebtModel(
        debt_id=debt_id, account_id=account_id, direction=direction,
        counterparty=counterparty, amount=Decimal(str(amount)), currency="RUB",
        opened_date=date(2026, 11, 1), due_date=due, note="",
        status=status, created_at=_NOW,
    ))
    db.flush()


def _pay(db, debt_id, amount, when, account_id=ACCOUNT):
    db.add(DebtPaymentModel(
        debt_id=debt_id, account_id=account_id, amount=Decimal(str(amount)),
        paid_date=when, note="", created_at=_NOW,
    ))
    db.flush()


def _view(db, count=4, year=2027, month=1):
    return BudgetMatrixService(db).build(
        account_id=ACCOUNT, grain="month", range_count=count,
        anchor_year=year, anchor_month=month,
    )


def _cells(section, key="plan"):
    return [c[key] for c in section["cells"]]


class TestDebtsInBudget:
    def test_plan_lands_in_the_due_month(self, db_session):
        _debt(db_session, 1, "LENT", 25000, due=date(2027, 3, 15))

        v = _view(db_session)
        assert _cells(v["debt_lent"]) == [
            Decimal("0"), Decimal("0"), Decimal("25000"), Decimal("0"),
        ]

    def test_both_directions_are_separate(self, db_session):
        _debt(db_session, 1, "LENT", 25000, due=date(2027, 1, 10))
        _debt(db_session, 2, "BORROWED", 10000, due=date(2027, 1, 20))

        v = _view(db_session, count=1)
        assert _cells(v["debt_lent"])[0] == Decimal("25000")
        assert _cells(v["debt_borrowed"])[0] == Decimal("10000")

    def test_debt_without_a_date_is_not_shown(self, db_session):
        """Ставить его некуда — и выдумывать месяц нельзя."""
        _debt(db_session, 1, "LENT", 7000, due=None)

        assert _view(db_session)["debt_lent"]["rows"] == []

    def test_payment_is_the_fact_of_its_month(self, db_session):
        _debt(db_session, 1, "LENT", 25000, due=date(2027, 3, 15))
        _pay(db_session, 1, 5000, date(2027, 1, 20))

        v = _view(db_session)
        assert _cells(v["debt_lent"], "fact") == [
            Decimal("5000"), Decimal("0"), Decimal("0"), Decimal("0"),
        ]

    def test_plan_is_the_remainder_not_the_full_amount(self, db_session):
        """Отданное уже показано фактом — складывать заново значит задвоить."""
        _debt(db_session, 1, "LENT", 25000, due=date(2027, 3, 15))
        _pay(db_session, 1, 5000, date(2027, 1, 20))

        v = _view(db_session)
        assert _cells(v["debt_lent"])[2] == Decimal("20000")

    def test_fully_paid_debt_keeps_only_its_fact(self, db_session):
        _debt(db_session, 1, "LENT", 25000, due=date(2027, 3, 15), status="CLOSED")
        _pay(db_session, 1, 25000, date(2027, 2, 5))

        v = _view(db_session)
        assert _cells(v["debt_lent"]) == [Decimal("0")] * 4
        assert _cells(v["debt_lent"], "fact")[1] == Decimal("25000")

    def test_rows_carry_the_counterparty(self, db_session):
        _debt(db_session, 1, "LENT", 25000, due=date(2027, 3, 15), counterparty="Олег")

        rows = _view(db_session)["debt_lent"]["rows"]
        assert [r["title"] for r in rows] == ["Олег"]

    def test_other_accounts_are_not_visible(self, db_session):
        _debt(db_session, 1, "LENT", 25000, due=date(2027, 3, 15), account_id=999)

        assert _view(db_session)["debt_lent"]["rows"] == []

    def test_totals_sum_the_rows(self, db_session):
        _debt(db_session, 1, "LENT", 25000, due=date(2027, 1, 10))
        _debt(db_session, 2, "LENT", 3000, due=date(2027, 1, 20))

        v = _view(db_session, count=1)
        assert _cells(v["debt_lent"])[0] == Decimal("28000")
        assert v["debt_lent"]["total"]["plan"] == Decimal("28000")

    def test_overdue_debt_stays_in_its_month(self, db_session):
        """Срок прошёл, долг открыт — сумма остаётся в своём месяце."""
        _debt(db_session, 1, "LENT", 25000, due=date(2026, 12, 10))

        v = _view(db_session, count=2, year=2026, month=12)
        assert _cells(v["debt_lent"])[0] == Decimal("25000")
