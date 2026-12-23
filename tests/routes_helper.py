"""Обход всех маршрутов приложения — для тестов-стражей.

С FastAPI 0.16x подключённые роутеры лежат в `app.routes` вложенными
объектами (`_IncludedRouter`), а не плоским списком: перебор `app.routes`
видит только верхний уровень, и страж молча проверяет ноль адресов.
FastAPI сам обходит дерево через `iter_route_contexts` (так строится
OpenAPI) — им и пользуемся. У каждого элемента есть `.path` (полный, с
префиксами), `.methods`, `.endpoint` и `.original_route` (сам APIRoute).
"""
from fastapi.routing import APIRoute, iter_route_contexts


def flat_routes(routes):
    return list(iter_route_contexts(routes))


def api_routes(routes):
    """Только API-маршруты (APIRoute), с полными путями."""
    return [r for r in flat_routes(routes) if isinstance(r.original_route, APIRoute)]
