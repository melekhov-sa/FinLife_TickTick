"""media_entries: связь с событием календаря

Премьера фильма и каждая серия сериала теперь живут в календаре
обычными событиями: они видны в Плане и не исчезают, пока их не
отметят. Запись медиалога хранит ссылку на своё событие, чтобы при
правке расписания или удалении записи не плодить сирот.

Revision ID: me1d2i3a4e5v
Revises: dp1a2b3c4d5e
"""
from alembic import op
import sqlalchemy as sa

revision = "me1d2i3a4e5v"
down_revision = "dp1a2b3c4d5e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "media_entries",
        sa.Column("event_id", sa.Integer(), nullable=True),
    )
    op.create_index(
        "ix_media_entries_event", "media_entries", ["event_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_media_entries_event", table_name="media_entries")
    op.drop_column("media_entries", "event_id")
