"""Бюджет по половинам: сумма 1-й части плана статьи

budget_lines.plan_part1 — сколько из плана клетки приходится на 1-ю часть
месяца (до второй зарплаты). NULL — статья не разбита.

Вперёд-совместимая: колонка nullable, прошлая версия кода её не читает.

Revision ID: h4lf1p2a3r4t
Revises: au7h1s2e3s4n
"""
import sqlalchemy as sa
from alembic import op

revision = "h4lf1p2a3r4t"
down_revision = "au7h1s2e3s4n"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "budget_lines",
        sa.Column("plan_part1", sa.Numeric(precision=20, scale=2), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("budget_lines", "plan_part1")
