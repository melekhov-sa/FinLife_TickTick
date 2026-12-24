"""GET /api/v2/debts — страница долгов целиком, через модель ответа."""

from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.db.models import DebtPaymentModel
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils import clock

ACCT = 1
NOW = datetime(2027, 3, 10, 9, 0, tzinfo=timezone.utc)


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.debts.get_user_id", return_value=ACCT), \
            patch.object(clock, "now_utc", return_value=NOW):
        yield TestClient(app)
    app.dependency_overrides.clear()


def _debt(client, **body):
    resp = client.post("/api/v2/debts", json={"note": "", **body})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


@pytest.fixture()
def debts(client, db_session):
    lent = _debt(client, direction="LENT", counterparty="Петя", amount="10000",
                 opened_date="2027-01-15", due_date="2027-03-01")
    # Возврат заводится только операцией; здесь — сразу строкой платежа
    db_session.add(DebtPaymentModel(debt_id=lent, account_id=ACCT, amount=Decimal("2500"),
                                    paid_date=date(2027, 2, 1), note=""))
    db_session.flush()
    _debt(client, direction="BORROWED", counterparty="Банк", amount="300", currency="USD",
          opened_date="2027-02-01")
    closed = _debt(client, direction="BORROWED", counterparty="Аня", amount="500",
                   opened_date="2027-01-01")
    assert client.post(f"/api/v2/debts/{closed}/close").status_code == 200
    return lent


def test_open_debts_page(client, debts):
    resp = client.get("/api/v2/debts")
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["totals"] == {
        "RUB": {"lent": 7500.0, "borrowed": 0.0},
        "USD": {"lent": 0.0, "borrowed": 300.0},
    }
    petya = next(d for d in data["items"] if d["counterparty"] == "Петя")
    assert petya["remaining"] == 7500.0
    assert petya["overdue"] is True  # срок 1 марта, сегодня 10-е
    assert petya["opened_date"] == "2027-01-15"
    assert petya["payments"] == [{
        "payment_id": petya["payments"][0]["payment_id"], "amount": 2500.0,
        "paid_date": "2027-02-01", "note": "", "from_operation": False,
    }]
    bank = next(d for d in data["items"] if d["counterparty"] == "Банк")
    assert bank["due_date"] is None
    assert bank["overdue"] is False
    assert all(d["status"] == "OPEN" for d in data["items"])


def test_all_tab_keeps_totals_of_open_only(client, debts):
    data = client.get("/api/v2/debts?status=ALL").json()
    assert {d["counterparty"] for d in data["items"]} == {"Петя", "Банк", "Аня"}
    assert data["totals"]["RUB"]["borrowed"] == 0.0  # закрытый долг Ане не в итогах
    anya = next(d for d in data["items"] if d["counterparty"] == "Аня")
    assert anya["status"] == "CLOSED"
    assert anya["overdue"] is False
