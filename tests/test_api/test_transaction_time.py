"""Время операции, введённое вручную.

Форма шлёт «2026-12-23T19:28» без пояса — это часы человека, то есть
московские. Сервер считал такое время UTC: в списке операция стояла на
3 часа позже (19:28 → 22:28), а введённая 31.12 в 23:30 уезжала в январь.
На проде так записаны 28 операций (проверено 23.12).
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.db.models import CategoryInfo, EventLog, TransactionFeed, WalletBalance
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils import clock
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


# ── Период в списке и в итогах: сутки и месяц по Москве ─────────────────────
#
# Граница «2027-01-01» без пояса для базы — полночь UTC, то есть 03:00 по
# Москве: операция в 00:30 1 января попадала в декабрь.

DEC_31_2330 = datetime(2026, 12, 31, 20, 30, tzinfo=timezone.utc)  # 23:30 31.12 по Москве
JAN_01_0030 = datetime(2026, 12, 31, 21, 30, tzinfo=timezone.utc)  # 00:30 01.01 по Москве


def _feed(db, tid, moment, amount="1", budget_month=None):
    db.add(TransactionFeed(
        transaction_id=tid, account_id=ACCT, operation_type="EXPENSE",
        amount=Decimal(amount), currency="RUB", wallet_id=1, category_id=1,
        description="", occurred_at=moment, budget_month=budget_month,
    ))
    db.flush()


def _ids(client, query: str) -> list[int]:
    r = client.get(f"/api/v2/transactions?{query}")
    assert r.status_code == 200, r.text
    return sorted(i["transaction_id"] for i in r.json()["items"])


class TestListPeriod:
    def test_day_starts_at_moscow_midnight(self, client, refs, db_session):
        _feed(db_session, 1, DEC_31_2330)
        _feed(db_session, 2, JAN_01_0030)
        assert _ids(client, "date_from=2027-01-01") == [2]
        assert _ids(client, "date_to=2027-01-01") == [1]  # конец — не включая

    def test_budget_window_is_moscow_month(self, client, refs, db_session):
        """Так матрица бюджета открывает операции месяца — должны совпасть с её цифрой."""
        _feed(db_session, 1, JAN_01_0030)
        _feed(db_session, 2, DEC_31_2330)
        _feed(db_session, 3, datetime(2026, 12, 15, 9, 0, tzinfo=timezone.utc),
              budget_month=date(2027, 1, 1))  # зачтена в январь вручную
        q = "date_from=2027-01-01&date_to=2027-02-01&budget_dates=true"
        assert _ids(client, q) == [1, 3]

    def test_bad_date_is_400(self, client, refs):
        r = client.get("/api/v2/transactions?date_from=2027-13-01")
        assert r.status_code == 400
        assert "дат" in r.json()["detail"].lower()


class TestAggregatePeriod:
    def test_month_starts_at_moscow_midnight(self, client, refs, db_session):
        _feed(db_session, 1, JAN_01_0030, amount="700")
        _feed(db_session, 2, DEC_31_2330, amount="300")
        jan_10 = datetime(2027, 1, 10, 9, 0, tzinfo=timezone.utc)
        with patch.object(clock, "now_utc", return_value=jan_10):
            r = client.post("/api/v2/transactions/aggregate",
                            json={"operation_type": "EXPENSE", "period": "month"})
        assert r.status_code == 200, r.text
        assert Decimal(r.json()["total"]) == Decimal("700")
        assert Decimal(r.json()["prev_total"]) == Decimal("300")
