"""
Правка и удаление операции возвращают деньги туда, где они были.

Через эти пути проходит каждое «Редактировать» и «Удалить» в «Деньгах»,
а тестов на них не было. Проверяем по балансам кошельков и целей: после
правки — как будто операция сразу была новой, после удаления — как будто
её не было.
"""
from decimal import Decimal

import pytest

from app.application.goals import CreateGoalUseCase
from app.application.transactions import (
    CancelTransactionUseCase, CreateTransactionUseCase, TransactionValidationError,
    UpdateTransactionUseCase,
)
from app.application.wallets import CreateWalletUseCase
from app.infrastructure.db.models import GoalWalletBalance, TransactionFeed, WalletBalance

ACCT = 1
D = Decimal


def _wallet(db, title, initial="1000", wtype="REGULAR", currency="RUB", account_id=ACCT):
    return CreateWalletUseCase(db).execute(
        account_id=account_id, title=title, currency=currency,
        wallet_type=wtype, initial_balance=initial,
    )


def _bal(db, wallet_id) -> Decimal:
    db.expire_all()
    return db.query(WalletBalance).filter(WalletBalance.wallet_id == wallet_id).one().balance


def _goal_bal(db, goal_id, wallet_id) -> Decimal:
    db.expire_all()
    row = db.query(GoalWalletBalance).filter(
        GoalWalletBalance.goal_id == goal_id, GoalWalletBalance.wallet_id == wallet_id,
    ).first()
    return row.amount if row else D("0")


def _income(db, wallet_id, amount, **kw):
    return CreateTransactionUseCase(db).execute_income(
        account_id=ACCT, wallet_id=wallet_id, amount=D(amount), currency="RUB",
        category_id=None, description="доход", **kw,
    )


def _expense(db, wallet_id, amount):
    return CreateTransactionUseCase(db).execute_expense(
        account_id=ACCT, wallet_id=wallet_id, amount=D(amount), currency="RUB",
        category_id=None, description="расход",
    )


def _transfer(db, src, dst, amount, **kw):
    return CreateTransactionUseCase(db).execute_transfer(
        account_id=ACCT, from_wallet_id=src, to_wallet_id=dst, amount=D(amount),
        currency="RUB", description="перевод", **kw,
    )


def _update(db, tx_id, **changes):
    UpdateTransactionUseCase(db).execute(transaction_id=tx_id, account_id=ACCT, **changes)


def _cancel(db, tx_id):
    CancelTransactionUseCase(db).execute(transaction_id=tx_id, account_id=ACCT)


class TestEdit:
    def test_income_amount(self, db_session):
        card = _wallet(db_session, "Карта")
        tx = _income(db_session, card, "500")
        assert _bal(db_session, card) == D("1500")

        _update(db_session, tx, amount=D("800"))

        assert _bal(db_session, card) == D("1800")

    def test_expense_moved_to_another_wallet(self, db_session):
        card, cash = _wallet(db_session, "Карта"), _wallet(db_session, "Наличные")
        tx = _expense(db_session, card, "300")

        _update(db_session, tx, wallet_id=cash)

        assert (_bal(db_session, card), _bal(db_session, cash)) == (D("1000"), D("700"))

    def test_amount_and_wallet_together(self, db_session):
        card, cash = _wallet(db_session, "Карта"), _wallet(db_session, "Наличные")
        tx = _expense(db_session, card, "300")

        _update(db_session, tx, amount=D("100"), wallet_id=cash)

        assert (_bal(db_session, card), _bal(db_session, cash)) == (D("1000"), D("900"))

    def test_transfer_amount(self, db_session):
        card, cash = _wallet(db_session, "Карта"), _wallet(db_session, "Наличные", initial="0")
        tx = _transfer(db_session, card, cash, "400")

        _update(db_session, tx, amount=D("100"))

        assert (_bal(db_session, card), _bal(db_session, cash)) == (D("900"), D("100"))

    def test_edits_in_a_row_then_cancel(self, db_session):
        """Каждая правка отменяет предыдущую, а не исходную версию."""
        card, cash = _wallet(db_session, "Карта"), _wallet(db_session, "Наличные")
        tx = _expense(db_session, card, "300")
        _update(db_session, tx, amount=D("200"))
        _update(db_session, tx, wallet_id=cash)
        _update(db_session, tx, amount=D("50"))
        assert (_bal(db_session, card), _bal(db_session, cash)) == (D("1000"), D("950"))

        _cancel(db_session, tx)

        assert (_bal(db_session, card), _bal(db_session, cash)) == (D("1000"), D("1000"))

    def test_feed_shows_new_values(self, db_session):
        card, cash = _wallet(db_session, "Карта"), _wallet(db_session, "Наличные")
        tx = _expense(db_session, card, "300")

        _update(db_session, tx, amount=D("120"), wallet_id=cash)

        db_session.expire_all()
        row = db_session.query(TransactionFeed).filter(TransactionFeed.transaction_id == tx).one()
        assert (row.amount, row.wallet_id) == (D("120"), cash)


