"""Чужие ссылки в запросе: категория, статья, список, кошелёк другого человека.

Пользователей несколько (владелец и доверенные люди), id у всех из одного
ряда. Раньше сервер принимал любой id: задачу можно было положить в чужую
категорию, операцию — в чужую статью или поездку, и потом в ответах
всплывало чужое название. Теперь такой запрос — 400, и ничего не пишется.
"""
from contextlib import ExitStack
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.api.v2.deps import get_user_id
from app.infrastructure.db.models import (
    CalendarEventModel,
    CategoryInfo,
    CounterModel,
    HabitModel,
    OperationTemplateModel,
    SharedList,
    SubscriptionModel,
    TaskModel,
    TransactionFeed,
    WalletBalance,
    WorkCategory,
)
from app.infrastructure.db.session import get_db
from app.main import app

ME, OTHER = 1, 2
_CREATED = datetime(2027, 1, 1, tzinfo=timezone.utc)

# Роутеры, которые зовут get_user_id(request, db) внутри ручки.
_ROUTERS = ("events", "tasks", "habits", "finance", "planned_ops",
            "subscriptions", "goals", "budget")


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_user_id] = lambda: ME
    with ExitStack() as stack:
        for name in _ROUTERS:
            stack.enter_context(patch(f"app.api.v2.{name}.get_user_id", return_value=ME))
        yield TestClient(app)
    app.dependency_overrides.clear()


def _fin_cat(db, cat_id, account_id, title, kind="EXPENSE"):
    db.add(CategoryInfo(
        category_id=cat_id, account_id=account_id, title=title, category_type=kind,
        is_system=False, is_archived=False, created_at=_CREATED,
    ))


def _wallet(db, wallet_id, account_id, title):
    db.add(WalletBalance(
        wallet_id=wallet_id, account_id=account_id, title=title, currency="RUB",
        wallet_type="REGULAR", balance=1000, is_archived=False, created_at=_CREATED,
    ))


@pytest.fixture()
def refs(db_session):
    """Свои кошелёк и статьи у меня; категория, статья, список, кошелёк — у другого."""
    db = db_session
    _wallet(db, 9101, ME, "Моя карта")
    _wallet(db, 9102, OTHER, "Чужая карта")
    _fin_cat(db, 9201, ME, "Моя еда")
    _fin_cat(db, 9202, ME, "Моя зарплата", "INCOME")
    _fin_cat(db, 9203, OTHER, "Чужая статья")
    my_work = WorkCategory(account_id=ME, title="Моя работа", is_archived=False)
    other_work = WorkCategory(account_id=OTHER, title="Чужая категория", is_archived=False)
    other_list = SharedList(account_id=OTHER, title="Чужая поездка", list_type="trip",
                            slug="foreign-trip-test")
    db.add_all([my_work, other_work, other_list])
    db.flush()
    return {
        "my_wallet": 9101, "other_wallet": 9102,
        "my_cat": 9201, "my_income": 9202, "other_cat": 9203,
        "my_work": my_work.category_id, "other_work": other_work.category_id,
        "other_list": other_list.id,
    }


def _count(db, model):
    return db.query(model).filter(model.account_id == ME).count()


def _refused(resp, text):
    assert resp.status_code == 400, resp.text
    assert text in resp.json()["detail"]


class TestWorkCategories:
    def test_task_in_foreign_category(self, client, refs, db_session):
        _refused(client.post("/api/v2/tasks", json={"title": "x", "category_id": refs["other_work"]}),
                 "Категория не найдена")
        assert _count(db_session, TaskModel) == 0

    def test_own_category_still_works(self, client, refs, db_session):
        resp = client.post("/api/v2/tasks", json={"title": "x", "category_id": refs["my_work"]})
        assert resp.status_code == 201, resp.text

    def test_task_moved_to_foreign_category(self, client, refs, db_session):
        resp = client.post("/api/v2/tasks", json={"title": "x", "category_id": refs["my_work"]})
        task_id = resp.json()["id"]
        _refused(client.patch(f"/api/v2/tasks/{task_id}", json={"category_id": refs["other_work"]}),
                 "Категория не найдена")
        db_session.expire_all()
        assert db_session.get(TaskModel, task_id).category_id == refs["my_work"]

    def test_event_in_foreign_category(self, client, refs, db_session):
        _refused(client.post("/api/v2/events", json={
            "title": "Врач", "start_date": "2027-03-20", "category_id": refs["other_work"],
        }), "Категория не найдена")
        assert _count(db_session, CalendarEventModel) == 0

    def test_counter_on_foreign_category(self, client, refs, db_session):
        _refused(client.post("/api/v2/counters", json={
            "title": "Тренировки", "mode": "auto_event", "source_category_id": refs["other_work"],
        }), "Категория не найдена")
        assert _count(db_session, CounterModel) == 0

    def test_habit_in_foreign_category(self, client, refs, db_session):
        _refused(client.post("/api/v2/habits", json={"title": "Зарядка", "category_id": refs["other_work"]}),
                 "Категория не найдена")
        assert _count(db_session, HabitModel) == 0


