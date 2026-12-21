"""График капитала: коллекция учитывается один раз.

У коллекции два ценника — сколько вложено и сколько стоит сейчас, — и
кошелёк «Коллекция», баланс которого равен сумме оценок. Пока в капитал
складывали и кошелёк, и себестоимость, коллекция входила в него дважды.
"""
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import JSON, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.db.models import (
    CollectionCategory, CollectionItem, WalletBalance,
)
from app.infrastructure.db.session import Base, get_db
from app.main import app

ACCT = 1
_NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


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
    # В этой ручке get_user_id вызывается внутри функции, а не через
    # Depends, поэтому dependency_overrides её не перехватывает.
    with patch("app.api.v2.analytics.get_user_id", return_value=ACCT):
        yield TestClient(app)
    app.dependency_overrides.clear()


def _wallet(db, wid, balance, wtype="REGULAR"):
    db.add(WalletBalance(
        wallet_id=wid, account_id=ACCT, title=f"W{wid}", currency="RUB",
        wallet_type=wtype, balance=Decimal(str(balance)), is_archived=False,
        created_at=_NOW, updated_at=_NOW,
    ))
    db.flush()


def _item(db, acq, cur):
    if not db.query(CollectionCategory).first():
        db.add(CollectionCategory(id=1, account_id=ACCT, name="Монеты"))
        db.flush()
    db.add(CollectionItem(
        account_id=ACCT, category_id=1,
        acquisition_price=Decimal(str(acq)), current_value=Decimal(str(cur)),
    ))
    db.flush()


class TestCollectionInCapital:
    def test_collection_wallet_does_not_double_the_capital(self, client, db):
        _wallet(db, 1, 100_000)
        _wallet(db, 2, 30_000, wtype="COLLECTION")
        _item(db, acq=25_000, cur=30_000)

        current = client.get("/api/v2/analytics/net-worth?months=12").json()["current"]
        assert current["capital"] == 130_000
        # Кошелёк коллекции не считается «деньгами»: он неликвидный.
        assert current["money"] == 100_000

    def test_capital_uses_the_current_price(self, client, db):
        _wallet(db, 1, 0)
        _item(db, acq=1_000, cur=4_000)

        current = client.get("/api/v2/analytics/net-worth?months=12").json()["current"]
        assert current["capital"] == 4_000

    def test_an_unpriced_item_falls_back_to_what_was_paid(self, client, db):
        _wallet(db, 1, 0)
        _item(db, acq=30_281, cur=0)

        current = client.get("/api/v2/analytics/net-worth?months=12").json()["current"]
        assert current["capital"] == 30_281

    def test_credit_debt_is_subtracted(self, client, db):
        _wallet(db, 1, 100_000)
        _wallet(db, 2, -40_000, wtype="CREDIT")

        current = client.get("/api/v2/analytics/net-worth?months=12").json()["current"]
        assert current["capital"] == 60_000
        assert current["debt"] == 40_000

    def test_history_carries_the_same_collection_value(self, client, db):
        _wallet(db, 1, 100_000)
        _wallet(db, 2, 30_000, wtype="COLLECTION")
        _item(db, acq=25_000, cur=30_000)

        months = client.get("/api/v2/analytics/net-worth?months=12").json()["months"]
        # Снимков коллекции по месяцам нет — она константа во всех точках,
        # но именно одна, а не удвоенная.
        assert all(m["capital"] == 130_000 for m in months)
