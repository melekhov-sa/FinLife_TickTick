"""Время операции, введённое вручную.

Форма шлёт «2026-12-23T19:28» без пояса — это часы человека, то есть
московские. Сервер считал такое время UTC: в списке операция стояла на
3 часа позже (19:28 → 22:28), а введённая 31.12 в 23:30 уезжала в январь.
На проде так записаны 28 операций (проверено 23.12).
"""
from datetime import datetime, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.db.models import CategoryInfo, EventLog, TransactionFeed, WalletBalance
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils.clock import as_utc

ACCT = 1
MSK = ZoneInfo("Europe/Moscow")
_NOW = datetime(2026, 1, 1)


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.finance.get_user_id", return_value=ACCT):
        yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def refs(db_session):
    db_session.add_all([
        WalletBalance(
            wallet_id=1, account_id=ACCT, title="Карта", currency="RUB",
            wallet_type="REGULAR", balance=1000, is_archived=False, created_at=_NOW,
        ),
        CategoryInfo(
            category_id=1, account_id=ACCT, title="Еда", category_type="EXPENSE",
            is_system=False, is_archived=False, created_at=_NOW,
        ),
    ])
    db_session.flush()


def _create(client, occurred_at: str) -> int:
    r = client.post("/api/v2/transactions", json={
        "operation_type": "EXPENSE", "amount": "1", "description": "",
        "occurred_at": occurred_at, "wallet_id": 1, "category_id": 1,
    })
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _moment(db, tid: int) -> datetime:
    return as_utc(db.get(TransactionFeed, tid).occurred_at)


def _shown_in_list(client) -> str:
    """Как список «Деньги» покажет время на телефоне в Москве."""
    iso = client.get("/api/v2/transactions").json()["items"][0]["occurred_at"]
    return as_utc(datetime.fromisoformat(iso)).astimezone(MSK).strftime("%d.%m %H:%M")


class TestManualTime:
    def test_time_without_zone_is_moscow_time(self, client, refs, db_session):
        tid = _create(client, "2026-12-23T19:28")
        assert _moment(db_session, tid) == datetime(2026, 12, 23, 16, 28, tzinfo=timezone.utc)

    def test_list_shows_the_entered_time(self, client, refs):
        _create(client, "2026-12-23T19:28")
        assert _shown_in_list(client) == "23.12 19:28"

    def test_new_year_eve_stays_in_december(self, client, refs):
        _create(client, "2026-12-31T23:30")
        assert _shown_in_list(client) == "31.12 23:30"

    def test_event_keeps_the_zone(self, client, refs, db_session):
        _create(client, "2026-12-23T19:28")
        ev = db_session.query(EventLog).filter(EventLog.event_type == "transaction_created").one()
        assert ev.payload_json["occurred_at"] == "2026-12-23T19:28:00+03:00"

    def test_time_with_zone_is_taken_as_is(self, client, refs, db_session):
        tid = _create(client, "2026-12-23T16:28:00+00:00")
        assert _moment(db_session, tid) == datetime(2026, 12, 23, 16, 28, tzinfo=timezone.utc)
