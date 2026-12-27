"""Ручки входа /api/v2/auth/*: вход, первый вход через Supabase, блокировка,
выход, устройства, смена и сброс пароля, чужие сайты, изоляция."""
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.api.v2 import auth as auth_api
from app.application.auth.passwords import hash_password, verify_password
from app.application.auth.reset import create_reset_token
from app.infrastructure.db.models import AuthSession, User
from app.infrastructure.db.session import get_db
from app.main import app

OWNER, FRIEND, GHOST, NOPASS = 1, 2, 3, 4
OWNER_PW, FRIEND_PW = "correct horse 1", "friend pass 22"
IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
          "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1")


@pytest.fixture()
def db(pg_like_datetimes, db_session):
    db_session.add_all([
        User(id=OWNER, email="owner@example.com", is_admin=True, password_hash=hash_password(OWNER_PW)),
        User(id=FRIEND, email="friend@example.com", password_hash=hash_password(FRIEND_PW)),
        User(id=GHOST, email="ghost@example.com", is_admin=True),
        User(id=NOPASS, email="nopass@example.com"),
    ])
    db_session.commit()

    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    yield db_session
    app.dependency_overrides.clear()


def _client() -> TestClient:
    return TestClient(app, base_url="https://testserver", headers={"User-Agent": IPHONE})


@pytest.fixture()
def no_notices():
    with patch.object(auth_api, "security_notice", return_value=None) as notice:
        yield notice


def _login(c: TestClient, email="owner@example.com", password=OWNER_PW, **kw):
    return c.post("/api/v2/auth/login", json={"email": email, "password": password}, **kw)


def _logged_in(email="owner@example.com", password=OWNER_PW) -> TestClient:
    c = _client()
    assert _login(c, email, password).status_code == 200
    return c


# ── вход ────────────────────────────────────────────────────────────────


def test_login_sets_session_cookie(db, no_notices):
    c = _client()
    r = _login(c)
    assert r.status_code == 200 and r.json() == {"email": "owner@example.com"}
    cookie = r.headers["set-cookie"]
    assert cookie.startswith("__Host-cc_session=")
    for part in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert part in cookie
    assert c.get("/api/v2/me").json()["email"] == "owner@example.com"


def test_email_is_trimmed_and_case_insensitive(db, no_notices):
    assert _login(_client(), email="  Owner@Example.COM ").status_code == 200


def test_wrong_password_and_unknown_email_look_the_same(db, no_notices):
    wrong = _login(_client(), password="nope nope")
    unknown = _login(_client(), email="stranger@example.com")
    assert wrong.status_code == unknown.status_code == 400
    assert wrong.json() == unknown.json() == {"detail": "Неверная почта или пароль"}
    assert db.query(User).filter(User.email == "stranger@example.com").count() == 0


def test_user_without_password_cannot_log_in(db, no_notices):
    with patch.object(auth_api, "password_matches_supabase") as supa:
        assert _login(_client(), email="nopass@example.com", password="whatever1").status_code == 400
    supa.assert_not_called()


def test_first_admin_login_checks_supabase_once(db, no_notices):
    with patch.object(auth_api, "password_matches_supabase", return_value=True) as supa:
        assert _login(_client(), email="ghost@example.com", password="old supabase pw").status_code == 200
    supa.assert_called_once_with("ghost@example.com", "old supabase pw")
    db.expire_all()
    assert verify_password(db.get(User, GHOST).password_hash, "old supabase pw")
    with patch.object(auth_api, "password_matches_supabase", return_value=False) as supa:
        assert _login(_client(), email="ghost@example.com", password="old supabase pw").status_code == 200
    supa.assert_not_called()


def test_supabase_mismatch_keeps_door_closed(db, no_notices):
    with patch.object(auth_api, "password_matches_supabase", return_value=False):
        assert _login(_client(), email="ghost@example.com", password="guess guess").status_code == 400
    db.expire_all()
    assert db.get(User, GHOST).password_hash is None


def test_five_failures_lock_the_account(db):
    sender = MagicMock()
    with patch.object(auth_api, "security_notice", return_value=sender) as notice:
        for _ in range(5):
            assert _login(_client(), password="wrong wrong").status_code == 400
        r = _login(_client())
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0
    texts = [call.args[2] for call in notice.call_args_list]
    assert any("заблокирован" in t for t in texts)
    sender.assert_called()


