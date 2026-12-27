"""Вход, выход, устройства, смена и сброс пароля (/api/v2/auth/*).

Свой вход вместо Supabase (27.12): пароль — argon2id в users.password_hash,
сессия — ключ в HttpOnly-cookie, в auth_sessions — его отпечаток.
Ошибки входа — 400/403/429, не 401: 401 у фронта значит «сессии нет» и
уводит на /login.
"""
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.v2.deps import check_same_origin, get_auth_session
from app.api.v2.rate_limit import client_ip, limit
from app.api.v2.session_cookie import clear_session_cookie, read_token, set_session_cookie
from app.application.auth import throttle
from app.application.auth.devices import device_label
from app.application.auth.notices import security_notice
from app.application.auth.passwords import MIN_LENGTH, hash_password, needs_rehash, verify_password
from app.application.auth.reset import consume_reset_token
from app.application.auth.sessions import (
    create_session, delete_other_sessions, delete_session, delete_session_by_token, list_sessions,
)
from app.application.auth.supabase_check import password_matches_supabase
from app.infrastructure.db.models import AuthSession, User
from app.infrastructure.db.session import get_db
from app.utils import clock

router = APIRouter(tags=["auth"])

_BAD_LOGIN = "Неверная почта или пароль"


class AuthLoginIn(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=200)


class AuthLoginOut(BaseModel):
    email: str


class AuthOkOut(BaseModel):
    ok: bool = True


class AuthSessionOut(BaseModel):
    id: int
    device: str
    ip: str | None
    created_at: datetime
    last_seen_at: datetime
    current: bool


class AuthRevokedOut(BaseModel):
    revoked: int


class AuthPasswordIn(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(max_length=200)


class AuthResetIn(BaseModel):
    token: str = Field(max_length=200)
    new_password: str = Field(max_length=200)


def _too_many(wait: float) -> HTTPException:
    return HTTPException(status_code=429, detail="Слишком много попыток — подождите и попробуйте снова",
                         headers={"Retry-After": str(max(1, int(wait) + 1))})


def _check_new_password(password: str) -> None:
    if len(password) < MIN_LENGTH:
        raise HTTPException(status_code=400, detail=f"Новый пароль — не короче {MIN_LENGTH} символов")


def _notify(background: BackgroundTasks, db: Session, user_id: int, text: str) -> None:
    send = security_notice(db, user_id, text)
    if send is not None:
        background.add_task(send)


@router.post("/auth/login", response_model=AuthLoginOut)
def login(body: AuthLoginIn, request: Request, response: Response,
          background: BackgroundTasks, db: Session = Depends(get_db)):
    check_same_origin(request)
    ip = client_ip(request)
    wait = throttle.ip_attempt(ip)
    if wait is not None:
        raise _too_many(wait)
    email = body.email.strip().lower()
    wait = throttle.locked_for(email)
    if wait is not None:
        raise _too_many(wait)

    user = db.query(User).filter(func.lower(User.email) == email).first()
    ok = verify_password(user.password_hash if user else None, body.password)
    if (not ok and user is not None and not user.password_hash and user.is_admin
            and password_matches_supabase(email, body.password)):
        # Первый вход владельца после перехода: пароль тот же, что был в
        # Supabase; дальше сверяемся только со своим отпечатком.
        user.password_hash = hash_password(body.password)
        ok = True
    if not ok:
        if throttle.register_failure(email) and user is not None:
            _notify(background, db, user.id,
                    f"Вход в Centricore заблокирован на 15 минут: {throttle.FAIL_LIMIT} "
                    f"неверных паролей подряд. IP {ip}")
        # Ответ, а не HTTPException: у исключения фоновые задачи не
        # запускаются, и сообщение о блокировке не ушло бы.
        return JSONResponse(status_code=400, content={"detail": _BAD_LOGIN}, background=background)

    throttle.register_success(email)
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    agent = request.headers.get("user-agent")
    token = create_session(db, user.id, agent, ip)
    db.commit()
    set_session_cookie(response, token)
    _notify(background, db, user.id,
            f"Новый вход в Centricore: {device_label(agent)}, IP {ip}, {clock.now_local():%d.%m %H:%M}")
    return AuthLoginOut(email=user.email)


@router.post("/auth/logout", response_model=AuthOkOut)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    check_same_origin(request)
    token = read_token(request)
    if token:
        delete_session_by_token(db, token)
        db.commit()
    clear_session_cookie(response)
    return AuthOkOut()


@router.get("/auth/sessions", response_model=list[AuthSessionOut])
def sessions(current: AuthSession = Depends(get_auth_session), db: Session = Depends(get_db)):
    return [
        AuthSessionOut(id=s.id, device=device_label(s.user_agent), ip=s.ip,
                       created_at=clock.as_utc(s.created_at), last_seen_at=clock.as_utc(s.last_seen_at),
                       current=s.id == current.id)
        for s in list_sessions(db, current.account_id)
    ]


@router.delete("/auth/sessions/{session_id}", response_model=AuthOkOut)
def revoke_session(session_id: int, current: AuthSession = Depends(get_auth_session),
                   db: Session = Depends(get_db)):
    if not delete_session(db, current.account_id, session_id):
        raise HTTPException(status_code=404, detail="Сеанс не найден")
    db.commit()
    return AuthOkOut()


@router.post("/auth/sessions/revoke-others", response_model=AuthRevokedOut)
def revoke_others(current: AuthSession = Depends(get_auth_session), db: Session = Depends(get_db)):
    n = delete_other_sessions(db, current.account_id, keep_id=current.id)
    db.commit()
    return AuthRevokedOut(revoked=n)


@router.post("/auth/password", response_model=AuthOkOut,
             dependencies=[Depends(limit("auth-password", 10, 3600))])
def change_password(body: AuthPasswordIn, current: AuthSession = Depends(get_auth_session),
                    db: Session = Depends(get_db)):
    user = db.get(User, current.account_id)
    if user is None or not verify_password(user.password_hash, body.current_password):
        raise HTTPException(status_code=400, detail="Неверный текущий пароль")
    _check_new_password(body.new_password)
    user.password_hash = hash_password(body.new_password)
    delete_other_sessions(db, user.id, keep_id=current.id)
    db.commit()
    return AuthOkOut()


@router.post("/auth/reset", response_model=AuthOkOut)
def reset_password(body: AuthResetIn, request: Request, db: Session = Depends(get_db)):
    check_same_origin(request)
    wait = throttle.ip_attempt(client_ip(request))
    if wait is not None:
        raise _too_many(wait)
    _check_new_password(body.new_password)  # до ключа: короткий пароль не сжигает ссылку
    account_id = consume_reset_token(db, body.token)
    user = db.get(User, account_id) if account_id is not None else None
    if user is None:
        raise HTTPException(status_code=400, detail="Ссылка недействительна или устарела — запросите новую")
    user.password_hash = hash_password(body.new_password)
    delete_other_sessions(db, user.id, keep_id=None)
    db.commit()
    throttle.register_success(user.email.strip().lower())
    return AuthOkOut()
