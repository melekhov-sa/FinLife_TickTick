"""Аналитика задач и привычек: ручки работают и считают по московским суткам.

1. /analytics/productivity и /analytics/activity-feed падали на каждом
   запросе: брали HabitModel.id, а ключ у привычек — habit_id.
2. Неделя, месяц и день недели выполненной задачи брались по UTC
   (date_trunc / extract), а границы периодов — полночь UTC (03:00 по
   Москве): задача, закрытая в 00:30 понедельника, считалась воскресной.
   Заодно ручки больше не зависят от date_trunc и идут на SQLite.
"""
from datetime import date, datetime, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.db.models import HabitModel, HabitOccurrence, TaskModel
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils import clock

ACCT = 1
NOW = datetime(2027, 1, 13, 9, 0, tzinfo=timezone.utc)  # ср 13.01, 12:00 по Москве
TODAY = date(2027, 1, 13)

MON_JAN_11_0030 = datetime(2027, 1, 10, 21, 30, tzinfo=timezone.utc)  # пн 11.01 00:30 МСК
FRI_JAN_01_0030 = datetime(2026, 12, 31, 21, 30, tzinfo=timezone.utc)  # пт 01.01 00:30 МСК
THU_DEC_31_2330 = datetime(2026, 12, 31, 20, 30, tzinfo=timezone.utc)  # чт 31.12 23:30 МСК


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.analytics.get_user_id", return_value=ACCT), \
         patch.object(clock, "now_utc", return_value=NOW):
        yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def done_tasks(db_session):
    for tid, moment in [(1, MON_JAN_11_0030), (2, FRI_JAN_01_0030), (3, THU_DEC_31_2330)]:
        db_session.add(TaskModel(
            task_id=tid, account_id=ACCT, title=f"Задача {tid}", status="DONE",
            completed_at=moment, created_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        ))
    db_session.flush()


@pytest.fixture()
def habit(db_session):
    db_session.add(HabitModel(
        habit_id=7, account_id=ACCT, title="Зарядка", rule_id=1,
        active_from=date(2026, 12, 1), is_archived=False,
        current_streak=3, best_streak=5, done_count_30d=10,
        created_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
    ))
    db_session.add(HabitOccurrence(
        id=70, account_id=ACCT, habit_id=7, scheduled_date=TODAY, status="DONE",
    ))
    db_session.flush()


class TestHabitsNoLongerCrash:
    def test_activity_feed_lists_done_habit(self, client, habit):
        r = client.get("/api/v2/analytics/activity-feed")
        assert r.status_code == 200, r.text
        assert {"type": "habit", "title": "Зарядка", "ts": "2027-01-13"} in r.json()["items"]

    def test_productivity_counts_habits(self, client, habit):
        r = client.get("/api/v2/analytics/productivity")
        assert r.status_code == 200, r.text
        habits = r.json()["habits"]
        assert habits["today_done"] == 1
        assert habits["best_streak"] == 5
        assert [h["title"] for h in habits["top_habits"]] == ["Зарядка"]


class TestTasksOnMoscowDays:
    def test_productivity_weeks(self, client, done_tasks):
        r = client.get("/api/v2/analytics/productivity")
        assert r.status_code == 200, r.text
        tasks = r.json()["tasks"]
        assert tasks["done_7d"] == 1  # с 06.01 — только понедельничная
        assert tasks["weekly_trend"] == [
            {"week": "28.12", "count": 2},  # чт 31.12 и пт 01.01
            {"week": "11.01", "count": 1},  # пн 11.01 00:30, а не вс 10.01
        ]

    def test_tasks_overview_months_weeks_weekdays(self, client, done_tasks):
        r = client.get("/api/v2/analytics/tasks-overview")
        assert r.status_code == 200, r.text
        body = r.json()

        assert body["kpi"]["done_cur"] == 2   # январь: 01.01 00:30 и 11.01 00:30
        assert body["kpi"]["done_prev"] == 1  # декабрь: 31.12 23:30

        weekly = {c["date"]: c["count"] for c in body["heatmap_weekly"]}
        assert weekly["2026-12-28"] == 2
        assert weekly["2027-01-11"] == 1
        assert weekly.get("2027-01-04", 0) == 0

        monthly = {c["date"]: c["count"] for c in body["heatmap_monthly"]}
        assert monthly["2026-12-01"] == 1
        assert monthly["2027-01-01"] == 2

        totals = {d["day"]: d["total"] for d in body["weekdays"]}
        assert (totals["Пн"], totals["Чт"], totals["Пт"], totals["Вс"]) == (1, 1, 1, 0)
