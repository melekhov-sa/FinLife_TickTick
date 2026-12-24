"""
Tests for Budget use cases (план/факт месяца — test_budget_summary.py).
"""
import pytest
from datetime import datetime
from decimal import Decimal

from app.infrastructure.db.models import (
    BudgetMonth, BudgetLine, CategoryInfo,
)
from app.application.budget import (
    EnsureBudgetMonthUseCase, SetBudgetLineUseCase, SaveBudgetPlanUseCase,
    CreateBudgetVariantUseCase,
    BudgetValidationError,
)


_NOW = datetime(2026, 2, 14, 12, 0, 0)


@pytest.fixture
def setup_categories(db_session, sample_account_id):
    """Create basic financial categories."""
    cats = [
        CategoryInfo(
            category_id=1, account_id=sample_account_id,
            title="Зарплата", category_type="INCOME",
            is_archived=False, is_system=False, sort_order=0,
            created_at=_NOW,
        ),
        CategoryInfo(
            category_id=2, account_id=sample_account_id,
            title="Фриланс", category_type="INCOME",
            is_archived=False, is_system=False, sort_order=1,
            created_at=_NOW,
        ),
        CategoryInfo(
            category_id=3, account_id=sample_account_id,
            title="Еда", category_type="EXPENSE",
            is_archived=False, is_system=False, sort_order=0,
            created_at=_NOW,
        ),
        CategoryInfo(
            category_id=4, account_id=sample_account_id,
            title="Транспорт", category_type="EXPENSE",
            is_archived=False, is_system=False, sort_order=1,
            created_at=_NOW,
        ),
        CategoryInfo(
            category_id=90, account_id=sample_account_id,
            title="Прочие доходы", category_type="INCOME",
            is_archived=False, is_system=True, sort_order=99,
            created_at=_NOW,
        ),
        CategoryInfo(
            category_id=91, account_id=sample_account_id,
            title="Прочие расходы", category_type="EXPENSE",
            is_archived=False, is_system=True, sort_order=99,
            created_at=_NOW,
        ),
    ]
    db_session.add_all(cats)
    db_session.flush()
    return cats


class TestEnsureBudgetMonth:
    def test_creates_new_month(self, db_session, sample_account_id):
        uc = EnsureBudgetMonthUseCase(db_session)
        mid = uc.execute(sample_account_id, 2026, 2)

        assert mid > 0
        bm = db_session.query(BudgetMonth).filter(BudgetMonth.id == mid).first()
        assert bm is not None
        assert bm.year == 2026
        assert bm.month == 2
        assert bm.account_id == sample_account_id

    def test_returns_existing_month(self, db_session, sample_account_id):
        uc = EnsureBudgetMonthUseCase(db_session)
        mid1 = uc.execute(sample_account_id, 2026, 3)
        mid2 = uc.execute(sample_account_id, 2026, 3)

        assert mid1 == mid2

        count = db_session.query(BudgetMonth).filter(
            BudgetMonth.account_id == sample_account_id,
            BudgetMonth.year == 2026,
            BudgetMonth.month == 3,
        ).count()
        assert count == 1


class TestSetBudgetLine:
    def test_set_plan_creates_line(self, db_session, sample_account_id):
        uc_month = EnsureBudgetMonthUseCase(db_session)
        mid = uc_month.execute(sample_account_id, 2026, 2)

        uc = SetBudgetLineUseCase(db_session)
        uc.execute(sample_account_id, mid, category_id=1, kind="INCOME", plan_amount="50000")

        line = db_session.query(BudgetLine).filter(
            BudgetLine.budget_month_id == mid,
            BudgetLine.category_id == 1,
            BudgetLine.kind == "INCOME",
        ).first()
        assert line is not None
        assert line.plan_amount == Decimal("50000")

    def test_set_plan_updates_existing(self, db_session, sample_account_id):
        uc_month = EnsureBudgetMonthUseCase(db_session)
        mid = uc_month.execute(sample_account_id, 2026, 2)

        uc = SetBudgetLineUseCase(db_session)
        uc.execute(sample_account_id, mid, category_id=1, kind="INCOME", plan_amount="50000")
        uc.execute(sample_account_id, mid, category_id=1, kind="INCOME", plan_amount="60000")

        lines = db_session.query(BudgetLine).filter(
            BudgetLine.budget_month_id == mid,
            BudgetLine.category_id == 1,
            BudgetLine.kind == "INCOME",
        ).all()
        assert len(lines) == 1
        assert lines[0].plan_amount == Decimal("60000")

    def test_negative_plan_fails(self, db_session, sample_account_id):
        uc_month = EnsureBudgetMonthUseCase(db_session)
        mid = uc_month.execute(sample_account_id, 2026, 2)

        uc = SetBudgetLineUseCase(db_session)
        with pytest.raises(BudgetValidationError, match="plan_amount must be >= 0"):
            uc.execute(sample_account_id, mid, category_id=1, kind="INCOME", plan_amount="-100")

    def test_invalid_kind_fails(self, db_session, sample_account_id):
        uc_month = EnsureBudgetMonthUseCase(db_session)
        mid = uc_month.execute(sample_account_id, 2026, 2)

        uc = SetBudgetLineUseCase(db_session)
        with pytest.raises(BudgetValidationError, match="kind must be INCOME or EXPENSE"):
            uc.execute(sample_account_id, mid, category_id=1, kind="TRANSFER", plan_amount="100")


