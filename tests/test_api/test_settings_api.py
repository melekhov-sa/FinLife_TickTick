"""Профиль, настройки уведомлений, пуш и поиск — через модели ответа.

У этих ручек раньше не было ни моделей, ни API-тестов: ответ собирался
словарём, и сайт описывал его вручную.
"""

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.db.models import (
    NotificationRule, TaskModel, TransactionFeed, User, XpEvent,
)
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
    with patch("app.api.v2.profile.get_user_id", return_value=ACCT), \
            patch("app.api.v2.push.get_user_id", return_value=ACCT), \
            patch("app.api.v2.search.get_user_id", return_value=ACCT), \
            patch("app.api.v2.notification_settings.get_user_id", return_value=ACCT), \
            patch.object(clock, "now_utc", return_value=NOW):
        yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def user(db_session):
    # 1 января 22:00 UTC — это уже 2 января по Москве
    u = User(id=ACCT, email="settings@test.local", theme="emerald",
             created_at=datetime(2027, 1, 1, 22, 0, tzinfo=timezone.utc))
    db_session.add(u)
    db_session.add(XpEvent(user_id=ACCT, source_event_id=555, xp_amount=15,
                           reason="transaction_created",
                           created_at=datetime(2027, 3, 9, 15, 0, tzinfo=timezone.utc)))
    db_session.flush()
    return u


def test_profile(client, user):
    resp = client.get("/api/v2/profile")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["email"] == "settings@test.local"
    assert data["registration_date"] == "02-01-2027"  # день по Москве, не по UTC
    assert data["theme"] == "emerald"
    assert data["xp"]["level"] == 1  # уровень — из проекции UserXpState, её тут нет
    assert data["daily_xp_total"] == 15
    assert len(data["daily_xp"]) == 31
    assert data["monthly_xp"][-1] == {"year": 2027, "month": 3, "month_name": "Март", "xp": 15}
    event = data["recent_xp_events"][0]
    assert event["xp_amount"] == 15
    assert event["created_at"] == "09-03-2027 18:00"
    assert set(data["activity"]) >= {"activity_index", "points_7d", "best_day_date_30d"}


def test_ui_prefs_roundtrip(client, user):
    assert client.get("/api/v2/profile/ui-prefs").json() == {"ui_prefs": {}}
    client.put("/api/v2/profile/ui-prefs", json={"key": "quick_expense", "value": {"wallet_id": 3}})
    assert client.get("/api/v2/profile/ui-prefs").json() == {
        "ui_prefs": {"quick_expense": {"wallet_id": 3}},
    }


def test_notification_settings_defaults(client, db_session):
    # На Postgres миграции уже засевают правила — своё добавляем рядом,
    # без фиксированного id, и ищем его в списке.
    rule = NotificationRule(code="test_contract_rule", title="Проверка",
                            description=None, enabled=True, params_json={})
    db_session.add(rule)
    db_session.flush()
    resp = client.get("/api/v2/notification-settings")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["enabled"] is True
    assert data["telegram_connected"] is False
    assert {"id": rule.id, "code": "test_contract_rule", "title": "Проверка",
            "description": None, "enabled": True} in data["rules"]
    assert data["kinds"] and set(data["kinds"][0]) == {"code", "title", "enabled", "silent"}


def test_push_status_and_key(client):
    assert client.get("/api/v2/push/status").json() == {"subscribed": False, "count": 0}
    key = client.get("/api/v2/push/vapid-key")
    assert key.status_code == 200
    assert isinstance(key.json()["key"], str)


def test_search_finds_task_and_transaction(client, db_session):
    db_session.add(TaskModel(task_id=1, account_id=ACCT, title="Купить молоко",
                             status="ACTIVE", board_status="backlog", created_at=NOW))
    db_session.add(TransactionFeed(
        transaction_id=1, account_id=ACCT, operation_type="EXPENSE",
        amount=Decimal("90"), currency="RUB", description="молоко и хлеб",
        occurred_at=datetime(2027, 3, 9, 15, 30, tzinfo=timezone.utc), created_at=NOW,
    ))
    db_session.flush()

    resp = client.get("/api/v2/search?q=молоко")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["total"] == 2
    assert data["tasks"][0]["title"] == "Купить молоко"
    assert data["tasks"][0]["is_archived"] is False
    assert data["transactions"][0]["date"].startswith("2027-03-09T")  # момент, а не день

    empty = client.get("/api/v2/search?q=я").json()  # короче двух букв — пусто
    assert empty["total"] == 0 and empty["tasks"] == []
