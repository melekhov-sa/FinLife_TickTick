"""Ручки подписок (/api/v2/subscriptions, /api/v2/contacts).

Логика покрытий и компенсаций проверена в test_application/test_subscriptions.py;
здесь — то, что делают сами ручки: список с участниками и сроками, правка,
архив, участники, продление, компенсация, контакты и чужие данные.
"""
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.api.v2.deps import get_user_id
from app.infrastructure.db.models import (
    CategoryInfo, ContactModel, SubscriptionModel, TransactionFeed, WalletBalance,
)
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils.clock import today_local

ACCT = 1
OTHER = 2
_NOW = datetime(2026, 1, 1)


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_user_id] = lambda: ACCT        # ручки с Depends(get_user_id)
    with patch("app.api.v2.subscriptions.get_user_id", return_value=ACCT):  # и с вызовом внутри
        yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def cats(db_session):
    for cid, ctype in ((10, "EXPENSE"), (20, "INCOME")):
        db_session.add(CategoryInfo(
            category_id=cid, account_id=ACCT, title=f"Кат {cid}", category_type=ctype,
            is_system=False, is_archived=False, created_at=_NOW,
        ))
    db_session.flush()


@pytest.fixture()
def wallet(db_session):
    db_session.add(WalletBalance(
        wallet_id=1, account_id=ACCT, title="Карта", currency="RUB",
        wallet_type="REGULAR", balance=Decimal("1000"), is_archived=False, created_at=_NOW,
    ))
    db_session.flush()