# ===========================================================================
# Budget Variant — granularity restrictions
# ===========================================================================


class TestAllowedGranularities:
    """Unit tests for get_allowed_granularities and clamp_granularity."""

    def test_base_month_allows_month_and_year(self):
        from app.application.budget import get_allowed_granularities
        assert get_allowed_granularities("MONTH") == ["month", "year"]

    def test_base_week_allows_week_month_year(self):
        from app.application.budget import get_allowed_granularities
        assert get_allowed_granularities("WEEK") == ["week", "month", "year"]

    def test_base_day_allows_all(self):
        from app.application.budget import get_allowed_granularities
        assert get_allowed_granularities("DAY") == ["day", "week", "month", "year"]

    def test_base_year_allows_year_only(self):
        from app.application.budget import get_allowed_granularities
        assert get_allowed_granularities("YEAR") == ["year"]

    def test_unknown_base_defaults_to_month(self):
        from app.application.budget import get_allowed_granularities
        assert get_allowed_granularities("INVALID") == ["month", "year"]

    def test_clamp_finer_grain_to_base(self):
        from app.application.budget import clamp_granularity
        assert clamp_granularity("day", "MONTH") == "month"
        assert clamp_granularity("week", "MONTH") == "month"

    def test_clamp_allowed_grain_unchanged(self):
        from app.application.budget import clamp_granularity
        assert clamp_granularity("month", "MONTH") == "month"
        assert clamp_granularity("year", "MONTH") == "year"

    def test_clamp_case_insensitive(self):
        from app.application.budget import clamp_granularity
        assert clamp_granularity("YEAR", "month") == "year"
        assert clamp_granularity("Month", "MONTH") == "month"


class TestCreateBudgetVariant:
    """Tests for CreateBudgetVariantUseCase."""

    def test_creates_variant(self, db_session, sample_account_id):
        from app.application.budget import CreateBudgetVariantUseCase
        variant = CreateBudgetVariantUseCase(db_session).execute(
            account_id=sample_account_id,
            name="Тестовый бюджет",
            base_granularity="MONTH",
        )
        assert variant.account_id == sample_account_id
        assert variant.name == "Тестовый бюджет"
        assert variant.base_granularity == "MONTH"
        assert variant.is_archived is False
        assert variant.week_starts_on == 1

    def test_empty_name_raises(self, db_session, sample_account_id):
        from app.application.budget import CreateBudgetVariantUseCase, BudgetValidationError
        import pytest
        with pytest.raises(BudgetValidationError):
            CreateBudgetVariantUseCase(db_session).execute(
                account_id=sample_account_id, name="",
            )

    def test_invalid_granularity_raises(self, db_session, sample_account_id):
        from app.application.budget import CreateBudgetVariantUseCase, BudgetValidationError
        import pytest
        with pytest.raises(BudgetValidationError):
            CreateBudgetVariantUseCase(db_session).execute(
                account_id=sample_account_id, name="Test", base_granularity="INVALID",
            )

    def test_multiple_variants_allowed(self, db_session, sample_account_id):
        from app.application.budget import CreateBudgetVariantUseCase
        v1 = CreateBudgetVariantUseCase(db_session).execute(
            account_id=sample_account_id, name="Бюджет 1",
        )
        v2 = CreateBudgetVariantUseCase(db_session).execute(
            account_id=sample_account_id, name="Бюджет 2",
        )
        assert v1.id != v2.id


class TestGetActiveVariant:
    """Tests for get_active_variant helper."""

    def test_returns_none_when_no_variants(self, db_session, sample_account_id):
        from app.application.budget import get_active_variant
        assert get_active_variant(db_session, sample_account_id) is None

    def test_returns_first_non_archived(self, db_session, sample_account_id):
        from app.application.budget import get_active_variant, CreateBudgetVariantUseCase
        v1 = CreateBudgetVariantUseCase(db_session).execute(
            account_id=sample_account_id, name="First",
        )
        CreateBudgetVariantUseCase(db_session).execute(
            account_id=sample_account_id, name="Second",
        )
        db_session.flush()
        result = get_active_variant(db_session, sample_account_id)
        assert result.id == v1.id  # first by created_at

    def test_by_id(self, db_session, sample_account_id):
        from app.application.budget import get_active_variant, CreateBudgetVariantUseCase
        CreateBudgetVariantUseCase(db_session).execute(
            account_id=sample_account_id, name="First",
        )
        v2 = CreateBudgetVariantUseCase(db_session).execute(
            account_id=sample_account_id, name="Second",
        )
        db_session.flush()
        result = get_active_variant(db_session, sample_account_id, variant_id=v2.id)
        assert result.id == v2.id


