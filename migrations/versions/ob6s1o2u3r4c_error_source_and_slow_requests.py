"""error_events.source + slow_requests (блок 6: наблюдаемость)

Журнал ошибок теперь собирает не только бэкенд, но и браузер (ошибки PWA)
и фоновые задачи — колонка source различает их. slow_requests — медленные
запросы (>500 мс), чтобы видеть, что тормозит, в самом приложении.

Миграция только добавляет (вперёд-совместимая): прошлая версия кода
колонку source не знает и не трогает — server_default заполнит её сам.

Revision ID: ob6s1o2u3r4c
Revises: cg1t2a3r4g5t
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'ob6s1o2u3r4c'
down_revision: Union[str, Sequence[str], None] = 'cg1t2a3r4g5t'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'error_events',
        sa.Column('source', sa.String(length=20), nullable=False, server_default='backend'),
    )
    op.create_table(
        'slow_requests',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('occurred_at', sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('method', sa.String(length=10), nullable=False),
        sa.Column('path', sa.String(length=255), nullable=False),
        sa.Column('duration_ms', sa.Integer(), nullable=False),
        sa.Column('status', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_slow_requests_occurred_at', 'slow_requests', ['occurred_at'])


def downgrade() -> None:
    op.drop_index('ix_slow_requests_occurred_at', table_name='slow_requests')
    op.drop_table('slow_requests')
    op.drop_column('error_events', 'source')
