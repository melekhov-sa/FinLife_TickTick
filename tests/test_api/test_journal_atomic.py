"""Запись события и проекция — одно сохранение.

Раньше use case сохранял событие в журнал, а потом запускал проектор. Если
проекция падала (строка длиннее колонки, занятое имя…), событие оставалось
в журнале, checkpoint проектора застревал на нём, и все следующие правки
этого раздела у пользователя падали — навсегда.
"""
import pytest

from app.infrastructure.db.models import EventLog
from tests.api_sweep import ADMIN, ApiClient


@pytest.fixture
def api(db_session):
    with ApiClient(db_session) as client:
        yield client


def _events(api) -> int:
    return api.db.query(EventLog).filter(EventLog.account_id == ADMIN).count()


def test_too_long_title_is_refused_and_leaves_nothing_in_journal(api):
    goal_id = api.create("/goals", {"title": "Отпуск", "currency": "RUB"})["goal_id"]
    before = _events(api)

    r = api.client.patch(f"/api/v2/goals/{goal_id}", json={"title": "x" * 5000})

    assert r.status_code == 400, r.text
    assert "Слишком длинный" in r.json()["detail"]
    assert _events(api) == before

    r = api.client.patch(f"/api/v2/goals/{goal_id}", json={"title": "Море"})
    assert r.status_code == 200, r.text
    titles = [g["title"] for g in api.get("/api/v2/goals").json()]
    assert "Море" in titles


def test_failed_second_projector_does_not_block_transactions(api):
    # У операции три проектора; номер категории вне integer роняет второй
    # (лента). Раньше первый уже сохранял событие, и лента застревала.
    wallet = api.create("/wallets", {"title": "Карта", "wallet_type": "REGULAR",
                                     "currency": "RUB", "initial_balance": "1000"})["wallet_id"]
    cat = api.create("/fin-categories", {"title": "Еда", "category_type": "EXPENSE"})["category_id"]
    tx = api.create("/transactions", {"operation_type": "EXPENSE", "amount": "100",
                                      "wallet_id": wallet, "category_id": cat,
                                      "description": "обед"})["id"]
    before = _events(api)

    r = api.client.patch(f"/api/v2/transactions/{tx}", json={"category_id": 2**31})
    assert r.status_code == 400, r.text
    assert _events(api) == before

    r = api.client.patch(f"/api/v2/transactions/{tx}", json={"description": "ужин"})
    assert r.status_code == 200, r.text
    assert "ужин" in api.get("/api/v2/transactions").text
