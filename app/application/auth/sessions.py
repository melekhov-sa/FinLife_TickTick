"""Сессии входа: ключ в cookie, в базе — sha256 от него (копия базы не
даёт войти). 90 дней без использования — и сессия истекает; срок
сдвигается при использовании, но в базу пишем не чаще раза в час."""
import hashlib
import secrets
from datetime import timedelta

from sqlalchemy.orm import Session

from app.infrastructure.db.models import AuthSession
from app.utils import clock

IDLE = timedelta(days=90)
TOUCH_EVERY = timedelta(hours=1)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, account_id: int, user_agent: str | None, ip: str | None) -> str:
    """Новая сессия (flush, без commit). Заодно убирает истёкшие сессии
    этого пользователя — отдельной чистки по расписанию не нужно."""
    now = clock.now_utc()
    db.query(AuthSession).filter(
        AuthSession.account_id == account_id, AuthSession.expires_at <= now,
    ).delete(synchronize_session=False)
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(
        account_id=account_id, token_hash=token_hash(token),
        created_at=now, last_seen_at=now, expires_at=now + IDLE,
        user_agent=(user_agent or "")[:300] or None, ip=(ip or "")[:64] or None,
    ))
    db.flush()
    return token


def find_session(db: Session, token: str | None) -> AuthSession | None:
    """Живая сессия по ключу из cookie. Истёкшую удаляет; коммитит, только
    когда что-то поменял (удаление или продление срока)."""
    if not token:
        return None
    s = db.query(AuthSession).filter(AuthSession.token_hash == token_hash(token)).first()
    if s is None:
        return None
    now = clock.now_utc()
    if clock.as_utc(s.expires_at) <= now:
        db.delete(s)
        db.commit()
        return None
    if now - clock.as_utc(s.last_seen_at) >= TOUCH_EVERY:
        s.last_seen_at = now
        s.expires_at = now + IDLE
        db.commit()
    return s


def list_sessions(db: Session, account_id: int) -> list[AuthSession]:
    return (db.query(AuthSession).filter(AuthSession.account_id == account_id)
            .order_by(AuthSession.last_seen_at.desc(), AuthSession.id.desc()).all())


def delete_session(db: Session, account_id: int, session_id: int) -> bool:
    n = db.query(AuthSession).filter(
        AuthSession.id == session_id, AuthSession.account_id == account_id,
    ).delete(synchronize_session=False)
    return n > 0


def delete_session_by_token(db: Session, token: str) -> None:
    db.query(AuthSession).filter(
        AuthSession.token_hash == token_hash(token),
    ).delete(synchronize_session=False)


def delete_other_sessions(db: Session, account_id: int, keep_id: int | None) -> int:
    q = db.query(AuthSession).filter(AuthSession.account_id == account_id)
    if keep_id is not None:
        q = q.filter(AuthSession.id != keep_id)
    return q.delete(synchronize_session=False)
