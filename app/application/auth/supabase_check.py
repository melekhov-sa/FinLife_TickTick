"""Разовая сверка пароля с Supabase — только при первом входе владельца
после перехода на свой вход (у него ещё нет своего отпечатка). Идёт с
сервера, не с телефона: VPN и зависания supabase-js тут ни при чём.
Убрать вместе с настройками SUPABASE_* во втором релизе."""
import logging
import time

import httpx

from app.config import get_settings
from app.infrastructure import request_stats

logger = logging.getLogger(__name__)


def password_matches_supabase(email: str, password: str) -> bool:
    settings = get_settings()
    if not settings.SUPABASE_URL or not settings.SUPABASE_ANON_KEY:
        return False
    started = time.perf_counter()
    try:
        resp = httpx.post(
            settings.SUPABASE_URL.rstrip("/") + "/auth/v1/token",
            params={"grant_type": "password"},
            headers={"apikey": settings.SUPABASE_ANON_KEY},
            json={"email": email, "password": password},
            timeout=10,
        )
    except httpx.HTTPError:
        logger.warning("Supabase: сверка пароля не удалась (сеть)", exc_info=True)
        return False
    finally:
        request_stats.add_auth((time.perf_counter() - started) * 1000)
    if resp.status_code != 200:
        return False
    try:
        got = ((resp.json() or {}).get("user") or {}).get("email") or ""
    except ValueError:
        return False
    return got.strip().lower() == email.strip().lower()
