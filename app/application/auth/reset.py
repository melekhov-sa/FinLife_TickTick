"""Разовые ключи ссылки «новый пароль»: 30 минут, один раз. В базе —
только sha256 ключа, сам ключ уходит в Telegram владельца."""
import secrets
from datetime import timedelta

from sqlalchemy.orm import Session

from app.application.auth.sessions import token_hash
from app.infrastructure.db.models import PasswordResetToken
from app.utils import clock

TTL = timedelta(minutes=30)


def create_reset_token(db: Session, account_id: int) -> str:
    now = clock.now_utc()
    token = secrets.token_urlsafe(32)
    db.add(PasswordResetToken(account_id=account_id, token_hash=token_hash(token),
                              created_at=now, expires_at=now + TTL))
    db.flush()
    return token


def consume_reset_token(db: Session, token: str) -> int | None:
    """account_id владельца ключа и отметка «использован»; None — ключ
    неизвестен, истёк или уже использован."""
    row = db.query(PasswordResetToken).filter(
        PasswordResetToken.token_hash == token_hash(token)).first()
    now = clock.now_utc()
    if row is None or row.used_at is not None or clock.as_utc(row.expires_at) <= now:
        return None
    row.used_at = now
    db.flush()
    return row.account_id
