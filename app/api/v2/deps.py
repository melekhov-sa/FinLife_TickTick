"""Общие зависимости ручек v2: кто пришёл.

Вход — свой (app/application/auth, с 27.12 вместо Supabase): в cookie ключ
сессии, в базе — его отпечаток. Проверка — один запрос к своей базе, без
внешних сервисов, поэтому не зависает ни с VPN, ни без сети до supabase.co.
"""
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.v2.session_cookie import clear_cookie_headers, read_token
from app.application.auth.sessions import find_session
from app.config import get_settings
from app.infrastructure.db.models import AuthSession, User
from app.infrastructure.db.session import get_db

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def check_same_origin(request: Request) -> None:
    """Изменяющий запрос — только со страницы самого приложения.

    SameSite=Lax не спасает от поддоменов centricore.ru (для браузера это
    «тот же сайт», а на них живут сторонние сервисы). Источник браузер
    сообщает в Sec-Fetch-Site (Safari 16.4+), старые браузеры — в Origin.
    Нет обоих — запрос не из браузера, и чужой cookie у него нет."""
    if request.method not in _UNSAFE_METHODS:
        return
    site = request.headers.get("sec-fetch-site")
    if site is not None:
        if site == "same-origin":
            return
    else:
        origin = request.headers.get("origin")
        if origin is None or origin.rstrip("/") == get_settings().APP_URL.rstrip("/"):
            return
    raise HTTPException(status_code=403, detail="Запрос с чужого сайта")


def get_auth_session(request: Request, db: Session = Depends(get_db)) -> AuthSession:
    check_same_origin(request)
    token = read_token(request)
    session = find_session(db, token)
    if session is None:
        # Недействительную cookie стираем: иначе proxy.ts считал бы, что
        # вход есть, и /login отправлял бы обратно в приложение.
        raise HTTPException(status_code=401, detail="Нужно войти",
                            headers=clear_cookie_headers() if token else None)
    return session


def get_user_id(request: Request, db: Session = Depends(get_db)) -> int:
    """id пользователя текущей сессии (401 — сессии нет)."""
    return get_auth_session(request, db).account_id


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = db.get(User, get_auth_session(request, db).account_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Нужно войти", headers=clear_cookie_headers())
    return user
