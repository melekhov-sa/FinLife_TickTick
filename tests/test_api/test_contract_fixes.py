"""Расхождения сайт ↔ сервер, найденные сверкой типов с openapi.json.

Модель ответа FastAPI молча выбрасывает поля, которых в ней нет: праздник на
главной так и не доезжал до сайта. Эти тесты держат исправленные места.
"""

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.api.v2.dashboard import ShoppingItem
from app.api.v2.deps import get_user_id
from app.infrastructure.db.models import DigestModel, User
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils import clock

ACCT = 1


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_user_id] = lambda: ACCT
    with patch("app.api.v2.dashboard.get_user_id", return_value=ACCT):
        yield TestClient(app)
    app.dependency_overrides.clear()


def _dashboard_on(client, moment: datetime) -> dict:
    with patch.object(clock, "now_utc", return_value=moment):
        resp = client.get("/api/v2/dashboard")
    assert resp.status_code == 200, resp.text
    return resp.json()


class TestHolidayReachesTheDashboard:
    def test_holiday_is_in_the_response(self, client):
        # 1 января, 12:00 по Москве — федеральный праздник.
        today = _dashboard_on(client, datetime(2027, 1, 1, 9, 0, tzinfo=timezone.utc))["today"]
        assert today["holiday"] is not None
        assert set(today["holiday"]) == {"name", "icon", "theme"}
        assert today["holiday"]["name"]

    def test_ordinary_day_has_no_holiday(self, client):
        today = _dashboard_on(client, datetime(2027, 1, 20, 9, 0, tzinfo=timezone.utc))["today"]
        assert today["holiday"] is None


def test_shopping_price_is_a_number():
    item = ShoppingItem(id=1, title="Хлеб", status="ACTIVE", sort_order=0, price=Decimal("1500.00"))
    assert item.model_dump(mode="json")["price"] == 1500


class TestDigestListItem:
    @pytest.fixture()
    def digest(self, db_session):
        # digests.account_id ссылается на users.id: на Postgres ключ проверяется.
        if db_session.get(User, ACCT) is None:
            db_session.add(User(id=ACCT, email="digest-contract@test.local"))
            db_session.flush()
        d = DigestModel(
            account_id=ACCT, period_type="week", period_key="2026-W51",
            payload={"tasks": {"completed": 7}, "habits": {"completion_rate": 0.75}, "xp": {"gained": 40}},
            ai_comment="Хорошая неделя",
        )
        db_session.add(d)
        db_session.flush()
        return d

    def test_list_has_habit_rate_and_comment(self, client, digest):
        items = client.get("/api/v2/digests?period_type=week&limit=5").json()
        assert items[0]["habit_completion_rate"] == 0.75
        assert items[0]["ai_comment"] == "Хорошая неделя"

    def test_dashboard_card_gets_the_comment_too(self, client, digest):
        latest = client.get("/api/v2/digests/unviewed-latest").json()
        assert latest["ai_comment"] == "Хорошая неделя"
