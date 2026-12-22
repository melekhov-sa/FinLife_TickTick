"""
Единые часы приложения: «сегодня» и «сейчас» — по часовому поясу
пользователя (settings.TIMEZONE), а не по часам сервера.

Сервер в контейнере живёт в UTC. С 00:00 до 03:00 по Москве date.today()
на сервере возвращает вчерашнюю дату — отсюда расхождения между экранами.
"""
from datetime import date, datetime, timezone
from unittest.mock import patch

from app.utils import clock

# 22:30 UTC 10 марта = 01:30 по Москве 11 марта
NIGHT_UTC = datetime(2026, 3, 10, 22, 30, tzinfo=timezone.utc)


def _at(moment):
    return patch.object(clock, "now_utc", return_value=moment)


def test_today_is_moscow_date_after_midnight():
    with _at(NIGHT_UTC):
        assert clock.today_local() == date(2026, 3, 11)


def test_now_local_is_aware_and_in_app_timezone():
    with _at(NIGHT_UTC):
        now = clock.now_local()
    assert now.tzinfo is not None
    assert (now.year, now.month, now.day, now.hour, now.minute) == (2026, 3, 11, 1, 30)


def test_now_utc_is_aware():
    assert clock.now_utc().utcoffset().total_seconds() == 0


def test_local_day_bounds_are_moscow_midnights_in_utc():
    start, end = clock.local_day_bounds(date(2026, 3, 11))
    assert start == datetime(2026, 3, 10, 21, 0, tzinfo=timezone.utc)
    assert end == datetime(2026, 3, 11, 21, 0, tzinfo=timezone.utc)
    assert start.tzinfo is not None and end.tzinfo is not None


def test_local_day_bounds_contain_night_moment():
    start, end = clock.local_day_bounds(date(2026, 3, 11))
    assert start <= NIGHT_UTC < end


def test_local_date_of_aware_moment():
    assert clock.local_date_of(NIGHT_UTC) == date(2026, 3, 11)


def test_local_date_of_naive_is_treated_as_utc():
    # SQLite в тестах и старые записи отдают naive — это UTC
    assert clock.local_date_of(datetime(2026, 3, 10, 22, 30)) == date(2026, 3, 11)
    assert clock.local_date_of(datetime(2026, 3, 10, 20, 30)) == date(2026, 3, 10)


def test_local_date_of_none_is_none():
    assert clock.local_date_of(None) is None


def test_local_date_sql_for_postgres_converts_to_app_timezone():
    from sqlalchemy.dialects import postgresql
    from app.infrastructure.db.models import TaskModel

    sql = str(clock.local_date(TaskModel.completed_at).compile(dialect=postgresql.dialect()))
    assert "timezone('Europe/Moscow', tasks.completed_at)" in sql
    assert sql.lower().startswith("date(")


def test_local_date_sql_groups_night_into_moscow_day(db_session):
    from app.infrastructure.db.models import TaskModel

    db_session.add(TaskModel(task_id=1, account_id=1, title="ночью", status="DONE",
                             completed_at=datetime(2026, 3, 10, 22, 30)))
    db_session.add(TaskModel(task_id=2, account_id=1, title="вечером", status="DONE",
                             completed_at=datetime(2026, 3, 10, 20, 30)))
    db_session.flush()
    rows = dict(
        db_session.query(TaskModel.task_id, clock.local_date(TaskModel.completed_at)).all()
    )
    assert rows == {1: date(2026, 3, 11), 2: date(2026, 3, 10)}
