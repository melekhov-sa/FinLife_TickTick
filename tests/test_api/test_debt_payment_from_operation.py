"""Погашение долга прямо из операции.

Раньше платёж по долгу заводился только на странице долгов, и факт в
бюджете приходилось проставлять вручную второй раз. Теперь расход может
сразу гасить «я должен», а доход — «мне должны».
"""
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import JSON, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.db.models import (
    CategoryInfo, DebtModel, DebtPaymentModel, WalletBalance,
)
from app.infrastructure.db.session import Base, get_db
from app.main import app

ACCT = 1
_NOW = datetime(2026, 1, 1)


@pytest.fixture()
def engine():
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine):
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()


@pytest.fixture()
def client(db):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.finance.get_user_id", return_value=ACCT):
        with patch("app.api.v2.debts.get_user_id", return_value=ACCT):
            yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def refs(db):
    db.add_all([
        WalletBalance(
            wallet_id=1, account_id=ACCT, title="Сбер", currency="RUB",
            wallet_type="REGULAR", balance=100000, is_archived=False, created_at=_NOW,
        ),
        CategoryInfo(
            category_id=1, account_id=ACCT, title="Долги", category_type="EXPENSE",
            is_system=False, is_archived=False, created_at=_NOW,
        ),
        CategoryInfo(
            category_id=2, account_id=ACCT, title="Возвраты", category_type="INCOME",
            is_system=False, is_archived=False, created_at=_NOW,
        ),
    ])
    db.flush()


def _seed_category_events(db, *ids: int) -> None:
    """Статьи заводятся событиями, и номер новой берётся из журнала.

    В фикстуре строки вставлены напрямую, журнал пуст — без этого
    генератор выдал бы занятый id.
    """
    from app.infrastructure.db.models import EventLog

    for cid in ids:
        db.add(EventLog(
            account_id=ACCT, event_type="category_created",
            payload_json={"category_id": cid, "account_id": ACCT},
            occurred_at=_NOW, created_at=_NOW,
        ))
    db.flush()


def _debt(db, debt_id, direction, amount, counterparty="Вася", status="OPEN"):
    db.add(DebtModel(
        debt_id=debt_id, account_id=ACCT, direction=direction,
        counterparty=counterparty, amount=Decimal(str(amount)), currency="RUB",
        opened_date=date(2026, 11, 1), due_date=None, note="",
        status=status, created_at=_NOW,
    ))
    db.flush()


def _expense(client, amount="1000", debt_id=None, cat=1):
    body = {
        "operation_type": "EXPENSE", "amount": amount, "description": "",
        "occurred_at": "2026-12-05T12:00:00", "wallet_id": 1, "category_id": cat,
    }
    if debt_id is not None:
        body["debt_id"] = debt_id
    return client.post("/api/v2/transactions", json=body)


def _income(client, amount="1000", debt_id=None, cat=None):
    body = {
        "operation_type": "INCOME", "amount": amount, "description": "",
        "occurred_at": "2026-12-05T12:00:00", "wallet_id": 1, "category_id": cat,
    }
    if debt_id is not None:
        body["debt_id"] = debt_id
    return client.post("/api/v2/transactions", json=body)


def _title_of(db, tx_id: int) -> str | None:
    from app.infrastructure.db.models import TransactionFeed

    tx = db.query(TransactionFeed).filter(TransactionFeed.transaction_id == tx_id).one()
    if tx.category_id is None:
        return None
    return db.query(CategoryInfo).filter(
        CategoryInfo.category_id == tx.category_id
    ).one().title