class TestEditRejected:
    """Неверная правка отклоняется, и деньги остаются на месте."""

    def test_zero_amount(self, db_session):
        card = _wallet(db_session, "Карта")
        tx = _expense(db_session, card, "300")

        with pytest.raises(TransactionValidationError, match="больше нуля"):
            _update(db_session, tx, amount=D("0"))

        assert _bal(db_session, card) == D("700")

    def test_expense_into_savings(self, db_session):
        card = _wallet(db_session, "Карта")
        piggy = _wallet(db_session, "Копилка", wtype="SAVINGS", initial="0")
        tx = _expense(db_session, card, "300")

        with pytest.raises(TransactionValidationError, match="накопительного"):
            _update(db_session, tx, wallet_id=piggy)

        assert (_bal(db_session, card), _bal(db_session, piggy)) == (D("700"), D("0"))

    def test_wallet_in_other_currency(self, db_session):
        card = _wallet(db_session, "Карта")
        usd = _wallet(db_session, "Доллары", currency="USD")
        tx = _expense(db_session, card, "300")

        with pytest.raises(TransactionValidationError, match="Валюта"):
            _update(db_session, tx, wallet_id=usd)

        assert (_bal(db_session, card), _bal(db_session, usd)) == (D("700"), D("1000"))

    def test_someone_elses_operation(self, db_session):
        card = _wallet(db_session, "Карта")
        tx = _expense(db_session, card, "300")

        with pytest.raises(TransactionValidationError, match="не найдена"):
            UpdateTransactionUseCase(db_session).execute(transaction_id=tx, account_id=ACCT + 1, amount=D("1"))
        with pytest.raises(TransactionValidationError, match="не найдена"):
            CancelTransactionUseCase(db_session).execute(transaction_id=tx, account_id=ACCT + 1)

        assert _bal(db_session, card) == D("700")


class TestCancel:
    def test_income_and_expense(self, db_session):
        card = _wallet(db_session, "Карта")
        inc = _income(db_session, card, "500")
        exp = _expense(db_session, card, "200")
        assert _bal(db_session, card) == D("1300")

        _cancel(db_session, inc)
        assert _bal(db_session, card) == D("800")
        _cancel(db_session, exp)
        assert _bal(db_session, card) == D("1000")

    def test_transfer(self, db_session):
        card, cash = _wallet(db_session, "Карта"), _wallet(db_session, "Наличные", initial="0")
        tx = _transfer(db_session, card, cash, "400")

        _cancel(db_session, tx)

        assert (_bal(db_session, card), _bal(db_session, cash)) == (D("1000"), D("0"))

    def test_gone_from_feed(self, db_session):
        card = _wallet(db_session, "Карта")
        tx = _expense(db_session, card, "300")

        _cancel(db_session, tx)

        db_session.expire_all()
        assert db_session.query(TransactionFeed).filter(TransactionFeed.transaction_id == tx).first() is None


class TestGoals:
    """Деньги на накопительном кошельке разложены по целям — и правка, и
    удаление должны двигать сумму цели, а не только кошелька."""

    @pytest.fixture
    def piggy_goal(self, db_session):
        piggy = _wallet(db_session, "Копилка", wtype="SAVINGS", initial="0")
        goal = CreateGoalUseCase(db_session).execute(account_id=ACCT, title="Отпуск", currency="RUB")
        return piggy, goal

    def test_cancel_income_to_goal(self, db_session, piggy_goal):
        piggy, goal = piggy_goal
        tx = _income(db_session, piggy, "5000", to_goal_id=goal)
        assert _goal_bal(db_session, goal, piggy) == D("5000")

        _cancel(db_session, tx)

        assert _goal_bal(db_session, goal, piggy) == D("0")
        assert _bal(db_session, piggy) == D("0")

    def test_edit_income_to_goal_amount(self, db_session, piggy_goal):
        piggy, goal = piggy_goal
        tx = _income(db_session, piggy, "5000", to_goal_id=goal)

        _update(db_session, tx, amount=D("3000"))

        assert _goal_bal(db_session, goal, piggy) == D("3000")
        assert _bal(db_session, piggy) == D("3000")

    def test_cancel_transfer_into_goal(self, db_session, piggy_goal):
        piggy, goal = piggy_goal
        card = _wallet(db_session, "Карта")
        tx = _transfer(db_session, card, piggy, "700", to_goal_id=goal)
        assert _goal_bal(db_session, goal, piggy) == D("700")

        _cancel(db_session, tx)

        assert _goal_bal(db_session, goal, piggy) == D("0")
        assert (_bal(db_session, card), _bal(db_session, piggy)) == (D("1000"), D("0"))

    def test_edit_transfer_into_goal_amount(self, db_session, piggy_goal):
        piggy, goal = piggy_goal
        card = _wallet(db_session, "Карта")
        tx = _transfer(db_session, card, piggy, "700", to_goal_id=goal)

        _update(db_session, tx, amount=D("250"))

        assert _goal_bal(db_session, goal, piggy) == D("250")
        assert (_bal(db_session, card), _bal(db_session, piggy)) == (D("750"), D("250"))
