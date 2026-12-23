"""Аналитика денег на экране «Аналитика»: месяц и день недели — по Москве.

date_trunc / extract по моменту операции брали месяц и день недели по UTC:
трата в 00:30 понедельника по Москве (21:30 воскресенья UTC) считалась
воскресной, а в 00:30 1 января — декабрьской.
"""
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.db.models import TransactionFeed, WalletBalance
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils import clock

ACCT = 1
JAN_10 = datetime(2027, 1, 10, 9, 0, tzinfo=timezone.utc)
DEC_31_2330 = datetime(2026, 12, 31, 20, 30, tzinfo=timezone.utc)  # 23:30 чт 31.12 по Москве
JAN_01_0030 = datetime(2026, 12, 31, 21, 30, tzinfo=timezone.utc)  # 00:30 пт 01.01 по Москве


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.analytics.get_user_id", return_value=ACCT), \
         patch.object(clock, "now_utc", return_value=JAN_10):
        yield TestClient(app)
    app.dependency_overrides.clear()


def _tx(db, tid, moment, amount, kind="EXPENSE"):
    db.add(TransactionFeed(
        transaction_id=tid, account_id=ACCT, operation_type=kind,
        amount=Decimal(amount), currency="RUB", wallet_id=1, category_id=1,
        description="", occurred_at=moment,
    ))
    db.flush()


def test_spending_by_weekday_uses_moscow_day(client, db_session):
    _tx(db_session, 1, DEC_31_2330, "300")  # четверг
    _tx(db_session, 2, JAN_01_0030, "700")  # пятница

    r = client.get("/api/v2/analytics/spending-by-weekday")

    assert r.status_code == 200, r.text
    totals = {d["day"]: d["total"] for d in r.json()["weekdays"]}
    assert totals["Чт"] == 300
    assert totals["Пт"] == 700


def test_balance_trend_months_are_moscow_months(client, db_session):
    db_session.add(WalletBalance(
        wallet_id=1, account_id=ACCT, title="Карта", currency="RUB",
        wallet_type="REGULAR", balance=Decimal("10000"), is_archived=False,
        created_at=datetime(2026, 1, 1),
    ))
    _tx(db_session, 1, DEC_31_2330, "300")
    _tx(db_session, 2, JAN_01_0030, "700")

    r = client.get("/api/v2/analytics/wallet-balances")

    assert r.status_code == 200, r.text
    # Баланс на конец месяца: январь — нынешние 10 000, декабрь — до январских 700
    assert r.json()["balance_trend"] == [
        {"month": "2026-12", "balance": 10700.0},
        {"month": "2027-01", "balance": 10000.0},
    ]


def test_net_worth_month_points_are_moscow_months(client, db_session):
    """Капитал на конец месяца: граница — полночь по Москве, не по UTC.

    Заодно: время из базы сравнивалось с границей без as_utc — на SQLite
    (время без пояса) ручка падала с TypeError.
    """
    db_session.add(WalletBalance(
        wallet_id=1, account_id=ACCT, title="Карта", currency="RUB",
        wallet_type="REGULAR", balance=Decimal("10000"), is_archived=False,
        created_at=datetime(2026, 1, 1),
    ))
    _tx(db_session, 1, DEC_31_2330, "300")
    _tx(db_session, 2, JAN_01_0030, "700")

    r = client.get("/api/v2/analytics/net-worth?months=12")

    assert r.status_code == 200, r.text
    money = {p["month"]: p["money"] for p in r.json()["months"]}
    # Январь — нынешние 10 000; декабрь — до январских (по Москве) 700
    assert money["2027-01"] == 10000.0
    assert money["2026-12"] == 10700.0