class TestDebtPaymentFromOperation:
    def test_expense_repays_a_borrowed_debt(self, client, db, refs):
        _debt(db, 1, "BORROWED", 5000)

        r = _expense(client, "1000", debt_id=1)
        assert r.status_code == 201, r.text

        payments = db.query(DebtPaymentModel).all()
        assert [(p.debt_id, p.amount) for p in payments] == [(1, Decimal("1000.00"))]

    def test_remaining_shrinks_with_each_operation(self, client, db, refs):
        """Ровно сценарий: 5 000 → после расхода 1 000 осталось 4 000."""
        _debt(db, 1, "BORROWED", 5000)

        _expense(client, "1000", debt_id=1)
        rows = client.get("/api/v2/debts?status=OPEN").json()["items"]
        assert [(x["counterparty"], x["remaining"]) for x in rows] == [("Вася", 4000.0)]

        _expense(client, "1000", debt_id=1)
        rows = client.get("/api/v2/debts?status=OPEN").json()["items"]
        assert rows[0]["remaining"] == 3000.0

    def test_payment_links_to_its_operation(self, client, db, refs):
        _debt(db, 1, "BORROWED", 5000)

        tx_id = _expense(client, "1000", debt_id=1).json()["id"]
        p = db.query(DebtPaymentModel).one()
        assert p.transaction_id == tx_id

    def test_full_payment_closes_the_debt(self, client, db, refs):
        _debt(db, 1, "BORROWED", 5000)

        _expense(client, "5000", debt_id=1)
        db.expire_all()
        assert db.query(DebtModel).one().status == "CLOSED"

    def test_cancelling_the_operation_undoes_the_payment(self, client, db, refs):
        """Иначе долг остался бы погашенным, хотя деньги вернулись."""
        _debt(db, 1, "BORROWED", 5000)
        tx_id = _expense(client, "5000", debt_id=1).json()["id"]

        assert client.delete(f"/api/v2/transactions/{tx_id}").status_code == 204

        db.expire_all()
        assert db.query(DebtPaymentModel).count() == 0
        assert db.query(DebtModel).one().status == "OPEN"

    def test_expense_cannot_repay_a_debt_owed_to_me(self, client, db, refs):
        """Расходом гасят «я должен», не наоборот."""
        _debt(db, 1, "LENT", 5000)

        r = _expense(client, "1000", debt_id=1)
        assert r.status_code == 400
        assert "доходом" in r.json()["detail"]

    def test_closed_debt_is_refused(self, client, db, refs):
        _debt(db, 1, "BORROWED", 5000, status="CLOSED")

        r = _expense(client, "1000", debt_id=1)
        assert r.status_code == 400
        assert "закрыт" in r.json()["detail"]

    def test_foreign_debt_is_refused(self, client, db, refs):
        r = _expense(client, "1000", debt_id=777)
        assert r.status_code == 404

    def test_refusal_does_not_leave_an_orphan_operation(self, client, db, refs):
        """Долг проверяется до создания операции."""
        from app.infrastructure.db.models import TransactionFeed

        _debt(db, 1, "LENT", 5000)
        _expense(client, "1000", debt_id=1)

        assert db.query(TransactionFeed).count() == 0

    def test_operation_without_a_debt_is_untouched(self, client, db, refs):
        _debt(db, 1, "BORROWED", 5000)

        assert _expense(client, "1000").status_code == 201
        assert db.query(DebtPaymentModel).count() == 0


class TestPredefinedDebtCategories:
    """Статья под операцию по долгу — своя, а не «Прочие».

    Без неё возврат долга в бюджете сливался бы с неразобранным.
    """

    def test_expense_gets_the_repayment_category(self, client, db, refs):
        _seed_category_events(db, 1, 2)
        _debt(db, 1, "BORROWED", 5000)

        tx_id = _expense(client, "1000", debt_id=1, cat=None).json()["id"]
        assert _title_of(db, tx_id) == "Возврат долга"

    def test_income_gets_the_receipt_category(self, client, db, refs):
        _seed_category_events(db, 1, 2)
        _debt(db, 1, "LENT", 5000)

        tx_id = _income(client, "1000", debt_id=1).json()["id"]
        assert _title_of(db, tx_id) == "Получение долга"

    def test_the_category_is_not_a_system_one(self, client, db, refs):
        """Системные статьи бюджет сворачивает в «Прочие» — нам нужна строка."""
        _seed_category_events(db, 1, 2)
        _debt(db, 1, "BORROWED", 5000)

        _expense(client, "1000", debt_id=1, cat=None)
        cat = db.query(CategoryInfo).filter(
            CategoryInfo.title == "Возврат долга"
        ).one()
        assert cat.is_system is False
        assert cat.category_type == "EXPENSE"

    def test_second_operation_reuses_the_same_category(self, client, db, refs):
        _seed_category_events(db, 1, 2)
        _debt(db, 1, "BORROWED", 5000)

        _expense(client, "1000", debt_id=1, cat=None)
        _expense(client, "1000", debt_id=1, cat=None)

        assert db.query(CategoryInfo).filter(
            CategoryInfo.title == "Возврат долга"
        ).count() == 1

    def test_own_category_wins(self, client, db, refs):
        """Выбрал статью сам — подставлять свою поверх нельзя."""
        _seed_category_events(db, 1, 2)
        _debt(db, 1, "BORROWED", 5000)

        tx_id = _expense(client, "1000", debt_id=1, cat=1).json()["id"]
        assert _title_of(db, tx_id) == "Долги"
        assert db.query(CategoryInfo).filter(
            CategoryInfo.title == "Возврат долга"
        ).count() == 0

    def test_operation_without_a_debt_keeps_no_category(self, client, db, refs):
        """Статья по долгу появляется только у операции с долгом."""
        _seed_category_events(db, 1, 2)

        tx_id = _expense(client, "1000", cat=None).json()["id"]
        assert _title_of(db, tx_id) is None
        assert db.query(CategoryInfo).filter(
            CategoryInfo.title == "Возврат долга"
        ).count() == 0


