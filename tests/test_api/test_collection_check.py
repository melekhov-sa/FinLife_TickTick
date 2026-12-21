"""Проверка наличия предмета в коллекции.

Вопрос «у меня это уже есть?» возникает в магазине, а не дома, и ответ
нужен за секунды. Поэтому ищем по всему, чем предмет опознаётся, и для
карточных папок показываем каталог с пометкой, сколько таких уже есть.
"""
from datetime import datetime
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import JSON, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.db.models import (
    CollectionCategory, CollectionItem, PokemonCard,
)
from app.infrastructure.db.session import Base, get_db
from app.main import app

ACCT = 1
_NOW = datetime(2026, 1, 1)


@pytest.fixture()
def engine():
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine):
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()


@pytest.fixture()
def client(db):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    from app.api.v2.deps import get_user_id
    app.dependency_overrides[get_user_id] = lambda: ACCT
    yield TestClient(app)
    app.dependency_overrides.clear()


def _cat(db, cid, name, tracking="name"):
    db.add(CollectionCategory(
        id=cid, account_id=ACCT, name=name, tracking_type=tracking,
        sort_order=cid, created_at=_NOW,
    ))
    db.flush()


def _item(db, iid, cat_id, **kw):
    db.add(CollectionItem(
        id=iid, account_id=ACCT, category_id=cat_id,
        acquisition_price=Decimal("100"), current_value=Decimal("100"),
        created_at=_NOW, updated_at=_NOW, sort_order=iid, **kw,
    ))
    db.flush()


def _card(db, card_id, name, set_name="Base", number="4"):
    db.add(PokemonCard(
        id=card_id, name=name, set_id="base1", set_name=set_name,
        number=number, rarity="Rare", supertype="Pokémon",
        image_url_small=f"https://img/{card_id}.png", image_url_large=None,
    ))
    db.flush()


def _check(client, q, category_id=None):
    url = f"/api/v2/collection/check?q={q}"
    if category_id:
        url += f"&category_id={category_id}"
    r = client.get(url)
    assert r.status_code == 200, r.text
    return r.json()


class TestItemMatches:
    """Регистр кириллицы тут везде одинаковый — намеренно.

    SQLite приводит к нижнему регистру только латиницу, поэтому
    «Червонец» он бы не нашёл по «червонец», хотя Postgres находит. Это
    особенность тестовой базы, а не поиска: та же ловушка, что с
    budget_month в test_budget_matrix.
    """

    def test_found_by_name(self, client, db):
        _cat(db, 1, "Банкноты")
        _item(db, 10, 1, name="червонец 1937")

        out = _check(client, "червонец")
        assert [m["title"] for m in out["matches"]] == ["червонец 1937"]

    def test_found_by_serial_number(self, client, db):
        """Серийник — главный признак банкноты, по нему и ищут."""
        _cat(db, 1, "Банкноты", tracking="serial")
        _item(db, 10, 1, denomination="100 ₽", country="Россия", serial_number="аб1234567")

        out = _check(client, "аб12345")
        assert out["matches"][0]["subtitle"] == "аб1234567"

    def test_nothing_found_is_an_empty_list(self, client, db):
        _cat(db, 1, "Банкноты")
        _item(db, 10, 1, name="червонец 1937")

        assert _check(client, "рубль")["matches"] == []

    def test_a_folder_narrows_the_search(self, client, db):
        """По папкам: проверяю конкретную, чужие совпадения не мешают."""
        _cat(db, 1, "Банкноты")
        _cat(db, 2, "Монеты")
        _item(db, 10, 1, name="юбилейный рубль")
        _item(db, 20, 2, name="юбилейный рубль")

        out = _check(client, "юбилейный", category_id=2)
        assert [m["category_id"] for m in out["matches"]] == [2]
        assert out["matches"][0]["category_name"] == "Монеты"

    def test_too_short_query_asks_nothing(self, client, db):
        _cat(db, 1, "Банкноты")
        _item(db, 10, 1, name="червонец")

        assert _check(client, "ч") == {"query": "ч", "matches": [], "cards": []}


class TestPokemonCards:
    def test_catalog_shows_how_many_you_own(self, client, db):
        _cat(db, 1, "Покемоны", tracking="pokemon")
        _card(db, "base1-4", "Charizard")
        _item(db, 10, 1, name="Charizard", pokemon_card_id="base1-4")

        out = _check(client, "chariz", category_id=1)
        assert [(c["card_id"], c["owned_count"]) for c in out["cards"]] == [("base1-4", 1)]

    def test_a_card_you_do_not_own_is_marked_zero(self, client, db):
        _cat(db, 1, "Покемоны", tracking="pokemon")
        _card(db, "base1-15", "Venusaur")

        out = _check(client, "venus", category_id=1)
        assert out["cards"][0]["owned_count"] == 0
        assert out["matches"] == []

    def test_other_folders_get_no_card_hints(self, client, db):
        """В папке с банкнотами подсказка из покемонов — шум."""
        _cat(db, 1, "Банкноты")
        _card(db, "base1-4", "Charizard")

        assert _check(client, "chariz", category_id=1)["cards"] == []
