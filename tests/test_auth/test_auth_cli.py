"""Команды входа для сервера: задать пароль и разовая ссылка сброса."""
import io
import re
from unittest.mock import MagicMock, patch

import pytest

from app import auth_cli
from app.application.auth.passwords import verify_password
from app.application.auth.reset import consume_reset_token
from app.infrastructure.db.models import User


@pytest.fixture()
def db(pg_like_datetimes, db_session, monkeypatch):
    monkeypatch.setattr(db_session, "close", lambda: None)  # сессия теста, её закрывает фикстура
    monkeypatch.delenv("NEW_PASSWORD", raising=False)
    db_session.add(User(id=1, email="owner@example.com", is_admin=True))
    db_session.commit()
    return db_session


def _run(db, *argv, stdin=""):
    out = io.StringIO()
    code = auth_cli.main(list(argv), session_factory=lambda: db, stdin=io.StringIO(stdin), out=out)
    return code, out.getvalue()


def test_set_password_from_stdin(db):
    code, out = _run(db, "set-password", "--email", "Owner@Example.com", stdin="long enough pw\n")
    assert code == 0 and "Пароль задан" in out
    db.expire_all()
    assert verify_password(db.get(User, 1).password_hash, "long enough pw")


def test_set_password_from_env(db, monkeypatch):
    monkeypatch.setenv("NEW_PASSWORD", "from env var 1")
    assert _run(db, "set-password", "--email", "owner@example.com")[0] == 0
    db.expire_all()
    assert verify_password(db.get(User, 1).password_hash, "from env var 1")


def test_short_password_refused(db):
    code, out = _run(db, "set-password", "--email", "owner@example.com", stdin="short\n")
    assert code == 2 and "не короче 8" in out


def test_unknown_user_needs_create(db):
    assert _run(db, "set-password", "--email", "new@example.com", stdin="long enough pw\n")[0] == 1
    assert _run(db, "set-password", "--email", "new@example.com", "--create", stdin="long enough pw\n")[0] == 0
    assert db.query(User).filter(User.email == "new@example.com").count() == 1


def test_reset_link_without_telegram(db):
    code, out = _run(db, "reset-link")
    assert code == 0 and "Telegram не привязан" in out
    token = re.search(r"/reset-password#t=([\w-]+)", out).group(1)
    assert consume_reset_token(db, token) == 1


def test_reset_link_goes_to_telegram(db):
    sender = MagicMock()
    with patch.object(auth_cli, "security_notice", return_value=sender) as notice:
        code, out = _run(db, "reset-link", "--email", "owner@example.com")
    assert code == 0 and "Отправлено в Telegram" in out
    assert "/reset-password#t=" in notice.call_args.args[2]
    sender.assert_called_once()


def test_reset_link_needs_email_when_admins_are_many(db):
    db.add(User(id=2, email="second@example.com", is_admin=True))
    db.commit()
    code, out = _run(db, "reset-link")
    assert code == 1 and "--email" in out
