"""
Supabase client singleton — used for JWT validation in API v2.

Проверке сессии (auth.get_user) хватает публичного anon-ключа. Service-role
ключ обходит все правила доступа Supabase — бэкенду для входа он не нужен,
берём его только если anon-ключ не задан (старые .env).
"""
from functools import lru_cache
from supabase import create_client, Client
from app.config import get_settings


@lru_cache
def get_supabase() -> Client:
    settings = get_settings()
    key = settings.SUPABASE_ANON_KEY or settings.SUPABASE_SERVICE_ROLE_KEY
    return create_client(settings.SUPABASE_URL, key)
