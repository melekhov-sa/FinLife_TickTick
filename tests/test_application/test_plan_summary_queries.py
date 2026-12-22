"""Счётчики Плана (сегодня / неделя / просрочено) и их цена в запросах.

Раньше _compute_summary ходил в базу за шаблоном, привычкой или событием
на каждое дело по отдельности — чем больше дел и незакрытых прошлых
событий, тем медленнее открывался План. Здесь фиксируем:
- точные значения счётчиков на смешанном наборе (архивные шаблоны и
  привычки не считаются, просрочено только событие с ручным закрытием);
- число запросов не зависит от числа дел.
"""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import event

from app.application.plan import _compute_summary
from app.infrastructure.db.models import (
    CalendarEventModel, EventOccurrenceModel,
    HabitModel, HabitOccurrence,
    OperationOccurrence, OperationTemplateModel,
    RecurrenceRuleModel, TaskOccurrence, TaskTemplateModel,
)

TODAY = date(2026, 2, 14)
YESTERDAY = TODAY - timedelta(days=1)
TOMORROW = TODAY + timedelta(days=1)
ACCT = 1


def _rule(db, rule_id):
    db.add(RecurrenceRuleModel(
        rule_id=rule_id, account_id=ACCT, freq="DAILY", interval=1,
        start_date=TODAY - timedelta(days=30),
    ))


def _task_tmpl(db, tid, archived):
    db.add(TaskTemplateModel(
        template_id=tid, account_id=ACCT, title=f"T{tid}", rule_id=1,
        active_from=TODAY - timedelta(days=30), is_archived=archived,
    ))


def _task_occ(db, oid, tid, d):
    db.add(TaskOccurrence(id=oid, account_id=ACCT, template_id=tid,
                          scheduled_date=d, status="ACTIVE"))


def _op_tmpl(db, tid, archived):
    db.add(OperationTemplateModel(
        template_id=tid, account_id=ACCT, title=f"O{tid}", rule_id=1,
        active_from=TODAY - timedelta(days=30), is_archived=archived,
        kind="EXPENSE", amount=Decimal("100"),
    ))


def _op_occ(db, oid, tid, d):
    db.add(OperationOccurrence(id=oid, account_id=ACCT, template_id=tid,
                               scheduled_date=d, status="ACTIVE"))


def _habit(db, hid, archived):
    db.add(HabitModel(
        habit_id=hid, account_id=ACCT, title=f"H{hid}", rule_id=1,
        active_from=TODAY - timedelta(days=30), is_archived=archived, level=1,
        current_streak=0, best_streak=0, done_count_30d=0,
    ))


def _habit_occ(db, oid, hid, d):
    db.add(HabitOccurrence(id=oid, account_id=ACCT, habit_id=hid,
                           scheduled_date=d, status="ACTIVE"))


def _event(db, eid, mode, active=True):
    db.add(CalendarEventModel(
        event_id=eid, account_id=ACCT, title=f"E{eid}", category_id=1,
        is_active=active, completion_mode=mode,
    ))


def _event_occ(db, oid, eid, d):
    db.add(EventOccurrenceModel(
        id=oid, account_id=ACCT, event_id=eid, start_date=d,
        is_cancelled=False, is_completed=False, source="manual",
    ))


@pytest.fixture
def mixed(db_session):
    db = db_session
    _rule(db, 1)
    # Задачи: шаблоны 1 и 3 живые, 2 в архиве
    _task_tmpl(db, 1, False)
    _task_tmpl(db, 2, True)
    _task_tmpl(db, 3, False)
    _task_occ(db, 1, 1, TODAY)
    _task_occ(db, 2, 3, TODAY)
    _task_occ(db, 3, 2, TODAY)
    _task_occ(db, 4, 1, TOMORROW)
    _task_occ(db, 5, 2, TOMORROW)
    _task_occ(db, 6, 1, YESTERDAY)
    _task_occ(db, 7, 2, YESTERDAY)
    # Операции: шаблон 1 живой, 2 в архиве
    _op_tmpl(db, 1, False)
    _op_tmpl(db, 2, True)
    _op_occ(db, 1, 1, TODAY)
    _op_occ(db, 2, 2, TODAY)
    _op_occ(db, 3, 1, TOMORROW)
    _op_occ(db, 4, 1, YESTERDAY)
    _op_occ(db, 5, 2, YESTERDAY)
    # Привычки: 1 живая, 2 в архиве
    _habit(db, 1, False)
    _habit(db, 2, True)
    _habit_occ(db, 1, 1, TODAY)
    _habit_occ(db, 2, 2, TODAY)
    # Прошлые незакрытые события: ручное активное — просрочено;
    # ручное выключенное и автозакрываемое — нет.
    _event(db, 1, "manual")
    _event(db, 2, "manual", active=False)
    _event(db, 3, "end_of_day")
    _event_occ(db, 1, 1, YESTERDAY)
    _event_occ(db, 2, 2, YESTERDAY)
    _event_occ(db, 3, 3, YESTERDAY)
    db.flush()
    return db


