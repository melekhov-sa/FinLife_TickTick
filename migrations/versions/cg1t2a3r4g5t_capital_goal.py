"""capital goal: целевой капитал к дате

Revision ID: cg1t2a3r4g5t
Revises: me1d2i3a4e5v
Create Date: 2026-12-21
"""
from alembic import op
import sqlalchemy as sa


revision = "cg1t2a3r4g5t"
down_revision = "me1d2i3a4e5v"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "capital_goals",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("target_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=False),
        # Точка отсчёта: капитал на момент постановки цели, чтобы прогресс
        # считался от старта, а не от нуля.
        sa.Column("start_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    # Одна цель на аккаунт — к ней и идём.
    op.create_index("ix_capital_goals_account", "capital_goals", ["account_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_capital_goals_account", table_name="capital_goals")
    op.drop_table("capital_goals")