class TestLists:
    def test_task_in_foreign_trip(self, client, refs, db_session):
        _refused(client.post("/api/v2/tasks", json={"title": "x", "list_id": refs["other_list"]}),
                 "Список не найден")
        assert _count(db_session, TaskModel) == 0

    def test_operation_in_foreign_trip(self, client, refs, db_session):
        _refused(client.post("/api/v2/transactions", json={
            "operation_type": "EXPENSE", "amount": "100", "wallet_id": refs["my_wallet"],
            "category_id": refs["my_cat"], "list_id": refs["other_list"],
        }), "Список не найден")
        assert _count(db_session, TransactionFeed) == 0


class TestFinCategories:
    def test_operation_with_foreign_category(self, client, refs, db_session):
        _refused(client.post("/api/v2/transactions", json={
            "operation_type": "EXPENSE", "amount": "100", "wallet_id": refs["my_wallet"],
            "category_id": refs["other_cat"],
        }), "Статья не найдена")
        assert _count(db_session, TransactionFeed) == 0

    def test_task_suggests_foreign_category(self, client, refs, db_session):
        _refused(client.post("/api/v2/tasks", json={
            "title": "Купить", "requires_expense": True,
            "suggested_expense_category_id": refs["other_cat"],
        }), "Статья не найдена")

    def test_subcategory_under_foreign_parent(self, client, refs, db_session):
        resp = client.post("/api/v2/fin-categories", json={
            "title": "Подстатья", "category_type": "EXPENSE", "parent_id": refs["other_cat"],
        })
        assert resp.status_code == 400, resp.text
        assert not db_session.query(CategoryInfo).filter(CategoryInfo.title == "Подстатья").count()

    def test_no_third_level_of_categories(self, client, refs, db_session):
        sub = client.post("/api/v2/fin-categories", json={
            "title": "Кафе", "category_type": "EXPENSE", "parent_id": refs["my_cat"],
        })
        assert sub.status_code == 201, sub.text
        _refused(client.post("/api/v2/fin-categories", json={
            "title": "Кофе", "category_type": "EXPENSE",
            "parent_id": sub.json()["category_id"],
        }), "Подстатью нельзя вложить в подстатью")

    def test_planned_op_with_foreign_category(self, client, refs, db_session):
        _refused(client.post("/api/v2/planned-ops", json={
            "kind": "EXPENSE", "title": "Аренда", "amount": "100",
            "wallet_id": refs["my_wallet"], "category_id": refs["other_cat"],
        }), "Статья не найдена")
        assert _count(db_session, OperationTemplateModel) == 0

    def test_planned_op_from_foreign_wallet(self, client, refs, db_session):
        _refused(client.post("/api/v2/planned-ops", json={
            "kind": "EXPENSE", "title": "Аренда", "amount": "100",
            "wallet_id": refs["other_wallet"], "category_id": refs["my_cat"],
        }), "Кошелёк не найден")
        assert _count(db_session, OperationTemplateModel) == 0

    def test_subscription_with_foreign_category(self, client, refs, db_session):
        _refused(client.post("/api/v2/subscriptions", json={
            "name": "Кино", "expense_category_id": refs["other_cat"],
            "income_category_id": refs["my_income"],
        }), "Статья не найдена")
        assert _count(db_session, SubscriptionModel) == 0

    def test_budget_plan_for_foreign_category(self, client, refs):
        _refused(client.post("/api/v2/budget/plan", json={
            "year": 2027, "month": 1,
            "lines": [{"category_id": refs["other_cat"], "kind": "EXPENSE", "plan_amount": "100"}],
        }), "Статья не найдена")


def test_operation_list_does_not_show_foreign_title(client, refs, db_session):
    """Старая операция со ссылкой на чужую статью не раскрывает её название."""
    db_session.add(TransactionFeed(
        transaction_id=9301, account_id=ME, operation_type="EXPENSE",
        amount=Decimal("100"), currency="RUB", wallet_id=refs["my_wallet"],
        category_id=refs["other_cat"], description="старая",
        occurred_at=datetime(2027, 1, 5, 9, 0, tzinfo=timezone.utc),
    ))
    db_session.flush()
    items = client.get("/api/v2/transactions").json()["items"]
    assert [i["category_title"] for i in items] == [None]


def test_event_without_category_takes_own(client, db_session):
    """Без категории событие кладём в свою (при нужде заводим системные), не в №1."""
    other = WorkCategory(account_id=OTHER, title="Чужая категория", is_archived=False)
    db_session.add(other)
    db_session.flush()

    resp = client.post("/api/v2/events", json={"title": "Врач", "start_date": "2027-03-20"})
    assert resp.status_code == 201, resp.text

    ev = db_session.query(CalendarEventModel).filter(CalendarEventModel.account_id == ME).one()
    owner = db_session.query(WorkCategory.account_id).filter(
        WorkCategory.category_id == ev.category_id,
    ).scalar()
    assert owner == ME
