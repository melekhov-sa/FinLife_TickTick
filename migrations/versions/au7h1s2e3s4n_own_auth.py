"""Свой вход: сессии и ключи сброса пароля

auth_sessions — сессии входа (в cookie ключ, здесь sha256 от него).
password_reset_tokens — разовые ключи ссылки «новый пароль».
users.password_hash обнуляется: там лежат отпечатки паролей первой версии
приложения, они не должны сработать на новом входе.

Вперёд-совместимая: прошлая версия кода новых таблиц не знает, а
password_hash не читает (вход у неё через Supabase).

Revision ID: au7h1s2e3s4n
Revises: dr0p1e2g3a4c
"""
import sqlalchemy as sa
from alembic import op

revision = "au7h1s2e3s4n"
down_revision = "dr0p1e2g3a4c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE users SET password_hash = NULL")
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("expires_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("user_agent", sa.String(length=300), nullable=True),
        sa.Column("ip", sa.String(length=64), nullable=True),
    )
    op.create_index("ix_auth_sessions_account_id", "auth_sessions", ["account_id"])
    op.create_index("ix_auth_sessions_token_hash", "auth_sessions", ["token_hash"], unique=True)
    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("expires_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("used_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    op.create_index("ix_password_reset_tokens_account_id", "password_reset_tokens", ["account_id"])
    op.create_index(
        "ix_password_reset_tokens_token_hash", "password_reset_tokens", ["token_hash"], unique=True,
    )


def downgrade() -> None:
    op.drop_table("password_reset_tokens")
    op.drop_table("auth_sessions")
