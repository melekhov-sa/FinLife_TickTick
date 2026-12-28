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


class TestPlannedTransferGoalsReachTheDashboard:
    """Чекбокс плановой операции на главной открывает окно «Выполнить» —
    перевод в цель должен приехать с целью из шаблона, а не «Без цели»."""

    def test_goal_is_in_upcoming_payments(self, client, db_session):
        from datetime import date

        from app.infrastructure.db.models import (
            OperationOccurrence, OperationTemplateModel, RecurrenceRuleModel,
        )

        day = date(2027, 1, 20)
        db_session.add(RecurrenceRuleModel(
            rule_id=1, account_id=ACCT, freq="MONTHLY", interval=1, start_date=day,
        ))
        db_session.add(OperationTemplateModel(
            template_id=10, account_id=ACCT, title="В подушку", rule_id=1,
            active_from=day, is_archived=False, kind="TRANSFER", amount=Decimal("5000"),
            wallet_id=5, destination_wallet_id=6, from_goal_id=None, to_goal_id=71,
        ))
        db_session.add(OperationOccurrence(
            id=100, account_id=ACCT, template_id=10, scheduled_date=day, status="ACTIVE",
        ))
        db_session.flush()

        payments = _dashboard_on(client, datetime(2027, 1, 20, 9, 0, tzinfo=timezone.utc))["upcoming_payments"]
        assert len(payments) == 1
        assert payments[0]["to_goal_id"] == 71
        assert payments[0]["from_goal_id"] is None
