"""
Tests for habit use cases: toggle, streak, today filter, validation
"""
import pytest
from datetime import date, timedelta

from app.infrastructure.db.models import HabitModel, HabitOccurrence, RecurrenceRuleModel
from app.application.habits import (
    CreateHabitUseCase,
    HabitValidationError,
)


# --- Fixtures ---

@pytest.fixture
def daily_habit(db_session, sample_account_id):
    """Create a daily habit with recurrence rule and occurrences for last 20 days."""
    rule = RecurrenceRuleModel(
        rule_id=1, account_id=sample_account_id,
        freq="DAILY", interval=1, start_date=date(2026, 1, 1),
    )
    db_session.add(rule)
    db_session.flush()

    habit = HabitModel(
        habit_id=1, account_id=sample_account_id,
        title="Зарядка", rule_id=1, active_from=date(2026, 1, 1),
        is_archived=False, current_streak=0, best_streak=0, done_count_30d=0,
    )
    db_session.add(habit)
    db_session.flush()

    today = date(2026, 2, 14)
    for i in range(20):
        d = today - timedelta(days=i)
        db_session.add(HabitOccurrence(
            account_id=sample_account_id, habit_id=1,
            scheduled_date=d, status="ACTIVE",
        ))
    db_session.flush()
    return habit


@pytest.fixture
def weekly_habit(db_session, sample_account_id):
    """Create a weekly habit (MO,WE,FR) with occurrences."""
    rule = RecurrenceRuleModel(
        rule_id=2, account_id=sample_account_id,
        freq="WEEKLY", interval=1, start_date=date(2026, 1, 1),
        by_weekday="MO,WE,FR",
    )
    db_session.add(rule)
    db_session.flush()

    habit = HabitModel(
        habit_id=2, account_id=sample_account_id,
        title="Бег", rule_id=2, active_from=date(2026, 1, 1),
        is_archived=False, current_streak=0, best_streak=0, done_count_30d=0,
    )
    db_session.add(habit)
    db_session.flush()

    # 2026-02-14 is Saturday -> not a MO/WE/FR day
    # Add some occurrences on MO/WE/FR
    for d in [date(2026, 2, 9), date(2026, 2, 11), date(2026, 2, 13)]:  # Mon, Wed, Fri
        db_session.add(HabitOccurrence(
            account_id=sample_account_id, habit_id=2,
            scheduled_date=d, status="ACTIVE",
        ))
    db_session.flush()
    return habit


# --- Toggle tests ---


# --- Today filter tests ---


# --- Analytics tests ---


# --- Grid tests ---


# --- Validation tests ---

class TestCreateValidation:
    def test_empty_title_fails(self, db_session, sample_account_id):
        """Empty title -> error."""
        uc = CreateHabitUseCase(db_session)
        with pytest.raises(HabitValidationError, match="пустым"):
            uc.execute(
                account_id=sample_account_id, title="  ", freq="DAILY",
                interval=1, start_date="2026-03-01",
            )

    def test_weekly_without_days_fails(self, db_session, sample_account_id):
        """WEEKLY without weekdays -> error."""
        uc = CreateHabitUseCase(db_session)
        with pytest.raises(HabitValidationError, match="день недели"):
            uc.execute(
                account_id=sample_account_id, title="Тест", freq="WEEKLY",
                interval=1, start_date="2026-03-01", by_weekday=None,
            )

    def test_monthly_invalid_day_fails(self, db_session, sample_account_id):
        """MONTHLY with day > 31 -> error."""
        uc = CreateHabitUseCase(db_session)
        with pytest.raises(HabitValidationError, match="День месяца"):
            uc.execute(
                account_id=sample_account_id, title="Тест", freq="MONTHLY",
                interval=1, start_date="2026-03-01", by_monthday=32,
            )


# --- Unarchive tests ---

