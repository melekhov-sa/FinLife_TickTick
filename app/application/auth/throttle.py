"""Защита входа от подбора: блокировка почты после 5 неудач подряд и
потолок попыток с одного IP. В памяти процесса — бэкенд один uvicorn
(как app/api/v2/rate_limit.py); после рестарта счётчики обнуляются.

Почту нормализует вызывающий (strip + lower)."""
import threading
import time

FAIL_LIMIT = 5
LOCK_SECONDS = 15 * 60
IP_LIMIT = 20
IP_WINDOW = 3600

_now = time.monotonic
_lock = threading.Lock()
_fails: dict[str, int] = {}
_locked_until: dict[str, float] = {}
_ip_hits: dict[str, list[float]] = {}


def _reset_for_tests() -> None:
    with _lock:
        _fails.clear()
        _locked_until.clear()
        _ip_hits.clear()


def locked_for(email: str) -> float | None:
    """Сколько секунд почта ещё закрыта; None — не закрыта."""
    with _lock:
        until = _locked_until.get(email)
        if until is None:
            return None
        left = until - _now()
        if left <= 0:
            del _locked_until[email]
            return None
        return left


def register_failure(email: str) -> bool:
    """Учесть неверный пароль. True — эта неудача закрыла почту."""
    with _lock:
        n = _fails.get(email, 0) + 1
        if n >= FAIL_LIMIT:
            _fails.pop(email, None)
            _locked_until[email] = _now() + LOCK_SECONDS
            return True
        _fails[email] = n
        return False


def register_success(email: str) -> None:
    with _lock:
        _fails.pop(email, None)
        _locked_until.pop(email, None)


def ip_attempt(ip: str) -> float | None:
    """Попытка входа или сброса с IP. None — можно; число — сколько ждать."""
    now = _now()
    with _lock:
        recent = [t for t in _ip_hits.get(ip, []) if now - t < IP_WINDOW]
        if len(recent) >= IP_LIMIT:
            _ip_hits[ip] = recent
            return IP_WINDOW - (now - recent[0])
        recent.append(now)
        _ip_hits[ip] = recent
        if len(_ip_hits) > 5000:  # не копим адреса бесконечно
            for k in [k for k, v in _ip_hits.items() if not v or now - v[-1] >= IP_WINDOW]:
                del _ip_hits[k]
        return None
