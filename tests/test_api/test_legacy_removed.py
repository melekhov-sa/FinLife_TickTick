"""
Легаси v1 удалено: SSR-страницы, старая админка, вход по паролю,
v1 JSON API, статика и серверные сессии.

Снаружи всё это было недоступно с закрытия /legacy (фронт проксирует
только /api/v2, CalDAV ходит напрямую через Caddy), но код загружался,
путал и оставался поверхностью атаки. Тест держит дверь закрытой: если
кто-то вернёт v1-роутер или сессии — упадёт.
"""
from app.main import app
from tests.routes_helper import flat_routes


def _paths():
    paths = {r.path or "" for r in flat_routes(app.routes)}
    assert len(paths) > 200, "сломан обход маршрутов — тест проверял бы пустоту"
    return paths


def test_v1_routes_are_gone():
    legacy_prefixes = ("/admin", "/api/v1", "/api/push", "/static")
    legacy_exact = {
        "/", "/login", "/logout", "/register", "/service-worker.js",
        "/wallets", "/transactions", "/habits", "/tasks", "/events",
        "/budget", "/strategy", "/projects", "/profile",
    }
    paths = _paths()
    leftovers = sorted(
        p for p in paths
        if p in legacy_exact or p.startswith(legacy_prefixes)
    )
    assert not leftovers, f"Остались маршруты v1: {leftovers}"


def test_old_password_endpoint_is_gone():
    assert "/api/v2/profile/change-password" not in _paths()


def test_auth_surface_is_exactly_known():
    # Свой вход с 27.12 (app/api/v2/auth.py): новые адреса входа — только осознанно.
    auth = sorted(p for p in _paths() if p.startswith("/api/v2/auth/"))
    assert auth == [
        "/api/v2/auth/login", "/api/v2/auth/logout", "/api/v2/auth/password",
        "/api/v2/auth/reset", "/api/v2/auth/sessions",
        "/api/v2/auth/sessions/revoke-others", "/api/v2/auth/sessions/{session_id}",
    ]


def test_no_server_session_middleware():
    names = {m.cls.__name__ for m in app.user_middleware}
    assert "SessionMiddleware" not in names


def test_live_surface_is_intact():
    paths = _paths()
    assert "/health" in paths and "/ready" in paths
    assert "/.well-known/caldav" in paths
    assert any(p.startswith("/caldav") for p in paths)
    assert "/api/v2/plan" in paths
    assert "/api/v2/dashboard" in paths
