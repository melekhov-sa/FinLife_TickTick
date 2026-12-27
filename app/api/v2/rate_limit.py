"""Ограничение частоты запросов на дорогих и публичных адресах.

Зачем: ИИ и Кинопоиск стоят денег и квоты, загрузки занимают диск, а
публичные адреса (общий список, виджет) открыты всем. Если токен утечёт
или кто-то начнёт перебирать ссылки — счёт и диск не должны улететь.

Устроено просто: скользящее окно в памяти процесса. Бэкенд — один
процесс uvicorn, так что общего хранилища (Redis) не нужно; после
рестарта счётчики обнуляются — для защиты от перебора это не важно.

Использование — зависимостью эндпоинта:

    @router.post("/ai-ops/parse", dependencies=[Depends(limit("ai", 30, 3600))])

Ключ по умолчанию — пользователь (по сессии входа), для публичных
адресов — IP клиента (by_ip). Сверх лимита — 429 с заголовком Retry-After.
"""
from __future__ import annotations

import hashlib
import math
import threading
import time
from typing import Callable

from fastapi import HTTPException, Request

from app.api.v2.session_cookie import read_token

_lock = threading.Lock()
_hits: dict[tuple[str, str], list[float]] = {}


def _reset_for_tests() -> None:
    with _lock:
        _hits.clear()


def client_ip(request: Request) -> str:
    """IP клиента. Caddy подставляет его первым в X-Forwarded-For (и не
    доверяет заголовку, присланному клиентом); Next при проксировании
    дописывает свой адрес следом."""
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "?"


def by_user(request: Request) -> str:
    """Ключ — сессия входа (хеш ключа из cookie). Проверять её здесь не
    нужно: чужая или истёкшая всё равно получит 401 в самом обработчике,
    а утёкшая настоящая — упрётся в лимит."""
    token = read_token(request)
    if token:
        return "s:" + hashlib.sha256(token.encode()).hexdigest()[:24]
    return "ip:" + client_ip(request)


def by_ip(request: Request) -> str:
    return "ip:" + client_ip(request)


def everyone(request: Request) -> str:
    """Общий потолок на всех: от перебора с разных адресов."""
    return "*"


def hit(bucket: str, key: str, max_calls: int, per_seconds: int) -> float | None:
    """Учесть вызов. None — можно; число — сколько секунд ждать."""
    now = time.monotonic()
    with _lock:
        recent = [t for t in _hits.get((bucket, key), []) if now - t < per_seconds]
        if len(recent) >= max_calls:
            _hits[(bucket, key)] = recent
            return per_seconds - (now - recent[0])
        recent.append(now)
        _hits[(bucket, key)] = recent
        if len(_hits) > 5000:  # не копим ключи бесконечно
            for k in [k for k, v in _hits.items() if not v or now - v[-1] > 3600]:
                del _hits[k]
        return None


def limit(bucket: str, max_calls: int, per_seconds: int,
          key: Callable[[Request], str] = by_user):
    """Зависимость FastAPI: не больше max_calls за per_seconds на ключ."""
    def dependency(request: Request) -> None:
        wait = hit(bucket, key(request), max_calls, per_seconds)
        if wait is not None:
            raise HTTPException(
                status_code=429,
                detail="Слишком много запросов — попробуйте чуть позже",
                headers={"Retry-After": str(max(1, math.ceil(wait)))},
            )
    dependency.__name__ = f"rate_limit_{bucket}"
    return dependency
