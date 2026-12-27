"""Сессии входа: ключ в cookie, в базе только отпечаток; 90 дней без
использования; продление не чаще раза в час; удаление только своих."""
import hashlib
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from app.application.auth import sessions
from app.infrastructure.db.models import AuthSession
from app.utils import clock

T = datetime(2026, 12, 27, 9, 0, tzinfo=timezone.utc)
A, B = 1, 2


@pytest.fixture()
def db(pg_like_datetimes, db_session):
    return db_session


def _at(moment):
    return patch.object(clock, "now_utc", return_value=moment)


def _new(db, account_id=A, ua="UA", ip="1.2.3.4", at=T) -> str:
    with _at(at):
        token = sessions.create_session(db, account_id, ua, ip)
    db.commit()
    return token


def _row(db, token) -> AuthSession | None:
    return db.query(AuthSession).filter(
        AuthSession.token_hash == hashlib.sha256(token.encode()).hexdigest()).first()


def test_create_stores_only_hash(db):
    token = _new(db, ua="x" * 500)
    assert len(token) >= 40
    row = _row(db, token)
    assert row is not None and row.account_id == A
    assert token not in row.token_hash
    assert clock.as_utc(row.expires_at) == T + timedelta(days=90)
    assert len(row.user_agent) == 300 and row.ip == "1.2.3.4"


def test_unknown_or_missing_token_is_none(db):
    _new(db)
    with _at(T):
        assert sessions.find_session(db, None) is None
        assert sessions.find_session(db, "") is None
        assert sessions.find_session(db, "nope") is None


def test_expired_session_is_removed(db):
    token = _new(db)
    with _at(T + timedelta(days=91)):
        assert sessions.find_session(db, token) is None
    assert _row(db, token) is None


def test_touch_at_most_hourly(db):
    token = _new(db)
    with _at(T + timedelta(minutes=30)):
        s = sessions.find_session(db, token)
    assert clock.as_utc(s.last_seen_at) == T
    later = T + timedelta(hours=2)
    with _at(later):
        s = sessions.find_session(db, token)
    assert clock.as_utc(s.last_seen_at) == later
    assert clock.as_utc(s.expires_at) == later + timedelta(days=90)


def test_use_keeps_session_alive_past_90_days_from_login(db):
    token = _new(db)
    with _at(T + timedelta(days=60)):
        assert sessions.find_session(db, token) is not None
    with _at(T + timedelta(days=120)):
        assert sessions.find_session(db, token) is not None


def test_create_sweeps_own_expired_sessions_only(db):
    old_mine = _new(db, A)
    old_other = _new(db, B)
    _new(db, A, at=T + timedelta(days=100))
    assert _row(db, old_mine) is None
    assert _row(db, old_other) is not None


def test_list_only_own_freshest_first(db):
    first = _new(db, A)
    second = _new(db, A, at=T + timedelta(hours=3))
    _new(db, B)
    ids = [s.id for s in sessions.list_sessions(db, A)]
    assert ids == [_row(db, second).id, _row(db, first).id]


def test_delete_only_own(db):
    mine = _new(db, A)
    other = _new(db, B)
    assert sessions.delete_session(db, A, _row(db, other).id) is False
    assert _row(db, other) is not None
    assert sessions.delete_session(db, A, _row(db, mine).id) is True
    assert _row(db, mine) is None


def test_delete_by_token(db):
    token = _new(db)
    sessions.delete_session_by_token(db, token)
    assert _row(db, token) is None


def test_delete_others_keeps_current(db):
    keep = _new(db, A)
    _new(db, A)
    _new(db, A)
    other = _new(db, B)
    assert sessions.delete_other_sessions(db, A, keep_id=_row(db, keep).id) == 2
    assert [s.id for s in sessions.list_sessions(db, A)] == [_row(db, keep).id]
    assert _row(db, other) is not None
    assert sessions.delete_other_sessions(db, A, keep_id=None) == 1
    assert sessions.list_sessions(db, A) == []
