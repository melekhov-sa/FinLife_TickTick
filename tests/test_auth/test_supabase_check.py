"""Разовая сверка пароля с Supabase при первом входе владельца."""
from unittest.mock import patch

import httpx
import pytest

from app.application.auth import supabase_check
from app.config import get_settings

URL = "https://proj.supabase.co"


def _settings(url=URL, key="anon"):
    return get_settings().model_copy(update={"SUPABASE_URL": url, "SUPABASE_ANON_KEY": key})


@pytest.fixture()
def configured():
    with patch.object(supabase_check, "get_settings", return_value=_settings()):
        yield


def _resp(status, payload=None, text=None):
    req = httpx.Request("POST", URL + "/auth/v1/token")
    if text is not None:
        return httpx.Response(status, text=text, request=req)
    return httpx.Response(status, json=payload, request=req)


def test_match(configured):
    with patch.object(supabase_check.httpx, "post",
                      return_value=_resp(200, {"user": {"email": "Owner@Example.com"}})) as post:
        assert supabase_check.password_matches_supabase("owner@example.com", "pw") is True
    args, kwargs = post.call_args
    assert args[0] == URL + "/auth/v1/token"
    assert kwargs["params"] == {"grant_type": "password"}
    assert kwargs["headers"] == {"apikey": "anon"}
    assert kwargs["json"] == {"email": "owner@example.com", "password": "pw"}
    assert kwargs["timeout"] == 10


@pytest.mark.parametrize("resp", [
    _resp(400, {"error": "invalid_grant"}),
    _resp(200, {"user": {"email": "someone@else.com"}}),
    _resp(200, text="<html>не JSON</html>"),
    _resp(200, {}),
])
def test_no_match(configured, resp):
    with patch.object(supabase_check.httpx, "post", return_value=resp):
        assert supabase_check.password_matches_supabase("owner@example.com", "pw") is False


def test_network_error_is_no_match(configured):
    with patch.object(supabase_check.httpx, "post", side_effect=httpx.ConnectError("down")):
        assert supabase_check.password_matches_supabase("owner@example.com", "pw") is False


def test_not_configured_makes_no_request():
    with patch.object(supabase_check, "get_settings", return_value=_settings(url="")), \
         patch.object(supabase_check.httpx, "post") as post:
        assert supabase_check.password_matches_supabase("owner@example.com", "pw") is False
    post.assert_not_called()
