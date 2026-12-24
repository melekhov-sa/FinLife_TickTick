"""GET /api/v2/budget/matrix — ответ ручки целиком, через её модель ответа.

Сервис матрицы проверяют полторы сотни тестов (и каждый их результат
прогоняется через модель — tests/test_application/conftest.py), но ни в одном
нет статьи с подстатьями. А сайт держится за флаги группы: по is_group он не
даёт править план заголовка и считает остаток группы из остатков детей.
Модель без этих полей молча вырезала бы их — поэтому здесь группа есть.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.application.budget import EnsureBudgetMonthUseCase, SetBudgetLineUseCase
from app.infrastructure.db.models import (
    CategoryInfo,
    OperationOccurrence,
    OperationTemplateModel,
    RecurrenceRuleModel,
    TransactionFeed,
)
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils import clock

ACCT = 1
NOW = datetime(2026, 1, 15, 9, 0, tzinfo=timezone.utc)
_CREATED = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.budget.get_user_id", return_value=ACCT), \
            patch.object(clock, "now_utc", return_value=NOW):
        yield TestClient(app)
    app.dependency_overrides.clear()


def _cat(db, cat_id, title, kind, *, parent_id=None, is_system=False, sort_order=0):
    db.add(CategoryInfo(
        category_id=cat_id, account_id=ACCT, title=title, category_type=kind,
        parent_id=parent_id, is_archived=False, is_system=is_system,
        sort_order=sort_order, created_at=_CREATED,
    ))


def _tx(db, tx_id, kind, amount, cat_id, day):
    db.add(TransactionFeed(
        transaction_id=tx_id, account_id=ACCT, operation_type=kind,
        amount=Decimal(amount), currency="RUB", wallet_id=1, category_id=cat_id,
        description="test", occurred_at=datetime(2026, 1, day, 9, 0, tzinfo=timezone.utc),
    ))


@pytest.fixture()
def home_group(db_session):
    """«Дом» с подстатьями «Коммуналка» и «Ремонт» + обычная «Еда»."""
    db = db_session
    _cat(db, 1, "Зарплата", "INCOME")
    _cat(db, 5, "Дом", "EXPENSE", sort_order=0)
    _cat(db, 6, "Коммуналка", "EXPENSE", parent_id=5, sort_order=0)
    _cat(db, 7, "Ремонт", "EXPENSE", parent_id=5, sort_order=1)
    _cat(db, 3, "Еда", "EXPENSE", sort_order=1)
    _cat(db, 90, "Прочие доходы", "INCOME", is_system=True, sort_order=99)
    _cat(db, 91, "Прочие расходы", "EXPENSE", is_system=True, sort_order=99)
    db.flush()

    _tx(db, 1, "INCOME", "50000", 1, 5)
    _tx(db, 2, "EXPENSE", "3000", 6, 10)   # подстатья
    _tx(db, 3, "EXPENSE", "1000", 5, 12)   # сама группа

    month_id = EnsureBudgetMonthUseCase(db).execute(ACCT, 2026, 1)
    SetBudgetLineUseCase(db).execute(ACCT, month_id, 6, "EXPENSE", "4000")

    # Плановая операция без суммы в «Ремонте»: в план 0, но точка вместо «—»
    db.add(RecurrenceRuleModel(
        rule_id=100, account_id=ACCT, freq="MONTHLY", interval=1,
        start_date=date(2026, 1, 20),
    ))
    db.add(OperationTemplateModel(
        template_id=200, account_id=ACCT, title="Мастер", rule_id=100,
        active_from=date(2026, 1, 1), kind="EXPENSE", amount=None,
        category_id=7, is_archived=False,
    ))
    db.flush()
    db.add(OperationOccurrence(
        id=300, account_id=ACCT, template_id=200,
        scheduled_date=date(2026, 1, 20), status="ACTIVE",
    ))
    db.flush()


def _get(client, query="grain=month&range_count=2&year=2026&month=1"):
    resp = client.get(f"/api/v2/budget/matrix?{query}")
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_group_flags_reach_the_site(client, home_group):
    data = _get(client)
    rows = {r["title"]: r for r in data["expense_rows"]}

    assert [r["title"] for r in data["expense_rows"]] == ["Дом", "Коммуналка", "Ремонт", "Еда"]
    assert rows["Дом"]["is_group"] is True
    assert rows["Дом"]["is_child"] is False
    assert rows["Коммуналка"]["is_child"] is True
    assert rows["Коммуналка"]["parent_id"] == 5
    assert rows["Коммуналка"]["depth"] == 1
    assert rows["Еда"]["is_group"] is False
    assert rows["Еда"]["is_child"] is False


def test_group_sums_children_and_raises_unknown_plan(client, home_group):
    data = _get(client)
    rows = {r["title"]: r for r in data["expense_rows"]}
    jan_group = rows["Дом"]["cells"][0]

    assert jan_group["fact"] == 4000.0      # своя 1000 + подстатья 3000
    assert jan_group["plan"] == 4000.0      # план подстатьи
    assert jan_group["plan_unknown"] is True  # поднято с «Ремонта»
    assert rows["Ремонт"]["cells"][0]["plan_unknown"] is True
    assert rows["Ремонт"]["cells"][0]["plan"] == 0.0
    assert rows["Коммуналка"]["cells"][0]["note"] == ""


def test_every_section_keeps_its_shape(client, home_group):
    data = _get(client)

    period = data["periods"][0]
    assert period["range_start"] == "2026-01-01"
    assert period["label"] == "Январь 2026"
    assert period["has_manual_plan"] is True
    assert period["has_fact"] is True

    assert "plan_rest" in data["other_expense"]["cells"][0]
    assert set(data["result"]["cells"][0]) == {"plan", "fact"}
    assert data["income_totals"]["cells"][0]["fact"] == 50000.0
    assert data["debt_lent"] == {"rows": [], "cells": data["debt_lent"]["cells"],
                                 "total": data["debt_lent"]["total"]}
    assert data["credit_row"] is None
    assert data["hidden_category_ids"] == []
    assert data["hidden_goal_ids"] == []
    assert data["hidden_withdrawal_goal_ids"] == []


def test_year_grain_passes_the_model_too(client, home_group):
    data = _get(client, "grain=year&range_count=2&year=2026&month=1")
    assert data["grain"] == "year"
    assert [p["year"] for p in data["periods"]] == [2026, 2027]
    assert all(p["has_manual_plan"] is False for p in data["periods"])
    rows = {r["title"]: r for r in data["expense_rows"]}
    assert rows["Дом"]["cells"][0]["fact"] == 4000.0


def test_finer_grain_than_the_base_falls_back_to_month(client, home_group):
    """Основа бюджета — месяц: неделю ручка сворачивает в месяц, не падает."""
    assert _get(client, "grain=week&range_count=2&year=2026&month=1")["grain"] == "month"


# ── Бюджет месяца и соседние ручки страницы ─────────────────────────────────

def test_month_budget(client, home_group):
    resp = client.get("/api/v2/budget?year=2026&month=1")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["period_label"] == "Январь 2026"
    assert data["income_total"] == {"plan": 0.0, "fact": 50000.0}
    rows = {r["title"]: r for r in data["expense_rows"]}
    assert rows["Дом"]["fact"] == 4000.0
    assert rows["Коммуналка"]["depth"] == 1
    assert rows["Коммуналка"]["parent_id"] == 5
    assert data["saving_rows"] == [] and data["withdrawal_rows"] == []
    assert data["saving_total"] == {"plan": 0.0, "fact": 0.0}


def test_closures_roundtrip(client, home_group):
    assert client.get("/api/v2/budget/closures").json() == []
    body = {"entity_type": "category", "entity_id": 6, "year": 2026, "month": 1, "closed": True}
    assert client.post("/api/v2/budget/closures/toggle", json=body).status_code == 200
    assert client.get("/api/v2/budget/closures").json() == [
        {"entity_type": "category", "entity_id": 6, "year": 2026, "month": 1},
    ]


def test_other_breakdown_names_uncategorized(client, home_group, db_session):
    _tx(db_session, 50, "EXPENSE", "700", None, 20)
    db_session.flush()
    resp = client.get("/api/v2/budget/other-breakdown?kind=EXPENSE&year=2026&month=1")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["kind"] == "EXPENSE"
    loose = next(r for r in data["rows"] if r["category_id"] is None)
    assert loose["title"] == "Без статьи"
    assert loose["fact"] == 700.0
    assert loose["is_system"] is False


def test_plan_suggestion_prefers_the_repeating_sum(client, home_group, db_session):
    for tx_id, amount, month in ((61, "10000", 10), (62, "10500", 11), (63, "30000", 12)):
        db_session.add(TransactionFeed(
            transaction_id=tx_id, account_id=ACCT, operation_type="EXPENSE",
            amount=Decimal(amount), currency="RUB", wallet_id=1, category_id=3,
            description="еда", occurred_at=datetime(2025, month, 10, 9, 0, tzinfo=timezone.utc),
        ))
    db_session.flush()
    resp = client.get("/api/v2/budget/plan-suggestion?category_id=3&kind=EXPENSE")
    assert resp.status_code == 200, resp.text
    # 10000 и 10500 похожи (±15%) и весят по 2, разовый скачок 30000 — 1
    assert resp.json() == {"suggestion": 14200, "months": 3}
    assert client.get("/api/v2/budget/plan-suggestion?category_id=3&kind=X").status_code == 422
