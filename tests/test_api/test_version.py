"""
Версия сборки: какой коммит сейчас работает на проде.

Её смотрят двое: экран «Настройки» (видно, что выкладка дошла, и что
интерфейс с сервером одной версии) и deploy_prod.sh — после выкладки он
сверяет, что отвечает именно новый контейнер, а не старый. Поэтому адрес
открыт без входа: номер коммита публичного репозитория — не секрет.
"""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


@pytest.fixture()
def anon_client():
    """Клиент без Authorization и без подмены get_user_id."""
    saved = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    try:
        yield TestClient(app, raise_server_exceptions=False)
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved)


def _settings(**update):
    return get_settings().model_copy(update=update)


def test_version_is_public_and_reports_build(anon_client):
    s = _settings(APP_VERSION="abc1234", APP_BUILD_TIME="2026-12-22T10:00:00Z")
    with patch("app.api.v2.system.get_settings", return_value=s):
        r = anon_client.get("/api/v2/system/version")
    assert r.status_code == 200
    assert r.json() == {"version": "abc1234", "build_time": "2026-12-22T10:00:00Z"}


def test_version_defaults_to_dev_without_build_info(anon_client):
    # Локальный запуск и тесты: переменные не заданы — честное «dev».
    s = _settings(APP_VERSION="dev", APP_BUILD_TIME="")
    with patch("app.api.v2.system.get_settings", return_value=s):
        r = anon_client.get("/api/v2/system/version")
    assert r.status_code == 200
    assert r.json() == {"version": "dev", "build_time": None}
