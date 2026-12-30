"""Отметка «регулярный платёж» у статьи расходов (Статистика → «Регулярные платежи»)."""
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.api.v2.deps import get_user_id
from app.infrastructure.db.models import CategoryInfo, RegularCategory
from app.infrastructure.db.session import get_db
from app.main import app

ME, OTHER = 7101, 7102
_CREATED = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_user_id] = lambda: ME
    with patch("app.api.v2.finance.get_user_id", return_value=ME):
        yield TestClient(app)
    app.dependency_overrides.clear()


def _cat(db, cat_id, account_id, kind="EXPENSE"):
    db.add(CategoryInfo(
        category_id=cat_id, account_id=account_id, title=f"C{cat_id}", category_type=kind,
        is_system=False, is_archived=False, created_at=_CREATED,
    ))
    db.flush()


def _flag(client, cat_id):
    cats = {c["category_id"]: c for c in client.get("/api/v2/fin-categories").json()}
    return cats[cat_id]["is_regular"]


def test_mark_and_unmark(client, db_session):
    _cat(db_session, 501, ME)
    assert _flag(client, 501) is False

    resp = client.post("/api/v2/fin-categories/501/regular", json={"value": True})
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"ok": True, "is_regular": True}
    assert _flag(client, 501) is True
    # Повторная отметка не плодит строк.
    client.post("/api/v2/fin-categories/501/regular", json={"value": True})
    assert db_session.query(RegularCategory).filter(RegularCategory.account_id == ME).count() == 1

    client.post("/api/v2/fin-categories/501/regular", json={"value": False})
    assert _flag(client, 501) is False


def test_income_category_cannot_be_regular(client, db_session):
    _cat(db_session, 502, ME, kind="INCOME")
    resp = client.post("/api/v2/fin-categories/502/regular", json={"value": True})
    assert resp.status_code == 400
    assert "расходов" in resp.json()["detail"]


def test_foreign_category_is_not_found(client, db_session):
    _cat(db_session, 503, OTHER)
    resp = client.post("/api/v2/fin-categories/503/regular", json={"value": True})
    assert resp.status_code == 404
    assert db_session.query(RegularCategory).count() == 0
