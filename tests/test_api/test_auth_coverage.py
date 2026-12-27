"""
Каждый адрес /api/v2 требует входа — кроме явного списка публичных.

В проекте вход проверяется не одной зависимостью на весь роутер, а
вызовом в каждом обработчике: `user_id = get_user_id(request, db)`,
`get_current_user(...)`, `_require_admin(...)` или `Depends(get_user_id)`.
Забыть строчку в новом эндпоинте легко, а заметить снаружи — некому:
данные отдадутся любому. Тест падает на любом обработчике без проверки
входа, которого нет в PUBLIC.

Добавляешь публичный адрес осознанно — внеси его в PUBLIC с причиной.
"""
import inspect
import re

from app.api.v2.deps import get_auth_session, get_user_id
from app.main import app
from tests.routes_helper import api_routes

# Любой из этих вызовов в обработчике (или в его внутренней _функции)
# означает проверку входа.
AUTH_MARKERS = ("get_user_id(", "get_current_user(", "get_auth_session(", "_require_admin(")

# Анонимные — осознанно.
PUBLIC = {
    ("POST", "/api/v2/telegram/webhook/{secret}"): "вебхук Telegram, секрет в пути",
    ("GET", "/api/v2/push/vapid-key"): "публичный ключ web-push",
    ("GET", "/api/v2/share/{slug}"): "публичная ссылка на список",
    ("POST", "/api/v2/share/{slug}/items/{item_id}/reserve"): "гость бронирует пункт по публичной ссылке",
    ("GET", "/api/v2/widget/{kind}"): "виджет iPhone, вход по токену виджета",
    ("GET", "/api/v2/system/version"): "версия сборки, её сверяет deploy_prod.sh",
    ("POST", "/api/v2/system/csp-report"): "отчёты CSP шлёт браузер без входа; лимит частоты",
    ("POST", "/api/v2/auth/login"): "сам вход: лимит попыток, проверка своего сайта",
    ("POST", "/api/v2/auth/logout"): "выход удаляет только сессию из присланной cookie",
    ("POST", "/api/v2/auth/reset"): "сброс по разовому ключу из ссылки; лимит попыток",
}


def _v2_routes():
    routes = [r for r in api_routes(app.routes) if r.path.startswith("/api/v2")]
    # Страж, который видит ноль адресов, проходит всегда — так уже было при
    # обновлении FastAPI (роутеры стали вложенными). Адресов сейчас ~290.
    assert len(routes) > 200, f"найдено всего {len(routes)} маршрутов /api/v2 — сломан обход"
    return routes


def _depends_on_get_user_id(dependant) -> bool:
    return any(d.call in (get_user_id, get_auth_session) or _depends_on_get_user_id(d)
               for d in dependant.dependencies)


def _checks_auth(fn, depth: int = 1) -> bool:
    src = inspect.getsource(fn)
    if any(m in src for m in AUTH_MARKERS):
        return True
    if depth == 0:
        return False
    # Обработчик-обёртка: проверка во внутренней функции того же модуля
    # (например, analytics_productivity → _analytics_productivity_impl).
    for name in set(re.findall(r"\b(_\w+)\(", src)):
        inner = fn.__globals__.get(name)
        if inspect.isfunction(inner) and inner.__module__ == fn.__module__ and _checks_auth(inner, depth - 1):
            return True
    return False


def test_every_v2_endpoint_checks_auth_or_is_listed_public():
    unguarded = []
    for route in _v2_routes():
        for method in sorted(route.methods - {"HEAD", "OPTIONS"}):
            if (method, route.path) in PUBLIC:
                continue
            if _depends_on_get_user_id(route.original_route.dependant) or _checks_auth(route.endpoint):
                continue
            unguarded.append(f"{method} {route.path}  ({route.endpoint.__module__}.{route.endpoint.__name__})")
    assert not unguarded, "Эндпоинты без проверки входа:\n" + "\n".join(unguarded)


def test_public_list_has_no_stale_entries():
    # Удалили публичный адрес — убери его и из списка, чтобы список не врал.
    existing = {(m, r.path) for r in _v2_routes() for m in r.methods}
    stale = sorted(f"{m} {p}" for (m, p) in PUBLIC if (m, p) not in existing)
    assert not stale, f"В PUBLIC есть несуществующие адреса: {stale}"