def _sub(client, name="Кинопоиск") -> int:
    r = client.post("/api/v2/subscriptions", json={
        "name": name, "expense_category_id": 10, "income_category_id": 20,
    })
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _contact(client, name) -> int:
    r = client.post("/api/v2/contacts", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _member(client, sub_id, contact_id, **extra):
    return client.post(f"/api/v2/subscriptions/{sub_id}/members", json={"contact_id": contact_id, **extra})


def _list(client, archived=False):
    r = client.get("/api/v2/subscriptions" + ("?include_archived=true" if archived else ""))
    assert r.status_code == 200, r.text
    return {s["id"]: s for s in r.json()}


def _foreign_sub(db_session) -> int:
    s = SubscriptionModel(
        account_id=OTHER, name="Чужая", expense_category_id=10, income_category_id=20,
        is_archived=False,
    )
    db_session.add(s)
    db_session.flush()
    return s.id


def _in(days: int) -> str:
    return (today_local() + timedelta(days=days)).isoformat()


class TestCreateAndList:
    def test_created_subscription_is_listed(self, client, cats):
        sid = _sub(client, "Яндекс Плюс")
        s = _list(client)[sid]
        assert s["name"] == "Яндекс Плюс"
        assert s["members"] == [] and s["total_members"] == 0
        assert s["paid_until_self"] is None and s["days_left_self"] is None
        assert s["is_archived"] is False

    def test_empty_name_is_rejected(self, client, cats):
        r = client.post("/api/v2/subscriptions", json={
            "name": "  ", "expense_category_id": 10, "income_category_id": 20,
        })
        assert r.status_code == 400

    def test_foreign_subscriptions_are_not_listed(self, client, cats, db_session):
        foreign = _foreign_sub(db_session)
        assert foreign not in _list(client, archived=True)


class TestUpdate:
    def test_rename_and_set_then_clear_paid_until(self, client, cats):
        sid = _sub(client)
        r = client.patch(f"/api/v2/subscriptions/{sid}", json={"name": " Кино ", "paid_until_self": _in(10)})
        assert r.status_code == 200
        s = _list(client)[sid]
        assert s["name"] == "Кино"
        assert s["paid_until_self"] == _in(10) and s["days_left_self"] == 10

        client.patch(f"/api/v2/subscriptions/{sid}", json={"paid_until_self": ""})
        assert _list(client)[sid]["paid_until_self"] is None

    def test_bad_date_is_400_not_500(self, client, cats):
        sid = _sub(client)
        r = client.patch(f"/api/v2/subscriptions/{sid}", json={"paid_until_self": "31.12.2026"})
        assert r.status_code == 400

    def test_foreign_subscription_is_404(self, client, cats, db_session):
        foreign = _foreign_sub(db_session)
        assert client.patch(f"/api/v2/subscriptions/{foreign}", json={"name": "Моя"}).status_code == 404
        assert db_session.get(SubscriptionModel, foreign).name == "Чужая"


class TestArchive:
    def test_archive_hides_and_restore_returns(self, client, cats):
        sid = _sub(client)
        assert client.delete(f"/api/v2/subscriptions/{sid}").status_code == 204
        assert sid not in _list(client)
        assert _list(client, archived=True)[sid]["is_archived"] is True

        assert client.post(f"/api/v2/subscriptions/{sid}/restore").status_code == 200
        assert _list(client)[sid]["is_archived"] is False

    def test_foreign_subscription_cannot_be_archived(self, client, cats, db_session):
        foreign = _foreign_sub(db_session)
        assert client.delete(f"/api/v2/subscriptions/{foreign}").status_code == 404
        assert db_session.get(SubscriptionModel, foreign).is_archived is False


class TestMembers:
    def test_members_listed_soonest_first_with_payment(self, client, cats):
        sid = _sub(client)
        anna, boris, vera = _contact(client, "Анна"), _contact(client, "Борис"), _contact(client, "Вера")
        assert _member(client, sid, anna, paid_until=_in(30), payment_per_month=150).status_code == 201
        assert _member(client, sid, boris, paid_until=_in(3)).status_code == 201
        assert _member(client, sid, vera).status_code == 201   # без срока — в конце

        members = _list(client)[sid]["members"]
        assert [(m["contact_name"], m["days_left"]) for m in members] == [
            ("Борис", 3), ("Анна", 30), ("Вера", None),
        ]
        assert members[1]["payment_per_month"] == 150
        assert _list(client)[sid]["total_members"] == 3

    def test_same_contact_cannot_be_added_twice(self, client, cats):
        """В окне «Добавить участника» видны все контакты, и уже добавленные тоже."""
        sid = _sub(client)
        anna = _contact(client, "Анна")
        assert _member(client, sid, anna).status_code == 201

        r = _member(client, sid, anna)

        assert r.status_code == 400
        assert "уже" in r.json()["detail"]
        assert _list(client)[sid]["total_members"] == 1

    def test_removed_member_can_be_added_again(self, client, cats):
        sid = _sub(client)
        anna = _contact(client, "Анна")
        mid = _member(client, sid, anna).json()["id"]
        assert client.delete(f"/api/v2/subscriptions/{sid}/members/{mid}").status_code == 204
        assert _list(client)[sid]["members"] == []

        assert _member(client, sid, anna).status_code == 201
        assert _list(client)[sid]["total_members"] == 1

    def test_foreign_contact_is_404(self, client, cats, db_session):
        sid = _sub(client)
        c = ContactModel(account_id=OTHER, name="Чужой")
        db_session.add(c)
        db_session.flush()
        assert _member(client, sid, c.id).status_code == 404

    def test_update_member_term_and_payment(self, client, cats):
        sid = _sub(client)
        mid = _member(client, sid, _contact(client, "Анна")).json()["id"]
        r = client.patch(f"/api/v2/subscriptions/{sid}/members/{mid}",
                         json={"paid_until": _in(7), "payment_per_month": 99})
        assert r.status_code == 200
        m = _list(client)[sid]["members"][0]
        assert (m["days_left"], m["payment_per_month"]) == (7, 99)

    def test_bad_member_date_is_400_not_500(self, client, cats):
        sid = _sub(client)
        anna = _contact(client, "Анна")
        assert _member(client, sid, anna, paid_until="1 мая").status_code == 400
        mid = _member(client, sid, anna).json()["id"]
        r = client.patch(f"/api/v2/subscriptions/{sid}/members/{mid}", json={"paid_until": "1 мая"})
        assert r.status_code == 400

    def test_member_of_another_subscription_is_404(self, client, cats):
        a, b = _sub(client, "А"), _sub(client, "Б")
        mid = _member(client, a, _contact(client, "Анна")).json()["id"]
        assert client.patch(f"/api/v2/subscriptions/{b}/members/{mid}", json={"paid_until": _in(7)}).status_code == 404
        assert client.delete(f"/api/v2/subscriptions/{b}/members/{mid}").status_code == 404


class TestRenew:
    def test_renew_self_and_member(self, client, cats):
        sid = _sub(client)
        mid = _member(client, sid, _contact(client, "Анна")).json()["id"]

        r = client.post(f"/api/v2/subscriptions/{sid}/renew", json={"paid_until": _in(31)})
        assert r.json() == {"ok": True, "paid_until": _in(31)}
        client.post(f"/api/v2/subscriptions/{sid}/renew", json={"member_id": mid, "paid_until": _in(62)})

        s = _list(client)[sid]
        assert s["days_left_self"] == 31
        assert s["members"][0]["days_left"] == 62

    def test_bad_date_is_400(self, client, cats):
        sid = _sub(client)
        assert client.post(f"/api/v2/subscriptions/{sid}/renew", json={"paid_until": "завтра"}).status_code == 400

    def test_foreign_subscription_is_404(self, client, cats, db_session):
        foreign = _foreign_sub(db_session)
        assert client.post(f"/api/v2/subscriptions/{foreign}/renew", json={"paid_until": _in(5)}).status_code == 404


class TestCompensate:
    def test_income_on_wallet_and_new_term(self, client, cats, wallet, db_session):
        sid = _sub(client)
        mid = _member(client, sid, _contact(client, "Анна")).json()["id"]

        r = client.post(f"/api/v2/subscriptions/{sid}/compensate", json={
            "member_id": mid, "wallet_id": 1, "amount": "250", "new_paid_until": _in(30),
        })

        assert r.status_code == 200, r.text
        assert _list(client)[sid]["members"][0]["days_left"] == 30
        tx = db_session.query(TransactionFeed).filter(TransactionFeed.account_id == ACCT).one()
        assert (tx.operation_type, tx.amount, tx.category_id) == ("INCOME", Decimal("250"), 20)
        assert tx.description == "Компенсация от Анна"
        db_session.expire_all()
        assert db_session.get(WalletBalance, 1).balance == Decimal("1250")

    @pytest.mark.parametrize("field,value", [("amount", "много"), ("new_paid_until", "скоро")])
    def test_bad_input_is_400_not_500(self, client, cats, wallet, field, value):
        sid = _sub(client)
        mid = _member(client, sid, _contact(client, "Анна")).json()["id"]
        body = {"member_id": mid, "wallet_id": 1, "amount": "250", "new_paid_until": _in(30), field: value}
        assert client.post(f"/api/v2/subscriptions/{sid}/compensate", json=body).status_code == 400

    def test_rule_violation_is_400_with_reason(self, client, cats, wallet):
        sid = _sub(client)
        mid = _member(client, sid, _contact(client, "Анна")).json()["id"]
        r = client.post(f"/api/v2/subscriptions/{sid}/compensate", json={
            "member_id": mid, "wallet_id": 1, "amount": "250", "new_paid_until": _in(-1),
        })
        assert r.status_code == 400
        assert "позже" in r.json()["detail"]


class TestContacts:
    def test_create_list_sorted_and_delete(self, client):
        boris, anna = _contact(client, " Борис "), _contact(client, "Анна")
        assert client.get("/api/v2/contacts").json() == [
            {"id": anna, "name": "Анна"}, {"id": boris, "name": "Борис"},
        ]
        assert client.delete(f"/api/v2/contacts/{boris}").status_code == 204
        assert [c["name"] for c in client.get("/api/v2/contacts").json()] == ["Анна"]

    def test_foreign_contact_is_not_deleted(self, client, db_session):
        c = ContactModel(account_id=OTHER, name="Чужой", is_archived=False)
        db_session.add(c)
        db_session.flush()
        client.delete(f"/api/v2/contacts/{c.id}")
        db_session.expire_all()
        assert db_session.get(ContactModel, c.id).is_archived is False
