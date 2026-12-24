"""Разбивка времени медленного запроса

slow_requests.detail — куда ушло время: «БД 59 запр. 120 мс · вход 450 мс ·
прочее 330 мс». По одному числу в журнале не понять, тормозит база, поход
в Supabase за проверкой токена или сам Python.

Вперёд-совместимая: новая колонка nullable, прошлая версия кода её не знает
и не трогает.

Revision ID: sr4d5e6t7a8l
Revises: ta1m2s3c4h5d
"""
import sqlalchemy as sa
from alembic import op

revision = "sr4d5e6t7a8l"
down_revision = "ta1m2s3c4h5d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("slow_requests", sa.Column("detail", sa.String(length=200), nullable=True))


def downgrade() -> None:
    op.drop_column("slow_requests", "detail")
