"""GET /api/v2/plan — ответ целиком: все виды записей проходят модель ответа.

У ручки есть response_model: запись, которая в неё не влезет, дала бы 500
на главном экране. Поэтому здесь в план попадает всё сразу — задача со
временем, повтор, привычка, событие, плановая операция, праздник.
"""

from datetime import datetime, time, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.api.v2.deps import get_user_id
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils import clock
from tests.test_application.test_plan import (
    ACCOUNT,
    TODAY,
    TOMORROW,
    YESTERDAY,
    _add_event,
    _add_event_occ,
    _add_habit,
    _add_habit_occ,
    _add_op_occ,
    _add_op_template,
    _add_rule,
    _add_task,
    _add_task_occ,
    _add_task_template,
)

NOW = datetime(TODAY.year, TODAY.month, TODAY.day, 9, 0, tzinfo=timezone.utc)  # 12:00 по Москве


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_user_id] = lambda: ACCOUNT
    with patch("app.api.v2.plan.get_user_id", return_value=ACCOUNT), \
            patch.object(clock, "now_utc", return_value=NOW):
        yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def full_plan(db_session):
    task = _add_task(db_session, 1, due_date=TODAY, title="Со временем")
    task.due_time = time(10, 30)
    _add_task(db_session, 2, due_date=YESTERDAY, title="Просроченная")
    _add_task(db_session, 3, due_date=TODAY, status="DONE", title="Готово")
    _add_rule(db_session, 10)
    _add_task_template(db_session, 20, 10)
    _add_task_occ(db_session, 30, 20, TOMORROW)
    _add_habit(db_session, 40, 10)
    _add_habit_occ(db_session, 50, 40, TODAY)
    _add_event(db_session, 60)
    _add_event_occ(db_session, 70, 60, TODAY, start_time=time(18, 0))
    _add_op_template(db_session, 80, 10, amount=1500)
    _add_op_occ(db_session, 90, 80, TODAY + timedelta(days=9))  # 23 февраля — праздник
    db_session.flush()


def test_active_plan_has_every_kind(client, full_plan):
    resp = client.get("/api/v2/plan?tab=active&range=14")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    kinds = {e["kind"] for g in data["day_groups"] for e in g["entries"]}
    assert {"task", "task_occ", "habit", "event", "planned_op"} <= kinds
    timed = [e for g in data["day_groups"] for e in g["entries"] if e["title"] == "Со временем"]
    assert timed[0]["time"] == "10:30"
    feb23 = [g for g in data["day_groups"] if g["date"] == "2026-02-23"]
    assert feb23 and feb23[0]["holiday"]["name"], "у дня-праздника есть праздник"
    assert data["summary"]["overdue_count"] >= 1
    assert data["done_today"], "выполненное сегодня показывается внизу"


@pytest.mark.parametrize("tab", ["done", "archive"])
def test_other_tabs_answer(client, full_plan, tab):
    assert client.get(f"/api/v2/plan?tab={tab}&range=7").status_code == 200


def test_calendar_window_from_the_past(client, full_plan):
    start = (TODAY - timedelta(days=10)).isoformat()
    assert client.get(f"/api/v2/plan?range=31&start_date={start}").status_code == 200
