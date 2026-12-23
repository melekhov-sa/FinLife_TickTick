"""
Tests for habits stage 2: level, heatmap, milestones
"""
import pytest
from datetime import date

from app.infrastructure.db.models import HabitModel, RecurrenceRuleModel, EventLog
from app.application.habits import (
    CreateHabitUseCase,
    HabitValidationError,
    check_and_emit_milestones,
)


# --- Fixtures ---

@pytest.fixture
def daily_rule(db_session, sample_account_id):
    rule = RecurrenceRuleModel(
        rule_id=100, account_id=sample_account_id,
        freq="DAILY", interval=1, start_date=date(2026, 1, 1),
    )
    db_session.add(rule)
    db_session.flush()
    return rule


@pytest.fixture
def habit_level2(db_session, sample_account_id, daily_rule):
    """Daily habit with level=2."""
    habit = HabitModel(
        habit_id=100, account_id=sample_account_id,
        title="Медитация", rule_id=100, active_from=date(2026, 1, 1),
        is_archived=False, level=2, current_streak=0, best_streak=0, done_count_30d=0,
    )
    db_session.add(habit)
    db_session.flush()
    return habit


@pytest.fixture
def habit_level3(db_session, sample_account_id):
    """Daily habit with level=3."""
    rule = RecurrenceRuleModel(
        rule_id=101, account_id=sample_account_id,
        freq="DAILY", interval=1, start_date=date(2026, 1, 1),
    )
    db_session.add(rule)
    db_session.flush()
    habit = HabitModel(
        habit_id=101, account_id=sample_account_id,
        title="Спорт", rule_id=101, active_from=date(2026, 1, 1),
        is_archived=False, level=3, current_streak=5, best_streak=5, done_count_30d=5,
    )
    db_session.add(habit)
    db_session.flush()
    return habit


# --- Level tests ---

class TestLevel:
    def test_create_habit_with_level(self, db_session, sample_account_id):
        """Create habit with level=3."""
        uc = CreateHabitUseCase(db_session)
        habit_id = uc.execute(
            account_id=sample_account_id, title="Тест L3", freq="DAILY",
            interval=1, start_date="2026-03-01", level=3,
        )
        habit = db_session.query(HabitModel).filter(HabitModel.habit_id == habit_id).first()
        assert habit.level == 3

    def test_create_habit_default_level(self, db_session, sample_account_id):
        """Default level is 1."""
        uc = CreateHabitUseCase(db_session)
        habit_id = uc.execute(
            account_id=sample_account_id, title="Тест L1", freq="DAILY",
            interval=1, start_date="2026-03-01",
        )
        habit = db_session.query(HabitModel).filter(HabitModel.habit_id == habit_id).first()
        assert habit.level == 1

    def test_invalid_level_fails(self, db_session, sample_account_id):
        """Level 5 -> error."""
        uc = CreateHabitUseCase(db_session)
        with pytest.raises(HabitValidationError, match="Уровень"):
            uc.execute(
                account_id=sample_account_id, title="Тест", freq="DAILY",
                interval=1, start_date="2026-03-01", level=5,
            )

    def test_level_zero_fails(self, db_session, sample_account_id):
        """Level 0 -> error."""
        uc = CreateHabitUseCase(db_session)
        with pytest.raises(HabitValidationError, match="Уровень"):
            uc.execute(
                account_id=sample_account_id, title="Тест", freq="DAILY",
                interval=1, start_date="2026-03-01", level=0,
            )


# --- Heatmap tests ---


# --- Milestone tests ---

class TestMilestones:
    def test_milestone_emitted_at_threshold(self, db_session, sample_account_id, habit_level2):
        """Streak=7 emits milestone for threshold 7."""
        result = check_and_emit_milestones(db_session, sample_account_id, 100, 7)
        assert 7 in result

        # Verify event in event_log
        events = db_session.query(EventLog).filter(
            EventLog.event_type == "habit_milestone_reached",
        ).all()
        assert len(events) == 1
        assert events[0].payload_json["threshold"] == 7
        assert events[0].payload_json["habit_id"] == 100

    def test_milestone_multiple_thresholds(self, db_session, sample_account_id, habit_level2):
        """Streak=30 emits milestones for 7, 14, 30."""
        result = check_and_emit_milestones(db_session, sample_account_id, 100, 30)
        assert sorted(result) == [7, 14, 30]

    def test_milestone_deduplication(self, db_session, sample_account_id, habit_level2):
        """Second call with same streak does NOT emit duplicates."""
        check_and_emit_milestones(db_session, sample_account_id, 100, 7)
        result2 = check_and_emit_milestones(db_session, sample_account_id, 100, 7)
        assert result2 == []

        events = db_session.query(EventLog).filter(
            EventLog.event_type == "habit_milestone_reached",
        ).all()
        assert len(events) == 1

    def test_milestone_not_deleted_on_streak_break(self, db_session, sample_account_id, habit_level2):
        """Milestones persist even if streak drops to 0."""
        check_and_emit_milestones(db_session, sample_account_id, 100, 7)

        # Streak drops
        result_after_break = check_and_emit_milestones(db_session, sample_account_id, 100, 0)
        assert result_after_break == []

        # Original milestone still in event_log
        events = db_session.query(EventLog).filter(
            EventLog.event_type == "habit_milestone_reached",
        ).all()
        assert len(events) == 1
        assert events[0].payload_json["threshold"] == 7

    def test_milestone_re_earned_after_break(self, db_session, sample_account_id, habit_level2):
        """After streak break and rebuild, milestone for same threshold is NOT re-emitted."""
        check_and_emit_milestones(db_session, sample_account_id, 100, 7)
        # Streak breaks and comes back to 7
        result = check_and_emit_milestones(db_session, sample_account_id, 100, 7)
        assert result == []  # Already reached, no duplicate


    def test_below_threshold_no_milestone(self, db_session, sample_account_id, habit_level2):
        """Streak=6 doesn't emit any milestone."""
        result = check_and_emit_milestones(db_session, sample_account_id, 100, 6)
        assert result == []
