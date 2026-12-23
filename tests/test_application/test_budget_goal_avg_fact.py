"""Средний месячный взнос по цели за последние закрытые месяцы.

У статей такое среднее было давно, у накоплений — нет, хотя вопрос тот
же: сколько в среднем откладываю, и насколько план от этого отличается.

Факт по цели — перевод с обычного кошелька на накопительный, тот же
источник, что и в основной таблице. Возврат из накоплений среднее не
уменьшает: это отдельное событие, у него свой раздел.
"""
from datetime import datetime
from decimal import Decimal

from app.application.budget_matrix import BudgetMatrixService
from app.infrastructure.db.models import GoalInfo, TransactionFeed, WalletBalance
from app.utils.clock import today_local

ACCOUNT = 1
_NOW = datetime(2026, 1, 1)
_ZERO = Decimal("0")

_TX = {"n": 9000}

REGULAR_WALLET = 1
SAVINGS_WALLET = 2


def _wallets(db):
    db.add(WalletBalance(
        wallet_id=REGULAR_WALLET, account_id=ACCOUNT, title="Карта",
        currency="RUB", wallet_type="REGULAR", balance=_ZERO, created_at=_NOW,
    ))
    db.add(WalletBalance(
        wallet_id=SAVINGS_WALLET, account_id=ACCOUNT, title="Копилка",
        currency="RUB", wallet_type="SAVINGS", balance=_ZERO, created_at=_NOW,
    ))
    db.flush()


def _goal(db, gid, title):
    db.add(GoalInfo(
        goal_id=gid, account_id=ACCOUNT, title=title, currency="RUB",
        target_amount=Decimal("100000"), sort_order=gid,
        is_system=False, is_archived=False, created_at=_NOW,
    ))
    db.flush()


def _transfer(db, goal_id, amount, when, from_wallet=REGULAR_WALLET):
    _TX["n"] += 1
    db.add(TransactionFeed(
        transaction_id=_TX["n"], account_id=ACCOUNT, operation_type="TRANSFER",
        amount=Decimal(str(amount)), currency="RUB", wallet_id=from_wallet,
        from_wallet_id=from_wallet, to_wallet_id=SAVINGS_WALLET,
        to_goal_id=goal_id, description="взнос", occurred_at=when,
    ))
    db.flush()


def _months_back(n: int) -> datetime:
    """Середина месяца, который был n месяцев назад (n=1 — прошлый)."""
    today = today_local()
    total = today.year * 12 + (today.month - 1) - n
    return datetime(total // 12, total % 12 + 1, 15, 12, 0)


def _view(db, avg_months=3, year=None, month=None):
    today = today_local()
    return BudgetMatrixService(db).build(
        account_id=ACCOUNT, grain="month", range_count=1,
        anchor_year=year or today.year, anchor_month=month or today.month,
        avg_months=avg_months,
    )


def _rows(db, **kw):
    return {r["title"]: r for r in _view(db, **kw)["goal_rows"]}


class TestGoalAvgFact:
    def test_average_over_three_closed_months(self, db_session):
        _wallets(db_session)
        _goal(db_session, 1, "Отпуск")
        for n, amount in ((1, 12000), (2, 9000), (3, 15000)):
            _transfer(db_session, 1, amount, _months_back(n))

        row = _rows(db_session)["Отпуск"]
        assert row["avg_fact"] == Decimal("12000")   # (12+9+15)/3
        assert row["avg_months_used"] == 3

    def test_the_current_month_is_not_counted(self, db_session):
        _wallets(db_session)
        _goal(db_session, 1, "Отпуск")
        _transfer(db_session, 1, 90000, datetime.now().replace(day=1, hour=12))

        row = _rows(db_session)["Отпуск"]
        assert row["avg_fact"] == _ZERO
        assert row["avg_months_used"] == 0

    def test_months_without_contributions_still_count_as_months(self, db_session):
        """Вопрос «сколько откладываю в месяц», а пустой месяц — тоже месяц."""
        _wallets(db_session)
        _goal(db_session, 1, "Ремонт")
        _transfer(db_session, 1, 9000, _months_back(2))

        row = _rows(db_session)["Ремонт"]
        assert row["avg_fact"] == Decimal("3000")    # 9000 / 3, не 9000
        assert row["avg_months_used"] == 1           # но подпись это скажет

    def test_withdrawal_does_not_reduce_the_average(self, db_session):
        """Перевод из копилки обратно — это трата отложенного, не «меньше отложил»."""
        _wallets(db_session)
        _goal(db_session, 1, "Отпуск")
        _transfer(db_session, 1, 30000, _months_back(1))
        _TX["n"] += 1
        db_session.add(TransactionFeed(
            transaction_id=_TX["n"], account_id=ACCOUNT, operation_type="TRANSFER",
            amount=Decimal("30000"), currency="RUB", wallet_id=SAVINGS_WALLET,
            from_wallet_id=SAVINGS_WALLET, to_wallet_id=REGULAR_WALLET,
            description="снял", occurred_at=_months_back(1),
        ))
        db_session.flush()

        assert _rows(db_session)["Отпуск"]["avg_fact"] == Decimal("10000")

    def test_goals_do_not_mix(self, db_session):
        _wallets(db_session)
        _goal(db_session, 1, "Отпуск")
        _goal(db_session, 2, "Ремонт")
        _transfer(db_session, 1, 3000, _months_back(1))
        _transfer(db_session, 2, 30000, _months_back(1))

        rows = _rows(db_session)
        assert rows["Отпуск"]["avg_fact"] == Decimal("1000")
        assert rows["Ремонт"]["avg_fact"] == Decimal("10000")

    def test_looking_at_a_future_month_keeps_the_same_average(self, db_session):
        _wallets(db_session)
        _goal(db_session, 1, "Отпуск")
        _transfer(db_session, 1, 12000, _months_back(1))

        today = today_local()
        row = _rows(db_session, year=today.year + 1, month=today.month)["Отпуск"]
        assert row["avg_fact"] == Decimal("4000")    # 12000 / 3

    def test_zero_without_the_flag(self, db_session):
        _wallets(db_session)
        _goal(db_session, 1, "Отпуск")
        _transfer(db_session, 1, 12000, _months_back(1))

        assert _rows(db_session, avg_months=0)["Отпуск"]["avg_fact"] == _ZERO

    def test_section_total_sums_the_goals(self, db_session):
        """Строка «Итого отложить» показывает своё среднее, а не пустоту."""
        _wallets(db_session)
        _goal(db_session, 1, "Отпуск")
        _goal(db_session, 2, "Ремонт")
        _transfer(db_session, 1, 9000, _months_back(1))
        _transfer(db_session, 2, 9000, _months_back(2))

        view = _view(db_session)
        assert view["goal_totals"]["avg_total"] == Decimal("6000")   # 3000 + 3000

    def test_debts_have_no_average(self, db_session):
        """У долгов его нет намеренно: «в среднем в месяц» там ничего не значит."""
        _wallets(db_session)
        _goal(db_session, 1, "Отпуск")
        _transfer(db_session, 1, 9000, _months_back(1))

        view = _view(db_session)
        assert "avg_total" not in view["debt_lent"]
        assert "avg_total" not in view["debt_borrowed"]
