"""
Tests for XP history service: describe_xp_event and list_recent.
"""
from datetime import datetime, timezone, timedelta

from app.application.xp_history import describe_xp_event, XpHistoryService
from app.infrastructure.db.models import XpEvent


MSK = timezone(timedelta(hours=3))
UTC = timezone.utc


# ---------------------------------------------------------------------------
# describe_xp_event — pure function, no DB
# ---------------------------------------------------------------------------

class TestDescribeXpEvent:
    def test_task_with_title(self):
        assert describe_xp_event("task_completed", title="Купить продукты") == \
            "Закрыта задача: «Купить продукты»"

    def test_task_occurrence_with_title(self):
        assert describe_xp_event("task_occurrence_completed", title="Звонок врачу") == \
            "Закрыта задача: «Звонок врачу»"

    def test_task_without_title(self):
        assert describe_xp_event("task_completed") == "Закрыта задача"

    def test_habit_with_title(self):
        assert describe_xp_event("habit_occurrence_completed", title="Зарядка") == \
            "Выполнена привычка: «Зарядка»"

    def test_habit_without_title(self):
        assert describe_xp_event("habit_occurrence_completed") == "Выполнена привычка"

    def test_transaction_with_description(self):
        assert describe_xp_event("transaction_created", extra="Кофе") == \
            "Добавлена операция: Кофе"

    def test_transaction_without_description(self):
        assert describe_xp_event("transaction_created") == "Добавлена операция"

    def test_goal_achieved(self):
        assert describe_xp_event("goal_achieved") == "Достигнута цель"

    def test_goal_with_title(self):
        assert describe_xp_event("goal_achieved", title="Отпуск") == \
            "Достигнута цель: «Отпуск»"

    def test_unknown_reason_returns_default(self):
        assert describe_xp_event("some_future_event") == "Начисление XP"

    def test_empty_string_reason(self):
        assert describe_xp_event("") == "Начисление XP"

    def test_title_takes_priority_over_extra_for_non_transaction(self):
        # For non-transaction events, title is used, extra is ignored
        result = describe_xp_event("task_completed", title="Задача", extra="ignored")
        assert result == "Закрыта задача: «Задача»"

    def test_extra_is_used_for_transaction_not_title(self):
        # For transactions, extra (description) is used; title is irrelevant
        result = describe_xp_event("transaction_created", title="ignored", extra="Продукты")
        assert result == "Добавлена операция: Продукты"


# ---------------------------------------------------------------------------
# XpHistoryService — DB tests
# ---------------------------------------------------------------------------

def _make_xp_event(db, user_id: int, event_id: int, xp_amount: int,
                   reason: str, created_at: datetime) -> XpEvent:
    """Helper: insert an XpEvent without a corresponding EventLog row."""
    ev = XpEvent(
        id=event_id,
        user_id=user_id,
        source_event_id=event_id,   # no real EventLog row; outerjoin gives None
        xp_amount=xp_amount,
        reason=reason,
        created_at=created_at,
    )
    db.add(ev)
    db.flush()
    return ev


class TestListRecent:
    def test_returns_at_most_limit(self, db_session, sample_account_id):
        uid = sample_account_id
        for i in range(1, 11):
            _make_xp_event(db_session, uid, i, 10, "task_completed",
                           datetime(2026, 2, 1, i, 0, tzinfo=UTC))
        db_session.commit()

        items = XpHistoryService(db_session).list_recent(uid, limit=5)
        assert len(items) == 5

    def test_returns_most_recent_first(self, db_session, sample_account_id):
        uid = sample_account_id
        _make_xp_event(db_session, uid, 1, 10, "task_completed",
                       datetime(2026, 2, 1, 10, 0, tzinfo=UTC))
        _make_xp_event(db_session, uid, 2, 10, "habit_occurrence_completed",
                       datetime(2026, 2, 2, 10, 0, tzinfo=UTC))
        db_session.commit()

        items = XpHistoryService(db_session).list_recent(uid, limit=5)
        # Most recent (habit, Feb 2) should come first
        assert items[0]["reason"] == "habit_occurrence_completed"

    def test_each_item_has_required_keys(self, db_session, sample_account_id):
        uid = sample_account_id
        _make_xp_event(db_session, uid, 1, 10, "task_completed",
                       datetime(2026, 2, 1, tzinfo=UTC))
        db_session.commit()

        items = XpHistoryService(db_session).list_recent(uid, limit=5)
        assert len(items) == 1
        item = items[0]
        assert "created_at" in item
        assert "description" in item
        assert "xp_amount" in item
        assert "reason" in item
        assert item["xp_amount"] == 10
        assert item["description"] == "Закрыта задача"  # no EventLog → no title