class TestBatchSavePlanOptimized:
    """Tests for the batch-optimized SaveBudgetPlanUseCase."""

    def test_batch_save_creates_lines(self, db_session, sample_account_id, setup_categories):
        variant = CreateBudgetVariantUseCase(db_session).execute(
            account_id=sample_account_id, name="Main",
        )
        db_session.flush()

        SaveBudgetPlanUseCase(db_session).execute(
            account_id=sample_account_id, year=2026, month=1,
            lines=[
                {"category_id": 1, "kind": "INCOME", "plan_amount": "100000"},
                {"category_id": 3, "kind": "EXPENSE", "plan_amount": "50000"},
                {"category_id": 4, "kind": "EXPENSE", "plan_amount": "20000"},
            ],
            budget_variant_id=variant.id,
        )

        bm = db_session.query(BudgetMonth).filter(
            BudgetMonth.account_id == sample_account_id,
            BudgetMonth.year == 2026,
            BudgetMonth.month == 1,
        ).first()
        lines = db_session.query(BudgetLine).filter(
            BudgetLine.budget_month_id == bm.id,
        ).all()
        assert len(lines) == 3

    def test_batch_save_updates_existing(self, db_session, sample_account_id, setup_categories):
        variant = CreateBudgetVariantUseCase(db_session).execute(
            account_id=sample_account_id, name="Main",
        )
        db_session.flush()

        # First save
        SaveBudgetPlanUseCase(db_session).execute(
            account_id=sample_account_id, year=2026, month=1,
            lines=[{"category_id": 1, "kind": "INCOME", "plan_amount": "100000"}],
            budget_variant_id=variant.id,
        )

        # Second save with updated amount
        SaveBudgetPlanUseCase(db_session).execute(
            account_id=sample_account_id, year=2026, month=1,
            lines=[{"category_id": 1, "kind": "INCOME", "plan_amount": "150000"}],
            budget_variant_id=variant.id,
        )

        bm = db_session.query(BudgetMonth).filter(
            BudgetMonth.account_id == sample_account_id,
            BudgetMonth.year == 2026,
            BudgetMonth.month == 1,
        ).first()
        line = db_session.query(BudgetLine).filter(
            BudgetLine.budget_month_id == bm.id,
            BudgetLine.category_id == 1,
        ).first()
        assert line.plan_amount == Decimal("150000")

    def test_batch_save_skips_zero_no_existing(self, db_session, sample_account_id, setup_categories):
        variant = CreateBudgetVariantUseCase(db_session).execute(
            account_id=sample_account_id, name="Main",
        )
        db_session.flush()

        SaveBudgetPlanUseCase(db_session).execute(
            account_id=sample_account_id, year=2026, month=1,
            lines=[{"category_id": 1, "kind": "INCOME", "plan_amount": "0"}],
            budget_variant_id=variant.id,
        )

        bm = db_session.query(BudgetMonth).filter(
            BudgetMonth.account_id == sample_account_id,
            BudgetMonth.year == 2026,
            BudgetMonth.month == 1,
        ).first()
        # Month is created but no line should exist
        if bm:
            lines = db_session.query(BudgetLine).filter(
                BudgetLine.budget_month_id == bm.id,
            ).all()
            assert len(lines) == 0


class TestMatrixPlanBreakdown:
    """Tests for plan_manual/plan_planned breakdown in matrix cells."""

    def test_cell_has_plan_breakdown(self, db_session, sample_account_id, setup_categories):
        from app.application.budget_matrix import BudgetMatrixService
        variant = CreateBudgetVariantUseCase(db_session).execute(
            account_id=sample_account_id, name="Main",
        )
        db_session.flush()

        # Set manual plan
        SaveBudgetPlanUseCase(db_session).execute(
            account_id=sample_account_id, year=2026, month=2,
            lines=[{"category_id": 1, "kind": "INCOME", "plan_amount": "100000"}],
            budget_variant_id=variant.id,
        )

        view = BudgetMatrixService(db_session).build(
            account_id=sample_account_id,
            grain="month",
            range_count=1,
            anchor_year=2026,
            anchor_month=2,
            budget_variant_id=variant.id,
        )

        # Find the income row for category 1
        row = next(r for r in view["income_rows"] if r["category_id"] == 1)
        cell = row["cells"][0]
        assert "plan_manual" in cell
        assert "plan_planned" in cell
        assert cell["plan_manual"] == Decimal("100000")
        assert cell["plan_planned"] == Decimal("0")
        assert cell["plan"] == Decimal("100000")
