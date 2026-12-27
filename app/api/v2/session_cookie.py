"""Cookie сессии входа: имя и атрибуты — только здесь.

__Host-: браузер примет её только с Secure и Path=/ и без Domain — ни
поддомен, ни http-страница её не подменят. На локальном стенде и в CI по
http (AUTH_COOKIE_SECURE=false) — просто cc_session.
Max-Age — 400 дней (больше браузеры не хранят); 90 дней без использования
отсчитывает сервер (app/application/auth/sessions.py), поэтому cookie не
нужно переотправлять.
"""
from fastapi import Request, Response

from app.config import get_settings

COOKIE_MAX_AGE = 400 * 24 * 3600


def cookie_name() -> str:
    return "__Host-cc_session" if get_settings().AUTH_COOKIE_SECURE else "cc_session"


def read_token(request: Request) -> str | None:
    return request.cookies.get(cookie_name()) or None


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(cookie_name(), token, max_age=COOKIE_MAX_AGE, path="/",
                        secure=get_settings().AUTH_COOKIE_SECURE, httponly=True, samesite="lax")


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(cookie_name(), path="/", secure=get_settings().AUTH_COOKIE_SECURE,
                           httponly=True, samesite="lax")


def clear_cookie_headers() -> dict[str, str]:
    """Заголовок удаления cookie — для HTTPException (401 без живой сессии)."""
    r = Response()
    clear_session_cookie(r)
    return {"set-cookie": r.headers["set-cookie"]}
