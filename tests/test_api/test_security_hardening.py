"""Закрытые дыры: что должно оставаться закрытым.

- Кинопоиск-эндпоинты ходят наружу с нашим платным ключом — без входа
  ими не должен пользоваться никто, а отладочный kp-raw вообще удалён.
- В проде (DEBUG=False) нет /docs и /openapi.json, а ответ 500 не несёт
  текст исключения (в нём бывают SQL, пути и данные).
"""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app, create_app


@pytest.fixture()
def anon_client():
    """Клиент без заголовка Authorization и без подмены get_user_id."""
    saved = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    try:
        yield TestClient(app, raise_server_exceptions=False)
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved)


class TestKinopoiskNeedsLogin:
    def test_lookup_rejects_anonymous(self, anon_client):
        r = anon_client.get("/api/v2/media/lookup?media_type=movie&q=Дюна")
        assert r.status_code == 401

    def test_premiere_rejects_anonymous(self, anon_client):
        r = anon_client.get("/api/v2/media/kp-premiere?kp_id=409424")
        assert r.status_code == 401

    def test_debug_raw_endpoint_is_gone(self, anon_client):
        r = anon_client.get("/api/v2/media/kp-raw/409424")
        assert r.status_code == 404


def _prod_app():
    prod = get_settings().model_copy(update={"DEBUG": False})
    with patch("app.main.get_settings", return_value=prod):
        return create_app()


class TestProductionApp:
    def test_api_schema_is_not_published(self):
        client = TestClient(_prod_app())
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path).status_code == 404, path

    def test_server_error_does_not_leak_exception_text(self):
        prod_app = _prod_app()

        @prod_app.get("/__boom")
        def boom():
            raise RuntimeError("SELECT secret FROM users WHERE token='abc'")

        client = TestClient(prod_app, raise_server_exceptions=False)
        r = client.get("/__boom")
        assert r.status_code == 500
        assert "secret" not in r.text
        assert "SELECT" not in r.text

    def test_debug_mode_keeps_docs_for_local_work(self):
        dev = get_settings().model_copy(update={"DEBUG": True})
        with patch("app.main.get_settings", return_value=dev):
            dev_app = create_app()
        assert TestClient(dev_app).get("/openapi.json").status_code == 200
