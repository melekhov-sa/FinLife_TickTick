"""Правка записи медиалога (PATCH /media/{id}).

Если при правке выбрать в подсказках другой фильм, форма шлёт его kp_id.
Раньше модель правки kp_id не принимала: название и обложка менялись, а
привязка к Кинопоиску (по ней подтягиваются премьеры) оставалась от
старого фильма.
"""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.db.session import get_db
from app.main import app

ACCT = 1


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    # Без ключа Кинопоиска создание с kp_id не ходит в сеть, даже если ключ
    # задан в .env разработчика.
    with patch("app.api.v2.media.get_user_id", return_value=ACCT), \
         patch("app.api.v2.media.get_kinopoisk_key", return_value=None):
        yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def movie(client):
    r = client.post("/api/v2/media", json={
        "media_type": "movie", "title": "Дюна", "status": "want",
        "kp_id": 409424, "cover_url": "https://img/dune.jpg",
    })
    assert r.status_code == 201, r.text
    return r.json()


def test_repicked_film_replaces_kp_link(client, movie):
    r = client.patch(f"/api/v2/media/{movie['id']}", json={
        "title": "Дюна: Часть вторая", "kp_id": 4540126, "cover_url": "https://img/dune2.jpg",
    })
    assert r.status_code == 200, r.text
    assert r.json()["kp_id"] == 4540126
    assert r.json()["title"] == "Дюна: Часть вторая"


def test_title_fix_keeps_kp_link_and_cover(client, movie):
    # Опечатку правят руками: форма тогда не шлёт ни kp_id, ни обложку.
    r = client.patch(f"/api/v2/media/{movie['id']}", json={"title": "Дюна (2021)"})
    assert r.status_code == 200, r.text
    assert r.json()["kp_id"] == 409424
    assert r.json()["cover_url"] == "https://img/dune.jpg"
