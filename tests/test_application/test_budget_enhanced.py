"""
Порядок строк бюджета (позиции). План/факт месяца — test_budget_summary.py,
разные масштабы — test_budget_matrix.py.
"""
import pytest
from datetime import datetime

from app.infrastructure.db.models import BudgetLine, CategoryInfo
from app.application.budget import (
    EnsureBudgetMonthUseCase, SetBudgetLineUseCase,
    ensure_budget_positions,
)


_NOW = datetime(2026, 2, 14, 12, 0, 0)
ACCOUNT = 1


@pytest.fixture
def setup_categories(db_session):
    """Create basic financial categories."""
    cats = [
        CategoryInfo(
            category_id=1, account_id=ACCOUNT,
            title="Зарплата", category_type="INCOME",
            is_archived=False, is_system=False, sort_order=0,
            created_at=_NOW,
        ),
        CategoryInfo(
            category_id=2, account_id=ACCOUNT,
            title="Фриланс", category_type="INCOME",
            is_archived=False, is_system=False, sort_order=1,
            created_at=_NOW,
        ),
        CategoryInfo(
            category_id=3, account_id=ACCOUNT,
            title="Еда", category_type="EXPENSE",
            is_archived=False, is_system=False, sort_order=0,
            created_at=_NOW,
        ),
        CategoryInfo(
            category_id=4, account_id=ACCOUNT,
            title="Транспорт", category_type="EXPENSE",
            is_archived=False, is_system=False, sort_order=1,
            created_at=_NOW,
        ),
        CategoryInfo(
            category_id=90, account_id=ACCOUNT,
            title="Прочие доходы", category_type="INCOME",
            is_archived=False, is_system=True, sort_order=99,
            created_at=_NOW,
        ),
        CategoryInfo(
            category_id=91, account_id=ACCOUNT,
            title="Прочие расходы", category_type="EXPENSE",
            is_archived=False, is_system=True, sort_order=99,
            created_at=_NOW,
        ),
    ]
    db_session.add_all(cats)
    db_session.flush()
    return cats


# ===========================================================================
# Ordering tests
# ===========================================================================

class TestOrdering:
    def _setup_lines(self, db_session, setup_categories):
        mid = EnsureBudgetMonthUseCase(db_session).execute(ACCOUNT, 2026, 2)
        SetBudgetLineUseCase(db_session).execute(ACCOUNT, mid, 3, "EXPENSE", "20000")
        SetBudgetLineUseCase(db_session).execute(ACCOUNT, mid, 4, "EXPENSE", "5000")
        return mid

    def test_position_initial_assignment(self, db_session, setup_categories):
        """First access auto-assigns sequential positions."""
        mid = self._setup_lines(db_session, setup_categories)

        ensure_budget_positions(db_session, mid, "EXPENSE")

        lines = db_session.query(BudgetLine).filter(
            BudgetLine.budget_month_id == mid,
            BudgetLine.kind == "EXPENSE",
        ).order_by(BudgetLine.position).all()

        positions = [l.position for l in lines]
        assert positions == [1, 2]
