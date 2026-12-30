"""year goals: цели на год и привязка задачи к цели

Revision ID: yg1r2g3o4a5l
Revises: h4lfd3f4u1t5
Create Date: 2026-12-30
"""
from alembic import op
import sqlalchemy as sa


revision = "yg1r2g3o4a5l"
down_revision = "h4lfd3f4u1t5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Только добавляем: прошлая версия кода с новой схемой работает.
    op.create_table(
        "year_goals",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("target_value", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("event_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_year_goals_account_year", "year_goals", ["account_id", "year"])

    op.add_column("tasks", sa.Column("year_goal_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_tasks_year_goal_id", "tasks", "year_goals", ["year_goal_id"], ["id"], ondelete="SET NULL",
    )
    op.create_index("ix_tasks_year_goal_id", "tasks", ["year_goal_id"])


def downgrade() -> None:
    op.drop_index("ix_tasks_year_goal_id", table_name="tasks")
    op.drop_constraint("fk_tasks_year_goal_id", "tasks", type_="foreignkey")
    op.drop_column("tasks", "year_goal_id")
    op.drop_index("ix_year_goals_account_year", table_name="year_goals")
    op.drop_table("year_goals")
