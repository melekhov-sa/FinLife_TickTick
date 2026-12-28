"""POST /api/v2/budget/plan-split — бюджет по половинам месяца."""

from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.application.budget import EnsureBudgetMonthUseCase, SetBudgetLineUseCase
from app.infrastructure.db.models import BudgetLine, CategoryInfo
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils import clock

ACCT = 1
OTHER = 2
NOW = datetime(2026, 12, 15, 9, 0, tzinfo=timezone.utc)
_CREATED = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.budget.get_user_id", return_value=ACCT), \
            patch.object(clock, "now_utc", return_value=NOW):
        yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def gifts(db_session):
    db = db_session
    db.add(CategoryInfo(category_id=3, account_id=ACCT, title="Подарки", category_type="EXPENSE",
                        is_archived=False, is_system=False, sort_order=0, created_at=_CREATED))
    db.add(CategoryInfo(category_id=30, account_id=OTHER, title="Чужая", category_type="EXPENSE",
                        is_archived=False, is_system=False, sort_order=0, created_at=_CREATED))
    db.flush()
    month_id = EnsureBudgetMonthUseCase(db).execute(ACCT, 2026, 12)
    SetBudgetLineUseCase(db).execute(ACCT, month_id, 3, "EXPENSE", "20000")


def _split(client, part1, category_id=3, kind="EXPENSE"):
    return client.post("/api/v2/budget/plan-split", json={
        "year": 2026, "month": 12, "category_id": category_id, "kind": kind,
        "plan_part1": part1,
    })


def _cell(client):
    resp = client.get("/api/v2/budget/matrix?grain=month&range_count=1&year=2026&month=12")
    assert resp.status_code == 200, resp.text
    row = next(r for r in resp.json()["expense_rows"] if r["category_id"] == 3)
    return row["cells"][0]


def test_split_shows_in_matrix(client, gifts):
    resp = _split(client, 5000)
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"ok": True}
    cell = _cell(client)
    assert cell["plan"] == 20000.0
    assert cell["plan_part1"] == 5000.0


def test_null_clears_split(client, gifts):
    _split(client, 5000)
    assert _split(client, None).status_code == 200
    assert _cell(client)["plan_part1"] is None


def test_kopecks_are_kept(client, gifts):
    _split(client, 1234.5)
    assert _cell(client)["plan_part1"] == 1234.5


def test_negative_is_400_with_reason(client, gifts):
    resp = _split(client, -1)
    assert resp.status_code == 400
    assert "меньше нуля" in resp.json()["detail"]


def test_foreign_category_is_400_and_untouched(client, gifts, db_session):
    resp = _split(client, 100, category_id=30)
    assert resp.status_code == 400
    assert db_session.query(BudgetLine).filter(BudgetLine.category_id == 30).count() == 0


def test_bad_kind_is_rejected(client, gifts):
    assert _split(client, 100, kind="TRANSFER").status_code == 422


def test_plan_part1_is_required(client, gifts):
    resp = client.post("/api/v2/budget/plan-split", json={
        "year": 2026, "month": 12, "category_id": 3, "kind": "EXPENSE",
    })
    assert resp.status_code == 422


# ── Часть месяца по умолчанию у статьи ─────────────────────────────────────

@pytest.fixture()
def fin_client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.budget.get_user_id", return_value=ACCT), \
            patch("app.api.v2.finance.get_user_id", return_value=ACCT), \
            patch.object(clock, "now_utc", return_value=NOW):
        yield TestClient(app)
    app.dependency_overrides.clear()


def _set_default(client, value, category_id=3):
    return client.patch(f"/api/v2/fin-categories/{category_id}", json={"half_default": value})


def test_default_set_shows_in_list_and_matrix(fin_client, gifts):
    resp = _set_default(fin_client, "EQUAL")
    assert resp.status_code == 200, resp.text
    cats = fin_client.get("/api/v2/fin-categories").json()
    assert next(c for c in cats if c["category_id"] == 3)["half_default"] == "EQUAL"
    cell = _cell(fin_client)
    assert cell["plan_part1"] == 10000.0
    assert cell["plan_part1_auto"] is True


def test_default_null_clears(fin_client, gifts):
    _set_default(fin_client, "FIRST")
    assert _set_default(fin_client, None).status_code == 200
    cell = _cell(fin_client)
    assert cell["plan_part1"] is None
    assert cell["plan_part1_auto"] is False


def test_default_untouched_by_other_fields(fin_client, gifts):
    _set_default(fin_client, "SECOND")
    assert fin_client.patch("/api/v2/fin-categories/3", json={"color": "#112233"}).status_code == 200
    assert _cell(fin_client)["plan_part1"] == 0.0


def test_default_bad_value_is_422(fin_client, gifts):
    assert _set_default(fin_client, "THIRD").status_code == 422


def test_default_foreign_category_is_404(fin_client, gifts):
    assert _set_default(fin_client, "FIRST", category_id=30).status_code == 404