def _legacy_payment(db, debt_id: int, amount, when=date(2026, 1, 10)) -> int:
    """Платёж, заведённый руками до того, как ручку убрали."""
    p = DebtPaymentModel(
        debt_id=debt_id, account_id=ACCT, amount=Decimal(str(amount)),
        paid_date=when, note="", transaction_id=None,
    )
    db.add(p)
    db.flush()
    return p.payment_id


class TestPaymentOwnership:
    """Платёж из операции руками не снимают.

    Иначе долг переоткрылся бы, а расход остался на месте: деньги ушли,
    а долг снова висит.
    """

    def test_payment_from_an_operation_is_not_deletable_by_hand(self, client, db, refs):
        _debt(db, 1, "BORROWED", 5000)
        _expense(client, "1000", debt_id=1)
        pid = db.query(DebtPaymentModel).one().payment_id

        r = client.delete(f"/api/v2/debts/1/payments/{pid}")
        assert r.status_code == 400
        assert "операцию" in r.json()["detail"]
        assert db.query(DebtPaymentModel).count() == 1

    def test_an_old_hand_made_payment_is_still_deletable(self, client, db, refs):
        """Заводить их больше нельзя, а убрать старые — должно быть чем."""
        _debt(db, 1, "BORROWED", 5000)
        pid = _legacy_payment(db, 1, 1000)

        assert client.delete(f"/api/v2/debts/1/payments/{pid}").status_code == 204
        assert db.query(DebtPaymentModel).count() == 0

    def test_the_card_marks_which_payments_came_from_operations(self, client, db, refs):
        """Кнопки удаления у такого платежа нет — карточке нужен признак."""
        _debt(db, 1, "BORROWED", 5000)
        _expense(client, "1000", debt_id=1)
        _legacy_payment(db, 1, 500)

        payments = client.get("/api/v2/debts?status=OPEN").json()["items"][0]["payments"]
        assert sorted((p["amount"], p["from_operation"]) for p in payments) == [
            (500.0, False), (1000.0, True),
        ]


class TestNoHandMadePayments:
    """Возврат заводят операцией, и только ею.

    Пока ручка существовала, один и тот же возврат можно было отметить
    дважды — здесь и операцией, — и долг гасился за половину денег.
    Теперь путь один, а ручное закрытие долга значит «остаток прощён».
    """

    def test_the_endpoint_is_gone(self, client, db, refs):
        _debt(db, 1, "BORROWED", 5000)

        r = client.post("/api/v2/debts/1/payments", json={"amount": "1000"})
        assert r.status_code in (404, 405), r.status_code
        assert db.query(DebtPaymentModel).count() == 0

    def test_closing_by_hand_leaves_the_rest_unpaid(self, client, db, refs):
        """Прощёный долг: закрыт, но деньги по нему так и не прошли."""
        _debt(db, 1, "BORROWED", 5000)
        _expense(client, "1000", debt_id=1)

        assert client.post("/api/v2/debts/1/close").status_code == 200

        item = client.get("/api/v2/debts?status=CLOSED").json()["items"][0]
        assert item["status"] == "CLOSED"
        assert item["paid"] == 1000.0
        assert item["remaining"] == 4000.0   # вот это и есть прощённый остаток
