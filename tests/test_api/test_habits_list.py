"""GET /api/v2/habits — список привычек на экране «Привычки» и в дашборде.

Раньше тестами были покрыты только старые функции списка из
application/habits.py, которые уже нигде не вызываются, а живая ручка — нет.
"""
from datetime import time, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.v2.deps import get_user_id
from app.infrastructure.db.models import HabitModel, HabitOccurrence, RecurrenceRuleModel, WorkCategory
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils.clock import today_local

ACCT = 1
OTHER = 2
TODAY = today_local()


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_user_id] = lambda: ACCT
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def rule_id(db_session):
    r = RecurrenceRuleModel(account_id=ACCT, freq="DAILY", interval=1, start_date=TODAY - timedelta(days=60))
    db_session.add(r)
    db_session.flush()
    return r.rule_id


def _habit(db, hid, rule_id, account_id=ACCT, **kw):
    fields = dict(
        habit_id=hid, account_id=account_id, title=f"H{hid}", rule_id=rule_id,
        active_from=TODAY - timedelta(days=60), is_archived=False, level=1,
        current_streak=0, best_streak=0, done_count_30d=0, habit_type="binary",
    )
    fields.update(kw)
    db.add(HabitModel(**fields))
    db.flush()


def _occ(db, hid, days_ago, status="DONE", count=0, account_id=ACCT):
    db.add(HabitOccurrence(
        account_id=account_id, habit_id=hid, scheduled_date=TODAY - timedelta(days=days_ago),
        status=status, completion_count=count,
    ))
    db.flush()


def _habits(client, archived=False):
    r = client.get("/api/v2/habits" + ("?include_archived=true" if archived else ""))
    assert r.status_code == 200, r.text
    return {h["habit_id"]: h for h in r.json()}


class TestToday:
    def test_done_today_and_14_days_oldest_first(self, client, db_session, rule_id):
        _habit(db_session, 1, rule_id)
        _occ(db_session, 1, 0)                     # сегодня — выполнено
        _occ(db_session, 1, 1, status="ACTIVE")    # вчера — не выполнено
        _occ(db_session, 1, 12)                    # второй день окна
        _occ(db_session, 1, 13, status="ACTIVE")   # первый день окна
        _occ(db_session, 1, 14)                    # за окном — не в счёт

        h = _habits(client)[1]

        assert (h["done_today"], h["scheduled_today"], h["today_count"]) == (True, True, 0)
        days = h["recent_days"]
        assert len(days) == 14
        assert days[:2] == [False, True] and days[-2:] == [False, True]
        assert sum(days) == 2

    def test_not_scheduled_today(self, client, db_session, rule_id):
        _habit(db_session, 1, rule_id)
        _occ(db_session, 1, 2)
        h = _habits(client)[1]
        assert (h["done_today"], h["scheduled_today"]) == (False, False)

    def test_counter_shows_today_progress(self, client, db_session, rule_id):
        _habit(db_session, 1, rule_id, habit_type="counter", target_count=8, unit_label="стаканов")
        _occ(db_session, 1, 0, status="ACTIVE", count=5)
        h = _habits(client)[1]
        assert (h["habit_type"], h["target_count"], h["unit_label"]) == ("counter", 8, "стаканов")
        assert (h["today_count"], h["done_today"]) == (5, False)


class TestCard:
    def test_category_level_reminder_and_counters(self, client, db_session, rule_id):
        db_session.add(WorkCategory(category_id=7, account_id=ACCT, title="Здоровье", emoji="💪"))
        _habit(db_session, 1, rule_id, title="Зарядка", note="10 минут", category_id=7, level=2,
               reminder_time=time(7, 30), current_streak=4, best_streak=9, done_count_30d=21)

        h = _habits(client)[1]

        assert (h["title"], h["note"]) == ("Зарядка", "10 минут")
        assert (h["category_emoji"], h["category_title"]) == ("💪", "Здоровье")
        assert (h["level"], h["level_label"]) == (2, "Средне")
        assert h["reminder_time"] == "07:30"
        assert (h["current_streak"], h["best_streak"], h["done_count_30d"]) == (4, 9, 21)

    def test_no_category(self, client, db_session, rule_id):
        _habit(db_session, 1, rule_id)
        h = _habits(client)[1]
        assert (h["category_emoji"], h["category_title"], h["reminder_time"]) == (None, None, None)


class TestListing:
    def test_longest_streak_first_then_by_id(self, client, db_session, rule_id):
        _habit(db_session, 1, rule_id, current_streak=2)
        _habit(db_session, 2, rule_id, current_streak=10)
        _habit(db_session, 3, rule_id, current_streak=2)
        assert list(_habits(client)) == [2, 1, 3]

    def test_archived_only_on_request(self, client, db_session, rule_id):
        _habit(db_session, 1, rule_id)
        _habit(db_session, 2, rule_id, is_archived=True)
        assert list(_habits(client)) == [1]
        listed = _habits(client, archived=True)
        assert set(listed) == {1, 2} and listed[2]["is_archived"] is True

    def test_foreign_habits_and_marks_are_not_shown(self, client, db_session, rule_id):
        _habit(db_session, 1, rule_id)
        _habit(db_session, 2, rule_id, account_id=OTHER)
        _occ(db_session, 1, 0, account_id=OTHER)   # чужая отметка на моей привычке
        listed = _habits(client)
        assert list(listed) == [1]
        assert listed[1]["done_today"] is False
