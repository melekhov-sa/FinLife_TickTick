"""Защита от подбора: 5 неудач подряд — почта закрыта на 15 минут; с
одного IP — не больше 20 попыток в час."""
from unittest.mock import patch

from app.application.auth import throttle

E = "owner@example.com"


def _at(seconds: float):
    return patch.object(throttle, "_now", return_value=seconds)


def test_fifth_failure_locks_for_15_minutes():
    with _at(1000.0):
        assert [throttle.register_failure(E) for _ in range(4)] == [False] * 4
        assert throttle.locked_for(E) is None
        assert throttle.register_failure(E) is True
        assert throttle.locked_for(E) == 900
    with _at(1000.0 + 899):
        assert throttle.locked_for(E) == 1
    with _at(1000.0 + 901):
        assert throttle.locked_for(E) is None
        # счётчик начинается заново
        assert throttle.register_failure(E) is False


def test_success_resets_the_streak():
    with _at(0.0):
        for _ in range(4):
            throttle.register_failure(E)
        throttle.register_success(E)
        for _ in range(4):
            throttle.register_failure(E)
        assert throttle.locked_for(E) is None


def test_lock_is_per_email():
    with _at(0.0):
        for _ in range(5):
            throttle.register_failure(E)
        assert throttle.locked_for("other@example.com") is None


def test_ip_limit_20_per_hour():
    with _at(0.0):
        assert all(throttle.ip_attempt("9.9.9.9") is None for _ in range(20))
        assert throttle.ip_attempt("9.9.9.9") == 3600
        assert throttle.ip_attempt("8.8.8.8") is None
    with _at(3601.0):
        assert throttle.ip_attempt("9.9.9.9") is None
