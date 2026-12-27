"""Ключи ссылки «новый пароль»: разовые, 30 минут, в базе только отпечаток."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from app.application.auth import reset
from app.infrastructure.db.models import PasswordResetToken
from app.utils import clock

T = datetime(2026, 12, 27, 9, 0, tzinfo=timezone.utc)


@pytest.fixture()
def db(pg_like_datetimes, db_session):
    return db_session


def _at(moment):
    return patch.object(clock, "now_utc", return_value=moment)


def test_token_is_single_use_and_hashed(db):
    with _at(T):
        token = reset.create_reset_token(db, 7)
    db.commit()
    row = db.query(PasswordResetToken).one()
    assert token not in row.token_hash and len(row.token_hash) == 64
    with _at(T + timedelta(minutes=5)):
        assert reset.consume_reset_token(db, token) == 7
        assert reset.consume_reset_token(db, token) is None


def test_token_expires_after_30_minutes(db):
    with _at(T):
        token = reset.create_reset_token(db, 7)
    with _at(T + timedelta(minutes=31)):
        assert reset.consume_reset_token(db, token) is None


def test_unknown_token(db):
    assert reset.consume_reset_token(db, "nope") is None
