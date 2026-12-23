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


def test_password_and_session_endpoints_are_gone():
    # Вход и смена пароля — только через Supabase; серверной сессии у v2 нет.
    paths = _paths()
    assert "/api/v2/profile/change-password" not in paths
    assert "/api/v2/auth/logout" not in paths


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
