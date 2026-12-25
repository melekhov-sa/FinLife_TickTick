"""Правка предметов и папок коллекции (PATCH /collection/items, /categories).

Форма правки шлёт все поля разом: пустые — как null, а при перевыборе
карточки покемона — её id, сет, номер, редкость и картинку. Раньше сервер
пропускал null (очистить комментарий или дату было нельзя) и не принимал
поля карточки вовсе: менялось только название, остальное оставалось от
старой карточки.
"""
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.db.models import CollectionCategory, CollectionItem
from app.infrastructure.db.session import get_db
from app.main import app

ACCT = 1
_NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    from app.api.v2.deps import get_user_id
    app.dependency_overrides[get_user_id] = lambda: ACCT
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def pokemon_item(db_session):
    db_session.add(CollectionCategory(
        id=1, account_id=ACCT, name="Покемоны", tracking_type="pokemon",
        sort_order=1, created_at=_NOW,
    ))
    db_session.add(CollectionItem(
        id=10, account_id=ACCT, category_id=1, name="Charizard",
        pokemon_card_id="base1-4", pokemon_set_name="Base", pokemon_card_number="4",
        pokemon_rarity="Rare Holo", pokemon_image_url="https://img/base1-4.png",
        acquisition_date=date(2025, 5, 1), comment="из детства",
        acquisition_price=Decimal("100"), current_value=Decimal("500"),
        sort_order=1, created_at=_NOW, updated_at=_NOW,
    ))
    db_session.flush()
    return 10


def _patch(client, item_id, payload):
    r = client.patch(f"/api/v2/collection/items/{item_id}", json=payload)
    assert r.status_code == 200, r.text
    return r.json()


def test_repicked_card_saves_all_card_fields(client, db_session, pokemon_item):
    out = _patch(client, pokemon_item, {
        "category_id": 1, "name": "Blastoise",
        "pokemon_card_id": "base1-2", "pokemon_set_name": "Base", "pokemon_card_number": "2",
        "pokemon_rarity": "Rare Holo", "pokemon_image_url": "https://img/base1-2.png",
        "acquisition_date": "2025-05-01", "acquisition_price": 100, "current_value": 500,
        "comment": "из детства",
    })
    assert out["name"] == "Blastoise"
    assert out["pokemon_card_id"] == "base1-2"
    assert out["pokemon_card_number"] == "2"
    assert out["pokemon_image_url"] == "https://img/base1-2.png"


def test_cleared_fields_are_saved_as_empty(client, db_session, pokemon_item):
    out = _patch(client, pokemon_item, {"comment": None, "acquisition_date": None})
    assert out["comment"] is None
    assert out["acquisition_date"] is None


def test_partial_patch_keeps_other_fields(client, db_session, pokemon_item):
    out = _patch(client, pokemon_item, {"current_value": 700})
    assert out["current_value"] == 700
    assert out["name"] == "Charizard"
    assert out["comment"] == "из детства"
    assert out["pokemon_card_id"] == "base1-4"


def test_null_money_fields_do_not_break_the_item(client, db_session, pokemon_item):
    # Суммы в базе NOT NULL: null в запросе — «не менять», а не 500.
    out = _patch(client, pokemon_item, {"acquisition_price": None, "current_value": None})
    assert out["acquisition_price"] == 100
    assert out["current_value"] == 500


def test_category_emoji_can_be_removed(client, db_session, pokemon_item):
    # Форма папки шлёт пустой значок как null — раньше его пропускали.
    db_session.get(CollectionCategory, 1).emoji = "⚡"
    db_session.flush()
    r = client.patch("/api/v2/collection/categories/1", json={"name": "Покемоны", "emoji": None})
    assert r.status_code == 200, r.text
    assert r.json()["emoji"] is None
    assert r.json()["name"] == "Покемоны"
