"""
Shared dependencies for v2 API routes.
Auth via Supabase JWT (Bearer token in Authorization header).
"""
import time
import hashlib
import threading
import base64
import json

import jwt
from fastapi import HTTPException, Request, Depends
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.infrastructure.db.models import User
from app.infrastructure.supabase_client import get_supabase
from app.infrastructure.db.session import get_db
from app.infrastructure import request_stats

_TOKEN_CACHE: dict[str, tuple[str, float]] = {}  # sha256(token) -> (email, expires_at)
_CACHE_LOCK = threading.Lock()
# Проверка симметричного токена (HS256) — сетевой запрос в Supabase. Результат
# помним до конца срока самого JWT (не дольше часа). Раньше — 5 минут, и после
# короткого простоя каждый экран снова ждал Supabase. Цена та же, что у
# локальной проверки асимметричных токенов (_email_from_signed_token): выход
# на другом устройстве срабатывает, когда истечёт срок токена.
_CACHE_TTL_SEC = 300      # если в токене нет срока
_CACHE_MAX_SEC = 3600
# Проверки, которые идут прямо сейчас: остальные запросы с тем же токеном
# ждут их результата, а не идут в Supabase сами (главная при открытии шлёт
# несколько запросов разом).
_INFLIGHT: dict[str, threading.Event] = {}
_INFLIGHT_WAIT_SEC = 10


def _decode_jwt_exp(token: str) -> float | None:
    """Read JWT exp claim without verifying signature. None on any error."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        payload = parts[1] + "=" * (-len(parts[1]) % 4)  # pad for urlsafe_b64
        data = json.loads(base64.urlsafe_b64decode(payload))
        exp = data.get("exp")
        return float(exp) if exp is not None else None
    except Exception:
        return None


def _cache_sweep_expired():
    now = time.time()
    expired = [k for k, (_email, exp) in _TOKEN_CACHE.items() if exp < now]
    for k in expired:
        _TOKEN_CACHE.pop(k, None)


def _get_token(request: Request) -> str:
    """Extract Bearer token from Authorization header."""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    return auth[7:]


def _invalid_token() -> HTTPException:
    return HTTPException(status_code=401, detail="Invalid or expired token")


# ── Локальная проверка по открытым ключам Supabase (JWKS) ───────────────
# Если в Supabase включены асимметричные ключи подписи (JWT Signing Keys),
# токен подписан ES256/RS256 и проверяется здесь же: подпись, срок, аудитория,
# издатель. Без запроса в Supabase — быстрее и не зависит от его доступности.
# Старые симметричные токены (HS256) локально проверить нечем — их, как и
# раньше, проверяет Supabase. Цена локальной проверки: выход на другом
# устройстве действует, когда истечёт срок токена (по умолчанию час).
_ASYMMETRIC_ALGS = ("ES256", "RS256")
_JWKS_CLIENT: jwt.PyJWKClient | None = None
_JWKS_LOCK = threading.Lock()


def _signing_key(token: str):
    """Открытый ключ из JWKS проекта под kid токена. Ключи кэшируются;
    незнакомый kid (ротация) — PyJWKClient сам перечитывает набор."""
    global _JWKS_CLIENT
    with _JWKS_LOCK:
        if _JWKS_CLIENT is None:
            settings = get_settings()
            headers = {"User-Agent": "centricore-backend"}
            if settings.SUPABASE_ANON_KEY:
                headers["apikey"] = settings.SUPABASE_ANON_KEY
            _JWKS_CLIENT = jwt.PyJWKClient(
                settings.SUPABASE_URL.rstrip("/") + "/auth/v1/.well-known/jwks.json",
                cache_keys=True, lifespan=600, timeout=5, headers=headers,
            )
    return _JWKS_CLIENT.get_signing_key_from_jwt(token).key


def _email_from_signed_token(token: str) -> str | None:
    """Email из асимметрично подписанного токена, проверенного локально.
    None — проверить на месте нельзя (HS256 или JWKS недоступен), нужен
    запрос в Supabase. Любой другой брак токена — 401 сразу."""
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError:
        raise _invalid_token()
    alg = header.get("alg")
    if alg == "HS256":
        return None
    if alg not in _ASYMMETRIC_ALGS or not header.get("kid"):
        raise _invalid_token()

    try:
        key = _signing_key(token)
    except jwt.PyJWKClientConnectionError:
        return None
    except jwt.PyJWTError:
        raise _invalid_token()

    issuer = get_settings().SUPABASE_URL.rstrip("/") + "/auth/v1"
    try:
        claims = jwt.decode(
            token, key, algorithms=[alg], audience="authenticated", issuer=issuer,
            leeway=30, options={"require": ["exp", "sub", "aud", "iss"]},
        )
    except jwt.PyJWTError:
        raise _invalid_token()
    email = claims.get("email")
    if not email:
        raise _invalid_token()
    return email


def _get_email_from_token_uncached(token: str) -> str:
    """Validate Supabase JWT and return the user's email."""
    email = _email_from_signed_token(token)
    if email:
        return email
    try:
        response = get_supabase().auth.get_user(token)
        return response.user.email
    except Exception:
        raise _invalid_token()


