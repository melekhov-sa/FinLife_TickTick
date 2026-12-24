"""Ручки списков целиком, через их модели ответа.

Главное — публичная ссылка /share/{slug}: её видит любой, у кого есть адрес.
Раньше ответ собирался из полного описания списка, из которого вручную
вырезали account_id; id задач и плановых операций владельца, даты и бюджет
поездки уходили гостю. Теперь у публичной ссылки свой явный список полей.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.application.shared_lists import SharedListService
from app.infrastructure.db.models import SharedListItem, TransactionFeed
from app.infrastructure.db.session import get_db
from app.main import app

ACCT = 1


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.shared_lists.get_user_id", return_value=ACCT):
        yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def wishlist(db_session):
    svc = SharedListService(db_session)
    lst = svc.create_list(ACCT, "День рождения", "wishlist", "Что подарить")
    grp = svc.create_group(ACCT, lst["id"], "Книги", color="amber")
    svc.create_item(ACCT, lst["id"], "Книга", group_id=grp["id"], price="1500",
                    note="в твёрдой обложке", want_by="2027-03-01")
    svc.create_item(ACCT, lst["id"], "Наушники")
    # Позиция, привязанная к задаче владельца: id задачи гостю не нужен
    item = db_session.query(SharedListItem).filter_by(title="Наушники").one()
    item.task_id = 777
    item.planned_op_template_id = 888
    svc.update_list(ACCT, lst["id"], is_public=True,
                    custom_statuses=[{"key": "open", "label": "Хочу", "color": "slate"}])
    db_session.commit()
    return svc.get_list(ACCT, lst["id"])


@pytest.fixture()
def trip(db_session):
    svc = SharedListService(db_session)
    lst = svc.create_list(ACCT, "Казань", "trip", budget_amount=Decimal("50000"),
                          period_from=date(2027, 7, 1), period_to=date(2027, 7, 5))
    svc.create_plan_item(ACCT, lst["id"], "Отель", Decimal("20000"))
    db_session.add(TransactionFeed(
        transaction_id=9001, account_id=ACCT, operation_type="EXPENSE",
        amount=Decimal("3500"), currency="RUB", wallet_id=1, category_id=None,
        description="Музей", list_id=lst["id"],
        occurred_at=datetime(2027, 7, 5, 17, 0, tzinfo=timezone.utc),  # 5.07 20:00 МСК
    ))
    db_session.commit()
    return lst


def test_lists_page(client, wishlist, trip):
    resp = client.get("/api/v2/lists")
    assert resp.status_code == 200, resp.text
    cards = {c["title"]: c for c in resp.json()}
    assert cards["День рождения"]["item_count"] == 2
    assert cards["Казань"]["item_count"] == 0
    assert cards["День рождения"]["is_public"] is True


def test_list_detail(client, wishlist):
    resp = client.get(f"/api/v2/lists/{wishlist['id']}")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["custom_statuses"] == [{"key": "open", "label": "Хочу", "color": "slate"}]
    assert [g["title"] for g in data["groups"]] == ["Книги"]
    book = next(i for i in data["items"] if i["title"] == "Книга")
    assert book["price"] == "1500.00"
    assert book["want_by"] == "2027-03-01"
    assert book["group_id"] == data["groups"][0]["id"]


def test_public_link_shows_only_what_a_guest_needs(client, wishlist):
    resp = client.get(f"/api/v2/share/{wishlist['slug']}")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert set(data) == {"id", "title", "description", "list_type", "slug",
                         "is_public", "groups", "items"}
    headphones = next(i for i in data["items"] if i["title"] == "Наушники")
    for private in ("task_id", "planned_op_template_id", "want_by",
                    "completed_at", "created_at"):
        assert private not in headphones
    book = next(i for i in data["items"] if i["title"] == "Книга")
    assert book["note"] == "в твёрдой обложке"
    assert book["price"] == "1500.00"


def test_guest_reserves_a_gift(client, wishlist):
    item_id = next(i["id"] for i in wishlist["items"] if i["title"] == "Наушники")
    resp = client.post(f"/api/v2/share/{wishlist['slug']}/items/{item_id}/reserve",
                       json={"reserved_by": "Маша"})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "reserved"
    assert data["reserved_by"] == "Маша"
    assert "task_id" not in data


def test_private_list_is_not_shared(client, trip):
    assert client.get(f"/api/v2/share/{trip['slug']}").status_code == 404


def test_trip_plan_and_summary(client, trip):
    plan = client.get(f"/api/v2/lists/{trip['id']}/plan-items")
    assert plan.status_code == 200, plan.text
    assert [(p["title"], p["amount"]) for p in plan.json()] == [("Отель", "20000.00")]

    resp = client.get(f"/api/v2/lists/{trip['id']}/summary")
    assert resp.status_code == 200, resp.text
    s = resp.json()
    assert s["effective_budget"] == "20000.00"   # план по статьям важнее бюджета
    assert Decimal(s["fact_amount"]) == Decimal("3500")  # вечер последнего дня — в счёт
    assert s["period_to"] == "2027-07-05"


def test_trip_without_budget_has_no_effective_budget(client, db_session):
    lst = SharedListService(db_session).create_list(ACCT, "Без бюджета", "trip")
    resp = client.get(f"/api/v2/lists/{lst['id']}/summary")
    assert resp.status_code == 200, resp.text
    assert resp.json()["effective_budget"] is None


def test_bad_trip_dates_are_400(client, trip):
    resp = client.patch(f"/api/v2/lists/{trip['id']}", json={"period_to": "05.07.2027"})
    assert resp.status_code == 400
    assert "ГГГГ-ММ-ДД" in resp.json()["detail"]
    resp = client.post("/api/v2/lists", json={"title": "X", "list_type": "trip",
                                              "period_from": "завтра"})
    assert resp.status_code == 400


def test_statuses_without_a_color_are_rejected(client, trip):
    resp = client.patch(f"/api/v2/lists/{trip['id']}",
                        json={"custom_statuses": [{"key": "a", "label": "А"}]})
    assert resp.status_code == 422
