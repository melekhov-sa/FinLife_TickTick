"""Запись события в «Плане» несёт всё, что нужно её карточке.

Карточка события (повторение, категория, год рождения) открывается прямо
из «Плана». Если в meta не придут описание, категория и год — она
откроется пустой, и пришлось бы либо ходить за событием вторым запросом,
либо держать ради этого отдельный раздел.
"""
from datetime import datetime, time, timezone

import pytest
from sqlalchemy import JSON, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.application.plan import build_plan_view
from app.infrastructure.db.models import (
    CalendarEventModel, EventOccurrenceModel, WorkCategory,
)
from app.infrastructure.db.session import Base
from app.utils.clock import today_local

ACCT = 1
TODAY = today_local()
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


def _event_with_occurrence(db, *, description="Текст", birth_year=1985):
    db.add(WorkCategory(
        category_id=7, account_id=ACCT, title="Дни рождения",
        slug="birthdays", emoji="🎂",
    ))
    db.add(CalendarEventModel(
        event_id=1, account_id=ACCT, title="День рождения",
        description=description, category_id=7, birth_year=birth_year,
        is_active=True, completion_mode="end_of_day",
        default_start_time=time(10, 0),
        created_at=_NOW, updated_at=_NOW,
    ))
    db.flush()
    db.add(EventOccurrenceModel(
        id=11, account_id=ACCT, event_id=1, start_date=TODAY,
        start_time=time(10, 0), is_cancelled=False, is_completed=False,
    ))
    db.flush()


def _event_entry(db):
    plan = build_plan_view(db, ACCT, TODAY, tab="active", range_days=7)
    entries = [e for g in plan["day_groups"] for e in g["entries"] if e["kind"] == "event"]
    assert entries, "событие не попало в план"
    return entries[0]


class TestEventMeta:
    def test_card_fields_travel_with_the_entry(self, db):
        _event_with_occurrence(db)
        meta = _event_entry(db)["meta"]
        assert meta["description"] == "Текст"
        assert meta["category_id"] == 7
        assert meta["birth_year"] == 1985

    def test_an_event_without_them_does_not_break(self, db):
        _event_with_occurrence(db, description=None, birth_year=None)
        meta = _event_entry(db)["meta"]
        assert meta["description"] is None
        assert meta["birth_year"] is None
        assert meta["category_id"] == 7

    def test_identifiers_for_editing_are_present(self, db):
        _event_with_occurrence(db)
        meta = _event_entry(db)["meta"]
        assert meta["event_id"] == 1
        assert meta["occurrence_id"] == 11
        assert meta["completion_mode"] == "end_of_day"
