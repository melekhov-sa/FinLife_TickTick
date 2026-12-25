"""Правка пункта обслуживания (PATCH /maintenance/{id}).

В форме правки есть поле «Последний раз выполнено», но модель правки его не
принимала — новая дата молча терялась, и срок следующего раза оставался
посчитанным от старой.
"""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.db.models import User
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils.clock import today_local

ACCT = 1


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.maintenance.get_user_id", return_value=ACCT):
        yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def user(db_session):
    # На Postgres (схема из миграций) у maintenance_items.account_id внешний
    # ключ на users.id — без пользователя вставка падает. В SQLite-схеме из
    # моделей ключа нет, поэтому там проходило и без него.
    db_session.add(User(id=ACCT, email="maintenance@test.local", created_at=datetime(2026, 1, 1, tzinfo=timezone.utc)))
    db_session.flush()


@pytest.fixture()
def item(client, user):
    r = client.post("/api/v2/maintenance", json={
        "title": "Замена фильтра", "interval_days": 90,
        "last_done_date": (today_local() - timedelta(days=10)).isoformat(),
    })
    assert r.status_code == 201, r.text
    return r.json()


def test_last_done_date_can_be_corrected(client, item):
    fixed = today_local() - timedelta(days=30)
    r = client.patch(f"/api/v2/maintenance/{item['id']}", json={
        "title": "Замена фильтра", "interval_days": 90, "last_done_date": fixed.isoformat(),
    })
    assert r.status_code == 200, r.text
    assert r.json()["last_done_date"] == fixed.isoformat()
    assert r.json()["next_due_date"] == (fixed + timedelta(days=90)).isoformat()


def test_edit_without_date_keeps_it(client, item):
    r = client.patch(f"/api/v2/maintenance/{item['id']}", json={"title": "Фильтр воды"})
    assert r.status_code == 200, r.text
    assert r.json()["last_done_date"] == item["last_done_date"]
