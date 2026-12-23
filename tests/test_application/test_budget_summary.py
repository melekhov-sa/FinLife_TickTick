"""
Бюджет месяца одной сводкой: страница «Бюджет», виджеты и Telegram-бот.

Раньше бот считал бюджет своим кодом (BudgetViewService), а приложение —
матрицей, и цифры расходились: например, бот добавлял в план операции
архивных шаблонов. Теперь сводка одна — build_month_summary поверх матрицы.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest

from app.application.budget import EnsureBudgetMonthUseCase, SetBudgetLineUseCase
from app.application.budget_summary import build_month_summary
from app.infrastructure.db.models import (
    CategoryInfo, OperationOccurrence, OperationTemplateModel, RecurrenceRuleModel,
    TransactionFeed,
)
from app.utils import clock

_NOW = datetime(2026, 2, 14, 12, 0, 0)


@pytest.fixture
def cats(db_session, sample_account_id):
    rows = [
        (1, "Зарплата", "INCOME", False),
        (2, "Фриланс", "INCOME", False),
        (3, "Еда", "EXPENSE", False),
        (4, "Транспорт", "EXPENSE", False),
        (90, "Прочие доходы", "INCOME", True),
        (91, "Прочие расходы", "EXPENSE", True),
    ]
    db_session.add_all([
        CategoryInfo(
            category_id=cid, account_id=sample_account_id, title=title,
            category_type=kind, is_archived=False, is_system=system,
            sort_order=i, created_at=_NOW,
        )
        for i, (cid, title, kind, system) in enumerate(rows)
    ])
    db_session.flush()


def _plan(db, acct, year, month, lines):
    mid = EnsureBudgetMonthUseCase(db).execute(acct, year, month)
    uc = SetBudgetLineUseCase(db)
    for cat_id, kind, amount in lines:
        uc.execute(acct, mid, category_id=cat_id, kind=kind, plan_amount=amount)


def _tx(db, acct, tx_id, kind, amount, category_id, when):
    db.add(TransactionFeed(
        transaction_id=tx_id, account_id=acct, operation_type=kind,
        amount=Decimal(amount), currency="RUB", wallet_id=1,
        category_id=category_id, description="тест", occurred_at=when,
    ))
    db.flush()


def _planned(db, acct, category_id, amount, on, archived=False):
    rule = RecurrenceRuleModel(account_id=acct, freq="MONTHLY", interval=1, start_date=on)
    db.add(rule)
    db.flush()
    t = OperationTemplateModel(
        account_id=acct, title="Плановая", kind="EXPENSE", amount=Decimal(amount),
        wallet_id=1, category_id=category_id, rule_id=rule.rule_id,
        active_from=on, is_archived=archived,
    )
    db.add(t)
    db.flush()
    db.add(OperationOccurrence(
        account_id=acct, template_id=t.template_id, scheduled_date=on, status="ACTIVE",
    ))
    db.flush()


def _row(rows, category_id):
    return next(r for r in rows if r["category_id"] == category_id)


class TestMonthSummary:
    def test_empty_month(self, db_session, sample_account_id, cats):
        s = build_month_summary(db_session, sample_account_id, 2026, 2)

        assert s["period_label"] == "Февраль 2026"
        assert {r["category_id"] for r in s["income_rows"]} == {1, 2}
        assert all(r["plan"] == 0 and r["fact"] == 0 for r in s["income_rows"] + s["expense_rows"])
        assert s["income_total"] == {"plan": 0.0, "fact": 0.0}

    def test_plan_and_fact(self, db_session, sample_account_id, cats):
        _plan(db_session, sample_account_id, 2026, 2, [(1, "INCOME", "50000"), (3, "EXPENSE", "20000")])
        _tx(db_session, sample_account_id, 10, "INCOME", "55000", 1, datetime(2026, 2, 10))
        _tx(db_session, sample_account_id, 11, "EXPENSE", "18000", 3, datetime(2026, 2, 15))

        s = build_month_summary(db_session, sample_account_id, 2026, 2)

        salary = _row(s["income_rows"], 1)
        assert (salary["plan"], salary["fact"]) == (50000.0, 55000.0)
        food = _row(s["expense_rows"], 3)
        assert (food["plan"], food["fact"]) == (20000.0, 18000.0)

    def test_totals(self, db_session, sample_account_id, cats):
        _plan(db_session, sample_account_id, 2026, 2, [
            (1, "INCOME", "50000"), (2, "INCOME", "10000"),
            (3, "EXPENSE", "20000"), (4, "EXPENSE", "5000"),
        ])
        _tx(db_session, sample_account_id, 60, "INCOME", "48000", 1, datetime(2026, 2, 10))
        _tx(db_session, sample_account_id, 61, "INCOME", "12000", 2, datetime(2026, 2, 12))
        _tx(db_session, sample_account_id, 62, "EXPENSE", "22000", 3, datetime(2026, 2, 14))
        _tx(db_session, sample_account_id, 63, "EXPENSE", "4500", 4, datetime(2026, 2, 15))

        s = build_month_summary(db_session, sample_account_id, 2026, 2)

        assert s["income_total"] == {"plan": 60000.0, "fact": 60000.0}
        assert s["expense_total"] == {"plan": 25000.0, "fact": 26500.0}

    def test_archived_category_goes_to_other(self, db_session, sample_account_id, cats):
        db_session.add(CategoryInfo(
            category_id=50, account_id=sample_account_id, title="Старая категория",
            category_type="EXPENSE", is_archived=True, is_system=False,
            sort_order=0, created_at=_NOW,
        ))
        _tx(db_session, sample_account_id, 40, "EXPENSE", "3000", 50, datetime(2026, 2, 5))

        s = build_month_summary(db_session, sample_account_id, 2026, 2)

        other = _row(s["expense_rows"], None)
        assert (other["title"], other["fact"]) == ("Прочие расходы", 3000.0)

    def test_no_category_goes_to_other(self, db_session, sample_account_id, cats):
        _tx(db_session, sample_account_id, 41, "INCOME", "500", None, datetime(2026, 2, 8))

        s = build_month_summary(db_session, sample_account_id, 2026, 2)

        assert _row(s["income_rows"], None)["fact"] == 500.0

    def test_other_months_excluded(self, db_session, sample_account_id, cats):
        _tx(db_session, sample_account_id, 70, "INCOME", "99999", 1, datetime(2026, 1, 15))
        _tx(db_session, sample_account_id, 71, "INCOME", "88888", 1, datetime(2026, 3, 15))

        s = build_month_summary(db_session, sample_account_id, 2026, 2)

        assert _row(s["income_rows"], 1)["fact"] == 0.0

    def test_plan_sums_manual_and_planned(self, db_session, sample_account_id, cats):
        _plan(db_session, sample_account_id, 2026, 2, [(3, "EXPENSE", "20000")])
        _planned(db_session, sample_account_id, 3, "3000", date(2026, 2, 10))

        s = build_month_summary(db_session, sample_account_id, 2026, 2)

        assert _row(s["expense_rows"], 3)["plan"] == 23000.0

    def test_archived_template_not_in_plan(self, db_session, sample_account_id, cats):
        _planned(db_session, sample_account_id, 3, "7000", date(2026, 2, 20))
        _planned(db_session, sample_account_id, 3, "5000", date(2026, 2, 21), archived=True)

        s = build_month_summary(db_session, sample_account_id, 2026, 2)

        assert _row(s["expense_rows"], 3)["plan"] == 7000.0


class TestTelegramBudget:
    """Команда /budget показывает ровно то же, что страница «Бюджет»."""

    def test_bot_totals_match_the_app(self, db_session, sample_account_id, cats):
        from app.application.telegram_commands import _cmd_budget, _fmt_money

        _plan(db_session, sample_account_id, 2026, 2, [(1, "INCOME", "50000"), (3, "EXPENSE", "20000")])
        _planned(db_session, sample_account_id, 3, "5000", date(2026, 2, 21), archived=True)
        _tx(db_session, sample_account_id, 80, "INCOME", "48000", 1, datetime(2026, 2, 10))
        _tx(db_session, sample_account_id, 81, "EXPENSE", "18000", 3, datetime(2026, 2, 11))

        with patch.object(clock, "now_utc", return_value=datetime(2026, 2, 14, 9, 0, tzinfo=timezone.utc)):
            text = _cmd_budget(db_session, sample_account_id)
        s = build_month_summary(db_session, sample_account_id, 2026, 2)

        inc, exp = s["income_total"], s["expense_total"]
        assert "Бюджет: Февраль 2026" in text
        assert f"Доходы: {_fmt_money(inc['fact'])} / план {_fmt_money(inc['plan'])}" in text
        assert f"Расходы: {_fmt_money(exp['fact'])} / план {_fmt_money(exp['plan'])}" in text
        assert f"Итог: {_fmt_money(inc['fact'] - exp['fact'])} (план {_fmt_money(inc['plan'] - exp['plan'])})" in text
        assert exp["plan"] == 20000.0
        assert "• Еда: 18 000 / 20 000" in text

    def test_overspend_marked(self, db_session, sample_account_id, cats):
        from app.application.telegram_commands import _cmd_budget

        _plan(db_session, sample_account_id, 2026, 2, [(4, "EXPENSE", "1000")])
        _tx(db_session, sample_account_id, 90, "EXPENSE", "1500", 4, datetime(2026, 2, 11))

        with patch.object(clock, "now_utc", return_value=datetime(2026, 2, 14, 9, 0, tzinfo=timezone.utc)):
            text = _cmd_budget(db_session, sample_account_id)

        assert "• Транспорт: 1 500 / 1 000 🔴" in text
