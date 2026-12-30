"""regular_categories: статьи регулярных платежей

Revision ID: rg1c2a3t4e5g
Revises: yg1r2g3o4a5l
Create Date: 2026-12-30

Статьи, которые пользователь отметил регулярными платежами (решение В-8 в
docs/statistics/open-questions.md). Отдельная таблица, как у обязательных
статей: так отметка переживает пересборку read-модели статей.
"""
from alembic import op
import sqlalchemy as sa


revision = "rg1c2a3t4e5g"
down_revision = "yg1r2g3o4a5l"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Только добавляем: прошлая версия кода с новой схемой работает.
    op.create_table(
        "regular_categories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("account_id", "category_id", name="uq_regular_category"),
    )
    op.create_index("ix_regular_categories_account_id", "regular_categories", ["account_id"])


def downgrade() -> None:
    op.drop_index("ix_regular_categories_account_id", table_name="regular_categories")
    op.drop_table("regular_categories")
