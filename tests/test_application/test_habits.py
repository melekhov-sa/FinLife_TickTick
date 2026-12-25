"""
Tests for habit use cases: toggle, streak, today filter, validation
"""
import pytest

from app.application.habits import (
    CreateHabitUseCase,
    HabitValidationError,
)


# --- Fixtures ---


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

