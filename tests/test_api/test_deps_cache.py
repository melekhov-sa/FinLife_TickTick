"""Tests for JWT token TTL cache in deps.py."""
import base64
import hashlib
import json
import threading
import time
from unittest.mock import patch

import pytest
from fastapi import HTTPException

import app.api.v2.deps as deps_module


def test_cache_hit_calls_uncached_only_once():
    deps_module._TOKEN_CACHE.clear()
    token = "fake-header.fake-payload.fake-sig"
    with patch.object(deps_module, "_get_email_from_token_uncached", return_value="user@example.com") as mock_fn:
        result1 = deps_module._get_email_from_token(token)
        result2 = deps_module._get_email_from_token(token)
    assert result1 == "user@example.com"
    assert result2 == "user@example.com"
    mock_fn.assert_called_once()


def test_cache_expiry_re_hits_uncached():
    deps_module._TOKEN_CACHE.clear()
    token = "fake-header.fake-payload.fake-sig"
    key = hashlib.sha256(token.encode()).hexdigest()
    # Manually set an already-expired cache entry
    deps_module._TOKEN_CACHE[key] = ("old@example.com", time.time() - 1)

    with patch.object(deps_module, "_get_email_from_token_uncached", return_value="new@example.com") as mock_fn:
        result = deps_module._get_email_from_token(token)

    assert result == "new@example.com"
    mock_fn.assert_called_once()


# ── Сколько живёт проверка и сколько раз зовём Supabase ─────────────────
# Пока в Supabase старый симметричный ключ (HS256), токен проверяет сам
# Supabase — сетевой запрос. Раньше результат жил 5 минут: после короткого
# простоя каждый экран снова ждал Supabase, а запросы, ушедшие при открытии
# главной разом, ходили туда каждый сам по себе.

def _token_with_exp(exp: float) -> str:
    def part(obj):
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")
    return f"{part({'alg': 'HS256', 'typ': 'JWT'})}.{part({'exp': int(exp), 'sub': 'x'})}.sig"


def test_check_lives_until_token_expiry():
    """Токен на 50 минут: через 10 минут простоя Supabase не спрашиваем."""
    deps_module._TOKEN_CACHE.clear()
    now = time.time()
    token = _token_with_exp(now + 50 * 60)
    with patch.object(deps_module, "_get_email_from_token_uncached", return_value="u@example.com") as mock_fn:
        deps_module._get_email_from_token(token)
        with patch.object(deps_module.time, "time", return_value=now + 10 * 60):
            assert deps_module._get_email_from_token(token) == "u@example.com"
    mock_fn.assert_called_once()


def test_check_is_capped_at_one_hour():
    deps_module._TOKEN_CACHE.clear()
    now = time.time()
    token = _token_with_exp(now + 3 * 3600)
    with patch.object(deps_module, "_get_email_from_token_uncached", return_value="u@example.com"):
        deps_module._get_email_from_token(token)
    key = hashlib.sha256(token.encode()).hexdigest()
    assert deps_module._TOKEN_CACHE[key][1] <= now + 3600 + 1


def test_parallel_requests_ask_supabase_once():
    """Главная при открытии шлёт несколько запросов разом — проверка одна."""
    deps_module._TOKEN_CACHE.clear()
    token = _token_with_exp(time.time() + 3600)
    calls = []

    def slow_check(_token):
        calls.append(1)
        time.sleep(0.2)
        return "u@example.com"

    results = []
    with patch.object(deps_module, "_get_email_from_token_uncached", side_effect=slow_check):
        threads = [threading.Thread(target=lambda: results.append(deps_module._get_email_from_token(token)))
                   for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    assert results == ["u@example.com"] * 6
    assert len(calls) == 1


def test_rejected_token_is_not_remembered():
    deps_module._TOKEN_CACHE.clear()
    token = _token_with_exp(time.time() + 3600)
    with patch.object(deps_module, "_get_email_from_token_uncached",
                      side_effect=HTTPException(status_code=401)) as mock_fn:
        for _ in range(2):
            with pytest.raises(HTTPException):
                deps_module._get_email_from_token(token)
    assert mock_fn.call_count == 2
    assert not deps_module._TOKEN_CACHE