def test_counts_skip_archived_and_auto_closed(mixed):
    s = _compute_summary(mixed, ACCT, TODAY, {})
    # сегодня: 2 задачи + 1 операция + 1 привычка
    assert s["today_count"] == 4
    # неделя: задачи 2+1, операции 1+1, привычка 1
    assert s["week_count"] == 6
    # просрочено: задача 1 + операция 1 + ручное событие 1
    assert s["overdue_count"] == 3
    assert s["done_today_count"] == 0


def _count_queries(db, fn):
    n = 0

    def before(*_args, **_kwargs):
        nonlocal n
        n += 1

    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", before)
    try:
        fn()
    finally:
        event.remove(engine, "before_cursor_execute", before)
    return n


def test_query_count_does_not_grow_with_items(mixed):
    db = mixed
    base = _count_queries(db, lambda: _compute_summary(db, ACCT, TODAY, {}))

    # Ещё по 15 дел каждого вида — с новыми шаблонами, привычками, событиями
    for i in range(100, 115):
        _task_tmpl(db, i, False)
        _task_occ(db, i, i, TODAY)
        _task_occ(db, i + 100, i, YESTERDAY)
        _op_tmpl(db, i, False)
        _op_occ(db, i, i, TOMORROW)
        _op_occ(db, i + 100, i, YESTERDAY)
        _habit(db, i, False)
        _habit_occ(db, i, i, TODAY)
        _event(db, i, "manual")
        _event_occ(db, i, i, YESTERDAY)
    db.flush()

    grown = _count_queries(db, lambda: _compute_summary(db, ACCT, TODAY, {}))
    assert grown == base, f"запросов стало {grown} вместо {base}"

    s = _compute_summary(db, ACCT, TODAY, {})
    assert s["today_count"] == 4 + 15 + 15
    assert s["overdue_count"] == 3 + 15 + 15 + 15


def _add_batch(db, start, n=15):
    for i in range(start, start + n):
        _task_tmpl(db, i, False)
        _task_occ(db, i, i, TODAY)
        _task_occ(db, i + 1000, i, YESTERDAY)
        _op_tmpl(db, i, False)
        _op_occ(db, i, i, TOMORROW)
        _op_occ(db, i + 1000, i, YESTERDAY)
        _habit(db, i, False)
        _habit_occ(db, i, i, TODAY)
        _event(db, i, "manual")
        _event_occ(db, i, i, YESTERDAY)
        _event_occ(db, i + 1000, i, TOMORROW)
    db.flush()


@pytest.mark.parametrize("tab", ["active", "done", "archive"])
def test_whole_plan_view_query_count_does_not_grow(mixed, tab):
    """Весь План, не только счётчики: шаблоны, привычки и события
    догружаются пачкой, а не по одному на дело. Сравниваем 15 и 30
    дополнительных дел каждого вида — оба набора непустые во всех
    разделах, так что разница могла бы взяться только из N+1."""
    from app.application.plan import build_plan_view

    db = mixed
    run = lambda: build_plan_view(db, ACCT, TODAY, tab=tab, range_days=14)  # noqa: E731
    _add_batch(db, 100)
    with_15 = _count_queries(db, run)
    _add_batch(db, 200)
    with_30 = _count_queries(db, run)
    assert with_30 == with_15, f"{tab}: запросов стало {with_30} вместо {with_15}"
