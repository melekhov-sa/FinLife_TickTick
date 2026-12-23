"""
OccurrenceGenerator зовётся на каждой загрузке дашборда. Правила и уже
созданные даты он грузит пачкой на тип, поэтому число SQL-запросов не
должно зависеть от числа привычек/шаблонов/событий.
"""
from datetime import time, timedelta
from decimal import Decimal

from sqlalchemy import event

from app.application.occurrence_generator import OccurrenceGenerator
from app.infrastructure.db.models import (
    CalendarEventModel,
    EventDefaultReminderModel,
    EventReminderModel,
    HabitModel,
    HabitOccurrence,
    OperationTemplateModel,
    RecurrenceRuleModel,
    TaskTemplateModel,
)
from app.utils.clock import today_local

ACCT = 11
TODAY = today_local()
WEEKDAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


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


def _seed(db, start, n):
    """n штук каждого типа; у каждого своё недельное правило."""
    for i in range(start, start + n):
        db.add(RecurrenceRuleModel(
            rule_id=i, account_id=ACCT, freq="WEEKLY", interval=1,
            start_date=TODAY - timedelta(days=14), by_weekday=WEEKDAYS[i % 7],
        ))
        db.add(HabitModel(
            habit_id=i, account_id=ACCT, title=f"H{i}", rule_id=i,
            active_from=TODAY - timedelta(days=14), is_archived=False, level=1,
            current_streak=0, best_streak=0, done_count_30d=0,
        ))
        db.add(TaskTemplateModel(
            template_id=i, account_id=ACCT, title=f"T{i}", rule_id=i,
            active_from=TODAY - timedelta(days=14), is_archived=False,
        ))
        db.add(OperationTemplateModel(
            template_id=i, account_id=ACCT, title=f"O{i}", rule_id=i,
            active_from=TODAY - timedelta(days=14), is_archived=False,
            kind="EXPENSE", amount=Decimal("100"),
        ))
        db.add(CalendarEventModel(
            event_id=i, account_id=ACCT, title=f"E{i}", category_id=1,
            repeat_rule_id=i, is_active=True, completion_mode="manual",
            default_start_time=time(9, 0),
        ))
        db.add(EventDefaultReminderModel(
            event_id=i, channel="ui", mode="offset", offset_minutes=15, is_enabled=True,
        ))
    db.commit()


def _steady_state_queries(db):
    """Запросы повторного прогона, когда всё уже создано (как на дашборде)."""
    gen = OccurrenceGenerator(db)
    gen.generate_all(ACCT)
    return _count_queries(db, lambda: gen.generate_all(ACCT))


def test_steady_state_query_count_does_not_grow(db_session):
    _seed(db_session, 1, 3)
    few = _steady_state_queries(db_session)

    _seed(db_session, 100, 20)
    many = _steady_state_queries(db_session)

    assert few > 0
    assert many == few, f"3 шаблона → {few} запросов, 23 → {many}"


def test_generation_still_fills_window_and_copies_reminders(db_session):
    _seed(db_session, 1, 2)
    counts = OccurrenceGenerator(db_session).generate_all(ACCT)

    assert counts["habits"] > 0 and counts["tasks"] > 0
    assert counts["operations"] > 0 and counts["events"] > 0
    # повторный прогон ничего не дублирует
    assert OccurrenceGenerator(db_session).generate_all(ACCT) == {
        "habits": 0, "tasks": 0, "operations": 0, "events": 0,
    }
    # у каждого созданного события — копия напоминания по умолчанию
    assert db_session.query(EventReminderModel).count() == counts["events"]
    # даты привычки — только её дни недели
    for occ in db_session.query(HabitOccurrence).filter(HabitOccurrence.habit_id == 1):
        assert occ.scheduled_date.weekday() == 1
