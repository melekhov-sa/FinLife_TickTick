"""
Application configuration using Pydantic Settings
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables
    """
    # Database
    DATABASE_URL: str

    # Security
    SECRET_KEY: str

    # Application
    TIMEZONE: str = "Europe/Moscow"
    # Версия сборки: коммит и время, их передаёт deploy_prod.sh. Локально — "dev".
    APP_VERSION: str = "dev"
    APP_BUILD_TIME: str = ""
    DEBUG: bool = False
    DISABLE_NOTIFICATIONS: bool = False  # Set True on test environments to skip all push/telegram/email

    # Web Push (VAPID)
    VAPID_PUBLIC_KEY: str = ""
    VAPID_PRIVATE_KEY: str = ""
    VAPID_MAILTO: str = "mailto:admin@finlife.app"

    # Telegram Bot (for notification delivery)
    TELEGRAM_BOT_TOKEN: str = ""

    # File uploads
    UPLOADS_DIR: str = "uploads"
    USER_UPLOAD_QUOTA_MB: int = 500  # total upload quota per user (task attachments + list images)

    # Supabase — только разовая сверка пароля при первом входе владельца
    # после перехода на свой вход (app/application/auth/supabase_check.py).
    # Убрать вторым релизом вместе с ALLOW_SIGNUP (он больше ничего не значит:
    # регистрации нет, пользователя заводит python -m app.auth_cli set-password).
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    ALLOW_SIGNUP: bool = False

    # Свой вход (app/application/auth). Адрес приложения — для ссылки
    # сброса пароля и проверки, что изменяющий запрос пришёл со своего сайта.
    APP_URL: str = "https://centricore.ru"
    # Secure-cookie (__Host-cc_session). false — только локальный стенд и CI
    # по http: там cookie зовётся cc_session.
    AUTH_COOKIE_SECURE: bool = True

    # ИИ (разбор операций текстом): ключ OPENAI_API_KEY или из админки
    # OPENAI_BASE_URL defaults to AITunnel (OpenAI-compatible proxy, reachable from RU).
    # Override to "https://api.openai.com/v1/" to use OpenAI directly.
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_BASE_URL: str = "https://api.aitunnel.ru/v1/"

    # Media log cover lookup
    KINOPOISK_API_KEY: str = ""  # kinopoiskapiunofficial.tech — movies & series covers


    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",  # Игнорировать дополнительные поля из переменных окружения
    )

    def get_sqlalchemy_url(self) -> str:
        """
        Convert DATABASE_URL to SQLAlchemy format (postgresql+psycopg://)
        """
        url = self.DATABASE_URL
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    """
    Cached settings instance (singleton)
    """
    return Settings()