def _cached_email(key: str) -> str | None:
    with _CACHE_LOCK:
        cached = _TOKEN_CACHE.get(key)
        return cached[0] if cached and cached[1] > time.time() else None


def _get_email_from_token(token: str) -> str:
    """Validate Supabase JWT and return the user's email, using a TTL cache."""
    key = hashlib.sha256(token.encode()).hexdigest()
    email = _cached_email(key)
    if email:
        return email
    # Проверка мимо кэша (новый токен, бывает поход в Supabase) — её время
    # попадает в разбивку медленного запроса в журнале.
    started = time.perf_counter()
    try:
        return _check_and_cache(token, key)
    finally:
        request_stats.add_auth((time.perf_counter() - started) * 1000)


def _check_and_cache(token: str, key: str) -> str:
    with _CACHE_LOCK:
        running = _INFLIGHT.get(key)
        if running is None:
            _INFLIGHT[key] = threading.Event()
    if running is not None:
        # Тот же токен уже проверяется — ждём его результата. Отказ не
        # запоминаем, поэтому после неудачи проверяем сами.
        running.wait(_INFLIGHT_WAIT_SEC)
        return _cached_email(key) or _get_email_from_token_uncached(token)

    try:
        email = _get_email_from_token_uncached(token)
        now = time.time()
        jwt_exp = _decode_jwt_exp(token)
        expires_at = min(jwt_exp, now + _CACHE_MAX_SEC) if jwt_exp else now + _CACHE_TTL_SEC
        with _CACHE_LOCK:
            _cache_sweep_expired()
            _TOKEN_CACHE[key] = (email, expires_at)
        return email
    finally:
        with _CACHE_LOCK:
            done = _INFLIGHT.pop(key, None)
        if done is not None:
            done.set()


def _get_or_create_user(email: str, db: Session) -> User:
    """Return existing local user or create one on first login.
    Race-safe: if concurrent insert hits unique constraint, re-query.

    Новые аккаунты создаются только при ALLOW_SIGNUP: регистрацию через
    Supabase API можно вызвать в обход интерфейса (anon-ключ публичный),
    и без этой проверки любой получил бы доступ к приложению."""
    user = db.query(User).filter(User.email == email).first()
    if user:
        return user
    if not get_settings().ALLOW_SIGNUP:
        raise HTTPException(status_code=403, detail="Регистрация закрыта")
    try:
        user = User(email=email)
        db.add(user)
        db.flush()
        return user
    except IntegrityError:
        db.rollback()
        user = db.query(User).filter(User.email == email).first()
        if not user:
            raise HTTPException(status_code=500, detail="User creation failed")
        return user


def get_user_id(request: Request, db: Session = Depends(get_db)) -> int:
    """Validate JWT and return local user_id."""
    email = _get_email_from_token(_get_token(request))
    return _get_or_create_user(email, db).id


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """Validate JWT and return User ORM object."""
    email = _get_email_from_token(_get_token(request))
    return _get_or_create_user(email, db)