def test_ip_limit(db, no_notices):
    for i in range(20):
        assert _login(_client(), email=f"x{i}@example.com").status_code == 400
    assert _login(_client()).status_code == 429


def test_successful_login_notifies(db):
    sender = MagicMock()
    with patch.object(auth_api, "security_notice", return_value=sender) as notice:
        assert _login(_client()).status_code == 200
    user_id, text = notice.call_args.args[1], notice.call_args.args[2]
    assert user_id == OWNER and "Новый вход" in text and "iPhone · Safari" in text
    sender.assert_called_once()


def test_login_from_foreign_site_is_refused(db, no_notices):
    r = _login(_client(), headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403


# ── выход и устройства ──────────────────────────────────────────────────


def test_logout_kills_session_and_cookie(db, no_notices):
    c = _logged_in()
    r = c.post("/api/v2/auth/logout")
    assert r.status_code == 200 and "Max-Age=0" in r.headers["set-cookie"]
    assert c.get("/api/v2/me").status_code == 401
    assert db.query(AuthSession).count() == 0


def test_logout_without_session_is_fine(db):
    assert _client().post("/api/v2/auth/logout").status_code == 200


def test_sessions_list_and_revoke(db, no_notices):
    first, second = _logged_in(), _logged_in()
    friend = _logged_in("friend@example.com", FRIEND_PW)
    items = first.get("/api/v2/auth/sessions").json()
    assert len(items) == 2
    assert sum(i["current"] for i in items) == 1
    assert {i["device"] for i in items} == {"iPhone · Safari"}
    other = next(i for i in items if not i["current"])
    friend_id = friend.get("/api/v2/auth/sessions").json()[0]["id"]

    assert first.delete(f"/api/v2/auth/sessions/{friend_id}").status_code == 404
    assert friend.get("/api/v2/me").status_code == 200
    assert first.delete(f"/api/v2/auth/sessions/{other['id']}").status_code == 200
    assert second.get("/api/v2/me").status_code == 401
    assert first.get("/api/v2/me").status_code == 200


def test_revoke_others(db, no_notices):
    first, second = _logged_in(), _logged_in()
    assert first.post("/api/v2/auth/sessions/revoke-others").json() == {"revoked": 1}
    assert first.get("/api/v2/me").status_code == 200
    assert second.get("/api/v2/me").status_code == 401


# ── пароль ──────────────────────────────────────────────────────────────


def test_change_password(db, no_notices):
    c, other = _logged_in(), _logged_in()
    url = "/api/v2/auth/password"
    bad = c.post(url, json={"current_password": "nope nope", "new_password": "new password 9"})
    assert bad.status_code == 400 and bad.json()["detail"] == "Неверный текущий пароль"
    short = c.post(url, json={"current_password": OWNER_PW, "new_password": "1234567"})
    assert short.status_code == 400
    assert c.post(url, json={"current_password": OWNER_PW, "new_password": "new password 9"}).status_code == 200
    assert other.get("/api/v2/me").status_code == 401
    assert c.get("/api/v2/me").status_code == 200
    assert _login(_client()).status_code == 400
    assert _login(_client(), password="new password 9").status_code == 200


def test_change_password_needs_session(db):
    r = _client().post("/api/v2/auth/password",
                       json={"current_password": OWNER_PW, "new_password": "new password 9"})
    assert r.status_code == 401


def test_reset_password_link(db, no_notices):
    c = _logged_in()
    token = create_reset_token(db, OWNER)
    db.commit()
    url = "/api/v2/auth/reset"
    assert _client().post(url, json={"token": token, "new_password": "short"}).status_code == 400
    # короткий пароль ссылку не сжёг
    assert _client().post(url, json={"token": token, "new_password": "brand new pw"}).status_code == 200
    assert c.get("/api/v2/me").status_code == 401
    assert _login(_client(), password="brand new pw").status_code == 200
    again = _client().post(url, json={"token": token, "new_password": "brand new pw 2"})
    assert again.status_code == 400
    assert again.json()["detail"] == "Ссылка недействительна или устарела — запросите новую"


# ── изоляция ────────────────────────────────────────────────────────────


def test_each_session_sees_its_own_user(db, no_notices):
    owner, friend = _logged_in(), _logged_in("friend@example.com", FRIEND_PW)
    assert owner.get("/api/v2/me").json()["id"] == OWNER
    assert friend.get("/api/v2/me").json()["id"] == FRIEND
