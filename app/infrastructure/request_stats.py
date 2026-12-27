"""Куда ушло время запроса: база, проверка входа, остальное.

Медленный запрос в журнале раньше был только числом («/dashboard — 7,6 с»),
и по нему не понять, что тормозит: сами запросы к базе, проверка входа
(разовая сверка с Supabase при первом входе) или Python и ожидание своей
очереди в процессе. Теперь
middleware заводит на запрос счётчики, а слушатели SQLAlchemy и проверка
входа их пополняют; у медленного запроса в журнал пишется разбивка.

Счётчики живут в contextvar: FastAPI копирует контекст и в задачу
middleware, и в поток пула, где выполняются синхронные ручки, — словарь
тот же, поэтому прибавки из любого места видны middleware.
"""
from __future__ import annotations

import time
from contextvars import ContextVar, Token

from sqlalchemy import event
from sqlalchemy.engine import Engine

_current: ContextVar[dict | None] = ContextVar("request_stats", default=None)


def start() -> Token:
    return _current.set({"db_n": 0, "db_ms": 0.0, "auth_ms": 0.0})


def reset(token: Token) -> None:
    _current.reset(token)


def current() -> dict | None:
    return _current.get()


def add_auth(ms: float) -> None:
    stats = _current.get()
    if stats is not None:
        stats["auth_ms"] += ms


def describe(stats: dict, total_ms: int) -> str:
    """«БД 59 запр. 120 мс · вход 450 мс · прочее 330 мс»."""
    db_ms = round(stats.get("db_ms", 0))
    auth_ms = round(stats.get("auth_ms", 0))
    parts = [f"БД {stats.get('db_n', 0)} запр. {db_ms} мс"]
    if auth_ms:
        parts.append(f"вход {auth_ms} мс")
    parts.append(f"прочее {max(0, total_ms - db_ms - auth_ms)} мс")
    return " · ".join(parts)


@event.listens_for(Engine, "before_cursor_execute")
def _before(conn, cursor, statement, parameters, context, executemany):
    if _current.get() is not None:
        conn.info["_rs_t0"] = time.perf_counter()


@event.listens_for(Engine, "after_cursor_execute")
def _after(conn, cursor, statement, parameters, context, executemany):
    stats = _current.get()
    t0 = conn.info.pop("_rs_t0", None)
    if stats is not None and t0 is not None:
        stats["db_n"] += 1
        stats["db_ms"] += (time.perf_counter() - t0) * 1000
