"""Своя сумма у одного экземпляра плановой операции

В календаре открыл платёж на 10 ₽, поставил 15 — меняется только этот
экземпляр, остальные повторы остаются по сумме шаблона. Пусто — сумма
шаблона (так у всех существующих экземпляров).

Вперёд-совместимая: колонка nullable, прошлая версия кода её не читает.

Revision ID: oc1a2m3t4o5v
Revises: tz1m2s3k4o5p
"""
import sqlalchemy as sa
from alembic import op

revision = "oc1a2m3t4o5v"
down_revision = "tz1m2s3k4o5p"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "operation_occurrences",
        sa.Column("amount_override", sa.Numeric(precision=20, scale=2), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("operation_occurrences", "amount_override")
