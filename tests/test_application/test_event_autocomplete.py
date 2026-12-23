"""Автозакрытие вчерашних вхождений событий.

День прошёл — событие состоялось, кроме тех, что помечены «отмечать
руками»: на них держится, например, расписание серий в медиалоге, где
серия должна висеть, пока её не посмотрели.

Код переезжал из event_task_templates_service при удалении «задач к
событию», поэтому поведение закреплено тестами.
"""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import JSON, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.application.event_autocomplete import auto_complete_occurrences
from app.infrastructure.db.models import CalendarEventModel, EventOccurrenceModel
from app.infrastructure.db.session import Base
from app.utils.clock import today_local

ACCT = 1
TODAY = today_local()
YESTERDAY = TODAY - timedelta(days=1)
_NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture()
def db():
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()
    Base.metadata.create_all(eng)
    session = sessionmaker(bind=eng)()
    yield session
    session.close()
    eng.dispose()


def _event(db, event_id, mode="end_of_day", active=True):
    db.add(CalendarEventModel(
        event_id=event_id, account_id=ACCT, title=f"E{event_id}",
        category_id=1, is_active=active, completion_mode=mode,
        created_at=_NOW, updated_at=_NOW,
    ))
    db.flush()


def _occ(db, occ_id, event_id, day, *, cancelled=False, completed=False):
    db.add(EventOccurrenceModel(
        id=occ_id, account_id=ACCT, event_id=event_id, start_date=day,
        is_cancelled=cancelled, is_completed=completed,
    ))
    db.flush()


def _is_completed(db, occ_id) -> bool:
    return bool(db.query(EventOccurrenceModel).filter(
        EventOccurrenceModel.id == occ_id
    ).first().is_completed)


class TestAutoComplete:
    def test_yesterdays_occurrence_is_closed(self, db):
        _event(db, 1, mode="end_of_day")
        _occ(db, 10, 1, YESTERDAY)
        auto_complete_occurrences(db)
        assert _is_completed(db, 10) is True

    def test_at_event_end_is_closed_too(self, db):
        _event(db, 1, mode="at_event_end")
        _occ(db, 10, 1, YESTERDAY)
        auto_complete_occurrences(db)
        assert _is_completed(db, 10) is True

    def test_manual_stays_open(self, db):
        """Главное свойство: «отмечать руками» переживает ночь."""
        _event(db, 1, mode="manual")
        _occ(db, 10, 1, YESTERDAY)
        auto_complete_occurrences(db)
        assert _is_completed(db, 10) is False

    def test_todays_occurrence_is_untouched(self, db):
        _event(db, 1)
        _occ(db, 10, 1, TODAY)
        auto_complete_occurrences(db)
        assert _is_completed(db, 10) is False

    def test_a_cancelled_occurrence_is_not_completed(self, db):
        _event(db, 1)
        _occ(db, 10, 1, YESTERDAY, cancelled=True)
        auto_complete_occurrences(db)
        assert _is_completed(db, 10) is False

    def test_inactive_event_is_skipped(self, db):
        _event(db, 1, active=False)
        _occ(db, 10, 1, YESTERDAY)
        auto_complete_occurrences(db)
        assert _is_completed(db, 10) is False

    def test_no_events_is_not_an_error(self, db):
        auto_complete_occurrences(db)
