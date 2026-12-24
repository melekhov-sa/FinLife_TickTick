"""График сумм шаблона плановой операции

«С 1 января +5 ₽, с 1 июля ещё +10»: сумма шаблона меняется с даты, а не
задним числом. Строка — новая сумма с effective_from; до первой строки
действует operation_templates.amount. Своя сумма платежа
(operation_occurrences.amount_override) по-прежнему важнее графика.

Вперёд-совместимая: новая таблица, прошлая версия кода её не читает
(просто покажет сумму шаблона).

Revision ID: ta1m2s3c4h5d
Revises: oc1a2m3t4o5v
"""
import sqlalchemy as sa
from alembic import op

revision = "ta1m2s3c4h5d"
down_revision = "oc1a2m3t4o5v"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "operation_template_amounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("template_id", sa.Integer(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("template_id", "effective_from", name="uq_template_amount_date"),
    )
    op.create_index("ix_operation_template_amounts_account_id", "operation_template_amounts", ["account_id"])
    op.create_index("ix_operation_template_amounts_template_id", "operation_template_amounts", ["template_id"])


def downgrade() -> None:
    op.drop_index("ix_operation_template_amounts_template_id", table_name="operation_template_amounts")
    op.drop_index("ix_operation_template_amounts_account_id", table_name="operation_template_amounts")
    op.drop_table("operation_template_amounts")
