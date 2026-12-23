"""Локальная проверка JWT Supabase по открытым ключам (JWKS).

Асимметричные токены (ES256/RS256 с kid) проверяются на месте — без
запроса в Supabase. Старые симметричные (HS256) и случай, когда JWKS
недоступен, — как раньше, через Supabase.
"""
import base64
import json
import time
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException

import app.api.v2.deps as deps
import app.infrastructure.supabase_client as supabase_client

SUPABASE_URL = "https://proj.supabase.co"
ISSUER = f"{SUPABASE_URL}/auth/v1"

KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())


def _settings(**over):
    base = dict(SUPABASE_URL=SUPABASE_URL, SUPABASE_ANON_KEY="anon-key",
                SUPABASE_SERVICE_ROLE_KEY="service-key")
    base.update(over)
    return SimpleNamespace(**base)


def _claims(**over):
    now = int(time.time())
    c = {"sub": "user-uuid", "email": "me@example.com", "aud": "authenticated",
         "iss": ISSUER, "role": "authenticated", "iat": now, "exp": now + 3600}
    c.update(over)
    return {k: v for k, v in c.items() if v is not None}


def _es256(claims=None, key=KEY, kid="k1"):
    headers = {"kid": kid} if kid else {}
    return jwt.encode(claims or _claims(), key, algorithm="ES256", headers=headers)


def _b64(obj) -> str:
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b"=").decode()


@pytest.fixture
def env():
    """Настройки проекта, ключ из JWKS и подставной клиент Supabase."""
    remote = MagicMock()
    remote.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(email="remote@example.com"))
    with patch.object(deps, "get_settings", return_value=_settings()), \
         patch.object(deps, "_signing_key", return_value=KEY.public_key()) as signing, \
         patch.object(deps, "get_supabase", return_value=remote) as get_sb:
        yield SimpleNamespace(remote=remote, get_supabase=get_sb, signing=signing)


def _rejected(token):
    with pytest.raises(HTTPException) as exc:
        deps._get_email_from_token_uncached(token)
    assert exc.value.status_code == 401


def test_asymmetric_token_verified_locally(env):
    assert deps._get_email_from_token_uncached(_es256()) == "me@example.com"
    env.get_supabase.assert_not_called()


def test_forged_signature_rejected(env):
    _rejected(_es256(key=OTHER_KEY))
    env.get_supabase.assert_not_called()


def test_expired_token_rejected(env):
    past = int(time.time()) - 7200
    _rejected(_es256(_claims(iat=past, exp=past + 60)))


def test_wrong_audience_rejected(env):
    _rejected(_es256(_claims(aud="anon")))


def test_wrong_issuer_rejected(env):
    _rejected(_es256(_claims(iss="https://evil.supabase.co/auth/v1")))


def test_token_without_email_rejected(env):
    _rejected(_es256(_claims(email=None)))


def test_asymmetric_token_without_kid_rejected(env):
    _rejected(_es256(kid=None))
    env.get_supabase.assert_not_called()


def test_alg_none_rejected_without_supabase(env):
    token = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64(_claims())}."
    _rejected(token)
    env.get_supabase.assert_not_called()


def test_garbage_token_rejected(env):
    _rejected("not-a-jwt")
    env.get_supabase.assert_not_called()


def test_unknown_kid_rejected(env):
    env.signing.side_effect = jwt.PyJWKClientError("Unable to find a signing key")
    _rejected(_es256(kid="rotated-away"))
    env.get_supabase.assert_not_called()


def test_hs256_token_checked_by_supabase(env):
    token = jwt.encode(_claims(), "legacy-secret-of-32-bytes-or-more!!", algorithm="HS256")
    assert deps._get_email_from_token_uncached(token) == "remote@example.com"
    env.remote.auth.get_user.assert_called_once_with(token)


def test_jwks_unreachable_falls_back_to_supabase(env):
    env.signing.side_effect = jwt.PyJWKClientConnectionError("timeout")
    token = _es256()
    assert deps._get_email_from_token_uncached(token) == "remote@example.com"
    env.remote.auth.get_user.assert_called_once_with(token)


def test_supabase_rejection_is_401(env):
    env.remote.auth.get_user.side_effect = RuntimeError("invalid JWT")
    _rejected(jwt.encode(_claims(), "legacy-secret-of-32-bytes-or-more!!", algorithm="HS256"))


# ── Ключ для запросов в Supabase ─────────────────────────────────────────
# Проверке сессии хватает публичного anon-ключа; service-role (обходит
# все правила доступа) бэкенду для этого не нужен.

def _client_key(settings) -> str:
    supabase_client.get_supabase.cache_clear()
    try:
        with patch.object(supabase_client, "get_settings", return_value=settings), \
             patch.object(supabase_client, "create_client") as create:
            supabase_client.get_supabase()
        return create.call_args.args[1]
    finally:
        supabase_client.get_supabase.cache_clear()


def test_supabase_client_uses_anon_key():
    assert _client_key(_settings()) == "anon-key"


def test_supabase_client_falls_back_to_service_key():
    assert _client_key(_settings(SUPABASE_ANON_KEY="")) == "service-key"
