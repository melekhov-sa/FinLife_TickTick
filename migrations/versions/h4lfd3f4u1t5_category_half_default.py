"""Бюджет по половинам: часть месяца по умолчанию у статьи

categories.half_default — куда идёт план статьи, если месяц не раскидан
руками: FIRST (весь в 1-ю часть), SECOND (весь во 2-ю), EQUAL (поровну).
NULL — не задано.

Вперёд-совместимая: колонка nullable, прошлая версия кода её не читает.

Revision ID: h4lfd3f4u1t5
Revises: h4lf1p2a3r4t
"""
import sqlalchemy as sa
from alembic import op

revision = "h4lfd3f4u1t5"
down_revision = "h4lf1p2a3r4t"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "categories",
        sa.Column("half_default", sa.String(length=8), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("categories", "half_default")
