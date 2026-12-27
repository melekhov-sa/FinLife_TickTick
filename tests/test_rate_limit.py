"""Ограничение частоты запросов (блок 1): дорогие и публичные адреса.

ИИ и Кинопоиск стоят денег, загрузки занимают диск, публичный список и
виджет открыты всем. Утёкший токен или перебор ссылок не должны
обернуться счётом за ИИ или забитым диском.
"""
from unittest.mock import patch

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.api.v2 import rate_limit
from app.api.v2.rate_limit import by_ip, limit
from app.api.v2.session_cookie import cookie_name
from app.main import app


@pytest.fixture(autouse=True)
def _clean():
    rate_limit._reset_for_tests()
    yield
    rate_limit._reset_for_tests()


def _mini_app(dep):
    mini = FastAPI()

    @mini.get("/x", dependencies=[Depends(dep)])
    def x():
        return {"ok": True}

    return TestClient(mini)


def test_over_the_limit_gets_429_with_retry_after():
    c = _mini_app(limit("t", 3, 60))
    codes = [c.get("/x", headers={"Cookie": f"{cookie_name()}=a"}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    r = c.get("/x", headers={"Cookie": f"{cookie_name()}=a"})
    assert 1 <= int(r.headers["Retry-After"]) <= 60


def test_limits_are_per_user():
    c = _mini_app(limit("t", 1, 60))
    assert c.get("/x", headers={"Cookie": f"{cookie_name()}=a"}).status_code == 200
    assert c.get("/x", headers={"Cookie": f"{cookie_name()}=b"}).status_code == 200
    assert c.get("/x", headers={"Cookie": f"{cookie_name()}=a"}).status_code == 429


def test_window_slides():
    c = _mini_app(limit("t", 1, 60))
    with patch.object(rate_limit.time, "monotonic", return_value=1000.0):
        assert c.get("/x").status_code == 200
        assert c.get("/x").status_code == 429
    with patch.object(rate_limit.time, "monotonic", return_value=1061.0):
        assert c.get("/x").status_code == 200


def test_ip_key_takes_the_client_from_x_forwarded_for():
    # Caddy ставит настоящий IP первым, Next дописывает свой следом.
    c = _mini_app(limit("t", 1, 60, key=by_ip))
    assert c.get("/x", headers={"X-Forwarded-For": "1.1.1.1, 172.18.0.5"}).status_code == 200
    assert c.get("/x", headers={"X-Forwarded-For": "2.2.2.2, 172.18.0.5"}).status_code == 200
    assert c.get("/x", headers={"X-Forwarded-For": "1.1.1.1, 172.18.0.5"}).status_code == 429


# ── подключено к настоящим адресам ────────────────────────────────────────

LIMITED = {
    ("POST", "/api/v2/ai-ops/parse"): "ai",
    ("POST", "/api/v2/admin/openai-config/test"): "ai",
    ("GET", "/api/v2/media/lookup"): "kinopoisk",
    ("GET", "/api/v2/media/kp-premiere"): "kinopoisk",
    ("POST", "/api/v2/media/{entry_id}/kp-refresh"): "kinopoisk",
    ("POST", "/api/v2/tasks/{task_id}/attachments"): "upload",
    ("POST", "/api/v2/lists/items/{item_id}/image"): "upload",
    ("GET", "/api/v2/share/{slug}"): "share",
    ("POST", "/api/v2/share/{slug}/items/{item_id}/reserve"): "share_reserve",
    ("GET", "/api/v2/widget/{kind}"): "widget",
    ("POST", "/api/v2/system/csp-report"): "csp",
}


def _buckets_of(route) -> set[str]:
    names = set()

    def walk(dependant):
        for d in dependant.dependencies:
            name = getattr(d.call, "__name__", "")
            if name.startswith("rate_limit_"):
                names.add(name.removeprefix("rate_limit_"))
            walk(d)

    walk(route.original_route.dependant)
    return names


def test_expensive_and_public_endpoints_are_limited():
    from tests.routes_helper import api_routes
    routes = {(m, r.path): r for r in api_routes(app.routes) for m in r.methods}
    missing = [f"{m} {p}" for (m, p) in LIMITED if (m, p) not in routes]
    assert not missing, f"адреса не найдены (переименованы?): {missing}"
    unlimited = [f"{m} {p} (ждали {b})" for (m, p), b in LIMITED.items()
                 if b not in _buckets_of(routes[(m, p)])]
    assert not unlimited, "Без ограничения частоты:\n" + "\n".join(unlimited)
