"""Время «как в Postgres»: обработчики, смешивавшие naive и aware.

Postgres отдаёт timestamptz с поясом (aware), SQLite в тестах — без пояса.
Код вида `datetime.utcnow() - occurred_at` или `completed_at or
datetime.min` на SQLite проходит, а на проде падает с TypeError → 500.
Здесь SQLite отдаёт время с поясом (фикстура pg_like_datetimes).
"""
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import JSON, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.db.models import TaskModel, TransactionFeed
from app.infrastructure.db.session import Base, get_db
from app.main import app
from app.utils.clock import now_utc

ACCT = 1


@pytest.fixture()
def db(pg_like_datetimes):
    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False},
                        poolclass=StaticPool)
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()
    Base.metadata.create_all(eng)
    session = sessionmaker(bind=eng)()
    yield session
    session.close()
    eng.dispose()


@pytest.fixture()
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with patch("app.api.v2.finance.get_user_id", return_value=ACCT), \
         patch("app.api.v2.tasks.get_user_id", return_value=ACCT):
        yield TestClient(app)
    app.dependency_overrides.clear()


def test_similar_amounts_suggestion_with_aware_timestamps(client, db):
    # Похожие суммы, ни одна не повторяется точно → уровень 3 (k-NN),
    # где считается давность операции.
    for i, (amount, category) in enumerate([(500, 1), (530, 1), (470, 1), (2000, 2)], start=1):
        db.add(TransactionFeed(
            transaction_id=i, account_id=ACCT, operation_type="EXPENSE",
            amount=Decimal(amount), currency="RUB", wallet_id=1, category_id=category,
            description="", occurred_at=now_utc() - timedelta(days=i),
        ))
    db.commit()
    assert db.query(TransactionFeed).first().occurred_at.tzinfo is not None

    r = client.post("/api/v2/transactions/suggest-category",
                    json={"amount": "510", "operation_type": "EXPENSE", "wallet_id": 1})

    assert r.status_code == 200, r.text
    assert r.json() and r.json()[0]["category_id"] == 1


def test_done_tasks_without_completed_at_sort(client, db):
    # Старая выполненная задача без даты выполнения рядом с обычной:
    # сортировка не должна сравнивать datetime.min (naive) с aware.
    db.add_all([
        TaskModel(task_id=1, account_id=ACCT, title="старая", status="DONE", completed_at=None),
        TaskModel(task_id=2, account_id=ACCT, title="вчера", status="DONE",
                  completed_at=now_utc() - timedelta(days=1)),
        TaskModel(task_id=3, account_id=ACCT, title="сегодня", status="DONE", completed_at=now_utc()),
    ])
    db.commit()

    r = client.get("/api/v2/tasks?status=DONE")

    assert r.status_code == 200, r.text
    assert [t["title"] for t in r.json()] == ["сегодня", "вчера", "старая"]
