"""debt_payments: связь с операцией

Платёж по долгу теперь можно создать прямо из расхода или дохода.
Без ссылки на операцию отмена этой операции оставляла бы платёж
висеть: долг считался бы погашенным, хотя денег не уходило.

Revision ID: dp1a2b3c4d5e
Revises: seq1a2b3c4d5e
"""
from alembic import op
import sqlalchemy as sa

revision = "dp1a2b3c4d5e"
down_revision = "seq1a2b3c4d5e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "debt_payments",
        sa.Column("transaction_id", sa.Integer(), nullable=True),
    )
    op.create_index(
        "ix_debt_payments_transaction", "debt_payments", ["transaction_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_debt_payments_transaction", table_name="debt_payments")
    op.drop_column("debt_payments", "transaction_id")
