"""
Ночью (00:00–03:00 по Москве) сделанное должно попадать в сегодняшний день.

completed_at хранится в UTC. Задача, закрытая 11 марта в 00:30 по Москве,
лежит в базе как 10 марта 21:30 UTC. Раньше «выполнено сегодня» брало
дату прямо из UTC-значения (func.date) — и ночное дело уезжало во вчера,
а разовая задача со сроком на сегодня ещё и помечалась «досрочной».
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from app.application.dashboard import DashboardService
from app.application.plan import _query_done_today
from app.infrastructure.db.models import (
    OperationOccurrence,
    OperationTemplateModel,
    RecurrenceRuleModel,
    TaskModel,
    TaskOccurrence,
    TaskTemplateModel,
)

ACCT = 41
TODAY = date(2026, 3, 11)
# 00:30 по Москве 11 марта, как его хранит база (UTC, без tzinfo в SQLite)
NIGHT = datetime(2026, 3, 10, 21, 30)
# 23:30 по Москве 10 марта — это ещё вчера
LATE_YESTERDAY = datetime(2026, 3, 10, 20, 30)


@pytest.fixture
def night(db_session):
    db = db_session
    db.add(RecurrenceRuleModel(rule_id=1, account_id=ACCT, freq="DAILY", interval=1,
                               start_date=TODAY - timedelta(days=30)))
    db.add(TaskTemplateModel(template_id=1, account_id=ACCT, title="Зарядка", rule_id=1,
                             active_from=TODAY - timedelta(days=30), is_archived=False))
    db.add(TaskOccurrence(id=1, account_id=ACCT, template_id=1, scheduled_date=TODAY,
                          status="DONE", completed_at=NIGHT))
    db.add(TaskOccurrence(id=2, account_id=ACCT, template_id=1,
                          scheduled_date=TODAY - timedelta(days=1),
                          status="DONE", completed_at=LATE_YESTERDAY))
    db.add(OperationTemplateModel(template_id=1, account_id=ACCT, title="Аренда", rule_id=1,
                                  active_from=TODAY - timedelta(days=30), is_archived=False,
                                  kind="EXPENSE", amount=Decimal("100")))
    db.add(OperationOccurrence(id=1, account_id=ACCT, template_id=1, scheduled_date=TODAY,
                               status="DONE", completed_at=NIGHT))
    db.add(TaskModel(task_id=1, account_id=ACCT, title="Позвонить", status="DONE",
                     due_date=TODAY, completed_at=NIGHT))
    db.flush()
    return db


def _ids(items, kind):
    return {i["id"] for i in items if i["kind"] == kind}


def test_plan_done_today_includes_night_completions(night):
    items = _query_done_today(night, ACCT, TODAY, {})
    assert _ids(items, "task_occ") == {1}
    assert _ids(items, "planned_op") == {1}
    assert _ids(items, "task") == {1}


def test_plan_night_completion_on_due_date_is_not_early(night):
    items = _query_done_today(night, ACCT, TODAY, {})
    task = next(i for i in items if i["kind"] == "task")
    assert task["is_early"] is False


def test_dashboard_done_today_includes_night_completions(night):
    block = DashboardService(night).get_today_block(ACCT, TODAY)
    done = block["done"]
    assert _ids(done, "task_occ") == {1}
    assert _ids(done, "planned_op") == {1}
    assert _ids(done, "task") == {1}
