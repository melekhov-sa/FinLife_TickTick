"""
Tests for events application layer - queries, idempotency, filters
"""
import pytest
from datetime import date

from sqlalchemy.exc import IntegrityError

from app.infrastructure.db.models import (
    CalendarEventModel, EventOccurrenceModel, WorkCategory,
)


@pytest.fixture
def setup_work_category(db_session, sample_account_id):
    """Create a work category for events."""
    wc = WorkCategory(
        category_id=100,
        account_id=sample_account_id,
        title="Праздники",
        emoji="🎉",
        is_archived=False,
    )
    db_session.add(wc)
    db_session.flush()
    return wc


@pytest.fixture
def setup_event(db_session, sample_account_id, setup_work_category):
    """Create a calendar event."""
    ev = CalendarEventModel(
        event_id=1,
        account_id=sample_account_id,
        title="День рождения",
        category_id=setup_work_category.category_id,
        is_active=True,
    )
    db_session.add(ev)
    db_session.flush()
    return ev


def _add_occurrence(db_session, account_id, event_id, start_date,
                    start_time=None, end_date=None, end_time=None,
                    is_cancelled=False, source="manual"):
    occ = EventOccurrenceModel(
        account_id=account_id,
        event_id=event_id,
        start_date=start_date,
        start_time=start_time,
        end_date=end_date,
        end_time=end_time,
        is_cancelled=is_cancelled,
        source=source,
    )
    db_session.add(occ)
    db_session.flush()
    return occ


# --- Today filter tests ---


# --- 7 days filter tests ---


# --- History filter tests ---


# --- Idempotency test ---

class TestIdempotency:
    def test_duplicate_occurrence_same_source(self, db_session, sample_account_id, setup_event):
        """Two occurrences with same (account_id, event_id, start_date, source) should fail unique constraint."""
        today = date(2026, 3, 15)
        _add_occurrence(db_session, sample_account_id, setup_event.event_id, today, source="rule")

        with pytest.raises(IntegrityError):
            _add_occurrence(db_session, sample_account_id, setup_event.event_id, today, source="rule")
            db_session.flush()

    def test_different_source_allowed(self, db_session, sample_account_id, setup_event):
        """Same date with different source is allowed."""
        today = date(2026, 3, 15)
        _add_occurrence(db_session, sample_account_id, setup_event.event_id, today, source="rule")
        _add_occurrence(db_session, sample_account_id, setup_event.event_id, today, source="manual")

        result = db_session.query(EventOccurrenceModel).filter(
            EventOccurrenceModel.event_id == setup_event.event_id,
            EventOccurrenceModel.start_date == today,
        ).all()
        assert len(result) == 2
