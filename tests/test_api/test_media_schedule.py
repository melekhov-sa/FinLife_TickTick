"""Премьеры и серии как события календаря.

Медиалог был списком намерений: фильм выходил в прокат, а запись о нём
так и лежала в «хочу». Теперь дата премьеры и даты серий заводятся
событиями — они видны в Плане и закрываются только руками, то есть
пропущенная серия висит, пока её не отметят.
"""
from datetime import date, timedelta
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import JSON, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.db.models import (
    CalendarEventModel, EventOccurrenceModel, MediaEntryModel,
    RecurrenceRuleModel, WorkCategory,
)
from app.infrastructure.db.session import Base, get_db
from app.main import app
from app.utils.clock import today_local

ACCT = 1


@pytest.fixture()
def engine():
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
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine):
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()


@pytest.fixture()
def client(db):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.media.get_user_id", return_value=ACCT):
        yield TestClient(app)
    app.dependency_overrides.clear()


def _soon(days: int) -> str:
    """Дата в будущем: генератор вхождений работает в окне вокруг сегодня."""
    return (today_local() + timedelta(days=days)).isoformat()


def _add(client, **kw):
    body = {"media_type": "movie", "title": "Фильм", "status": "want"}
    body.update(kw)
    r = client.post("/api/v2/media", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _occ_dates(db, event_id) -> list[date]:
    rows = db.query(EventOccurrenceModel).filter(
        EventOccurrenceModel.event_id == event_id,
        EventOccurrenceModel.is_cancelled == False,  # noqa: E712
    ).order_by(EventOccurrenceModel.start_date).all()
    return [o.start_date for o in rows]


class TestMovie:
    def test_premiere_becomes_an_event(self, client, db):
        out = _add(client, title="Дюна 3", release_date=_soon(10))

        assert out["event_id"] is not None
        ev = db.query(CalendarEventModel).filter_by(event_id=out["event_id"]).one()
        assert ev.title == "Премьера «Дюна 3»"
        assert _occ_dates(db, ev.event_id) == [today_local() + timedelta(days=10)]

    def test_the_event_waits_for_a_tick(self, client, db):
        """Главное условие: премьера не исчезает сама в конце дня."""
        out = _add(client, title="Дюна 3", release_date=_soon(10))

        ev = db.query(CalendarEventModel).filter_by(event_id=out["event_id"]).one()
        assert ev.completion_mode == "manual"

    def test_without_a_date_there_is_no_event(self, client, db):
        out = _add(client, title="Что-нибудь")

        assert out["event_id"] is None
        assert db.query(CalendarEventModel).count() == 0

    def test_cinema_category_is_its_own(self, client, db):
        out = _add(client, title="Дюна 3", release_date=_soon(10))

        ev = db.query(CalendarEventModel).filter_by(event_id=out["event_id"]).one()
        cat = db.query(WorkCategory).filter_by(category_id=ev.category_id).one()
        assert (cat.title, cat.slug) == ("Кино", "cinema")

    def test_the_category_is_reused(self, client, db):
        _add(client, title="Первый", release_date=_soon(5))
        _add(client, title="Второй", release_date=_soon(6))

        assert db.query(WorkCategory).filter_by(slug="cinema").count() == 1


class TestSeries:
    def test_every_episode_gets_a_date(self, client, db):
        out = _add(
            client, media_type="series", title="Сезон",
            release_date=_soon(7), episodes_total=4, episodes_every="week",
        )

        start = today_local() + timedelta(days=7)
        assert _occ_dates(db, out["event_id"]) == [
            start + timedelta(days=7 * i) for i in range(4)
        ]
        assert out["episodes_total"] == 4
        assert out["last_episode_date"] == (start + timedelta(days=21)).isoformat()

    def test_daily_series(self, client, db):
        out = _add(
            client, media_type="series", title="Каждый день",
            release_date=_soon(2), episodes_total=3, episodes_every="day",
        )

        start = today_local() + timedelta(days=2)
        assert _occ_dates(db, out["event_id"]) == [
            start + timedelta(days=i) for i in range(3)
        ]

    def test_the_season_does_not_run_forever(self, client, db):
        """Десять серий — значит десять, а не бесконечное повторение."""
        out = _add(
            client, media_type="series", title="Сезон",
            release_date=_soon(3), episodes_total=10, episodes_every="week",
        )

        ev = db.query(CalendarEventModel).filter_by(event_id=out["event_id"]).one()
        rule = db.query(RecurrenceRuleModel).filter_by(rule_id=ev.repeat_rule_id).one()
        assert rule.count == 10
        assert len(_occ_dates(db, ev.event_id)) == 10

    def test_watched_episodes_are_counted(self, client, db):
        out = _add(
            client, media_type="series", title="Сезон",
            release_date=_soon(7), episodes_total=3, episodes_every="week",
        )
        # На SQLite server_default="false" ложится строкой, и свежее
        # вхождение читается как отмеченное. Проставляем флаги явно —
        # на Postgres разницы нет, а тест перестаёт врать.
        occs = db.query(EventOccurrenceModel).filter_by(
            event_id=out["event_id"],
        ).order_by(EventOccurrenceModel.start_date).all()
        for o in occs:
            o.is_completed = False
        db.commit()        # отдельным шагом: иначе False→True схлопнется
        occs[0].is_completed = True
        db.commit()

        rows = client.get("/api/v2/media?media_type=series").json()
        assert rows[0]["episodes_watched"] == 1
        assert rows[0]["episodes_total"] == 3


class TestReminder:
    """Событие в Плане — ещё не уведомление: о премьере хочется узнать."""

    def test_the_day_gets_a_reminder(self, client, db):
        from app.infrastructure.db.models import EventDefaultReminderModel

        out = _add(client, title="Дюна 3", release_date=_soon(10))

        rem = db.query(EventDefaultReminderModel).filter_by(
            event_id=out["event_id"],
        ).one()
        assert (rem.mode, rem.is_enabled) == ("fixed_time", True)
        assert rem.fixed_time.strftime("%H:%M") == "10:00"

    def test_reminders_leave_with_the_entry(self, client, db):
        from app.infrastructure.db.models import EventDefaultReminderModel

        out = _add(client, title="Дюна 3", release_date=_soon(10))
        client.delete(f"/api/v2/media/{out['id']}")

        assert db.query(EventDefaultReminderModel).count() == 0


class TestEditing:
    def test_renaming_keeps_the_schedule(self, client, db):
        """Правка названия не должна пересобирать сезон заново."""
        out = _add(
            client, media_type="series", title="Старое",
            release_date=_soon(7), episodes_total=5, episodes_every="week",
        )
        before = out["event_id"]

        r = client.patch(f"/api/v2/media/{out['id']}", json={"title": "Новое"})
        assert r.status_code == 200, r.text
        assert r.json()["event_id"] == before
        assert r.json()["episodes_total"] == 5

    def test_changing_the_date_moves_the_episodes(self, client, db):
        out = _add(
            client, media_type="series", title="Сезон",
            release_date=_soon(7), episodes_total=2, episodes_every="week",
        )

        r = client.patch(
            f"/api/v2/media/{out['id']}", json={"release_date": _soon(14)},
        )
        new_start = today_local() + timedelta(days=14)
        assert _occ_dates(db, r.json()["event_id"]) == [
            new_start, new_start + timedelta(days=7),
        ]

    def test_finishing_removes_the_events(self, client, db):
        """Досмотрел — напоминать не о чем."""
        out = _add(
            client, media_type="series", title="Сезон",
            release_date=_soon(7), episodes_total=3, episodes_every="week",
        )

        r = client.patch(f"/api/v2/media/{out['id']}", json={"status": "done"})
        assert r.json()["event_id"] is None
        assert db.query(EventOccurrenceModel).count() == 0

    def test_deleting_the_entry_takes_the_events_with_it(self, client, db):
        out = _add(client, title="Дюна 3", release_date=_soon(10))

        assert client.delete(f"/api/v2/media/{out['id']}").status_code == 204
        assert db.query(MediaEntryModel).count() == 0
        assert db.query(CalendarEventModel).count() == 0
        assert db.query(EventOccurrenceModel).count() == 0
