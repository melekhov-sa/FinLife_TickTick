"""Кто пришёл: сессия из cookie, недействительная cookie стирается,
изменяющие запросы — только со своего сайта."""
from unittest.mock import patch

import pytest
from fastapi import Depends, FastAPI, Response
from fastapi.testclient import TestClient

from app.api.v2 import session_cookie
from app.api.v2.deps import get_current_user, get_user_id
from app.api.v2.session_cookie import cookie_name, set_session_cookie
from app.application.auth.sessions import create_session
from app.config import get_settings
from app.infrastructure.db.models import User
from app.infrastructure.db.session import get_db


@pytest.fixture()
def client(pg_like_datetimes, db_session):
    mini = FastAPI()

    @mini.get("/who")
    def who_get(uid: int = Depends(get_user_id)):
        return {"id": uid}

    @mini.post("/who")
    def who_post(uid: int = Depends(get_user_id)):
        return {"id": uid}

    @mini.get("/user")
    def user(u: User = Depends(get_current_user)):
        return {"email": u.email}

    def override_db():
        yield db_session

    mini.dependency_overrides[get_db] = override_db
    db_session.add_all([User(id=1, email="a@example.com"), User(id=2, email="b@example.com")])
    db_session.commit()
    return TestClient(mini, base_url="https://testserver")


def _session(db, uid: int) -> dict[str, str]:
    token = create_session(db, uid, "pytest", "127.0.0.1")
    db.commit()
    return {"Cookie": f"{cookie_name()}={token}"}


def test_no_cookie_is_401_without_clearing(client):
    r = client.get("/who")
    assert r.status_code == 401
    assert "set-cookie" not in r.headers


def test_unknown_cookie_is_401_and_cleared(client):
    r = client.get("/who", headers={"Cookie": f"{cookie_name()}=forged"})
    assert r.status_code == 401
    cleared = r.headers["set-cookie"]
    assert cleared.startswith(f"{cookie_name()}=") and "Max-Age=0" in cleared


def test_live_session_identifies_its_user(client, db_session):
    assert client.get("/who", headers=_session(db_session, 1)).json() == {"id": 1}
    assert client.get("/who", headers=_session(db_session, 2)).json() == {"id": 2}
    assert client.get("/user", headers=_session(db_session, 2)).json() == {"email": "b@example.com"}


@pytest.mark.parametrize("headers, code", [
    ({"Sec-Fetch-Site": "cross-site"}, 403),
    ({"Sec-Fetch-Site": "same-site"}, 403),   # поддомен — тоже чужой
    ({"Sec-Fetch-Site": "same-origin"}, 200),
    ({"Origin": "https://evil.example"}, 403),
    ({"Origin": "https://centricore.ru"}, 200),
    ({}, 200),                                 # не браузер: чужой cookie у него нет
])
def test_unsafe_methods_only_from_own_site(client, db_session, headers, code):
    r = client.post("/who", headers={**_session(db_session, 1), **headers})
    assert r.status_code == code
    if code == 403:
        assert r.json()["detail"] == "Запрос с чужого сайта"


def test_safe_methods_are_not_origin_checked(client, db_session):
    r = client.get("/who", headers={**_session(db_session, 1), "Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 200


def test_cookie_name_depends_on_secure_flag():
    assert cookie_name() == "__Host-cc_session"
    insecure = get_settings().model_copy(update={"AUTH_COOKIE_SECURE": False})
    with patch.object(session_cookie, "get_settings", return_value=insecure):
        assert cookie_name() == "cc_session"


def test_session_cookie_attributes():
    r = Response()
    set_session_cookie(r, "tok")
    header = r.headers["set-cookie"]
    assert header.startswith("__Host-cc_session=tok;")
    for part in ("HttpOnly", "Secure", "SameSite=lax", "Path=/", "Max-Age=34560000"):
        assert part in header
    assert "Domain" not in header
