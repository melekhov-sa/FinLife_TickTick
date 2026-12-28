"""Бюджет по половинам: разбивка плана статьи на 1-ю и 2-ю части.

Хранится одно число — сумма 1-й части (budget_lines.plan_part1); NULL —
статья не разбита. Пишется событием budget_line_split_set, как и план.
"""
from datetime import datetime
from decimal import Decimal

import pytest

from app.application.budget import (
    BudgetValidationError,
    EnsureBudgetMonthUseCase,
    SetBudgetLineUseCase,
    SetBudgetSplitUseCase,
)
from app.application.budget_matrix import BudgetMatrixService
from app.infrastructure.db.models import BudgetLine, CategoryInfo

ACCOUNT = 1
_NOW = datetime(2026, 12, 1, 12, 0, 0)


@pytest.fixture
def cats(db_session):
    db_session.add_all([
        CategoryInfo(category_id=1, account_id=ACCOUNT, title="Зарплата", category_type="INCOME",
                     is_archived=False, is_system=False, sort_order=0, created_at=_NOW),
        CategoryInfo(category_id=3, account_id=ACCOUNT, title="Подарки", category_type="EXPENSE",
                     is_archived=False, is_system=False, sort_order=0, created_at=_NOW),
        CategoryInfo(category_id=4, account_id=ACCOUNT, title="Дом", category_type="EXPENSE",
                     is_archived=False, is_system=False, sort_order=1, created_at=_NOW),
        CategoryInfo(category_id=5, account_id=ACCOUNT, title="Коммуналка", category_type="EXPENSE",
                     parent_id=4, is_archived=False, is_system=False, sort_order=0, created_at=_NOW),
    ])
    db_session.flush()


def _line(db, category_id, kind="EXPENSE"):
    return (
        db.query(BudgetLine)
        .filter(BudgetLine.account_id == ACCOUNT, BudgetLine.category_id == category_id,
                BudgetLine.kind == kind)
        .one_or_none()
    )


def _plan(db, category_id, amount, kind="EXPENSE", year=2026, month=12):
    mid = EnsureBudgetMonthUseCase(db).execute(ACCOUNT, year, month)
    SetBudgetLineUseCase(db).execute(ACCOUNT, mid, category_id, kind, amount)


def _split(db, category_id, part1, kind="EXPENSE", year=2026, month=12):
    SetBudgetSplitUseCase(db).execute(
        account_id=ACCOUNT, year=year, month=month,
        category_id=category_id, kind=kind, plan_part1=part1,
    )


class TestSplitUseCase:
    def test_splits_existing_line(self, db_session, cats):
        _plan(db_session, 3, "20000")
        _split(db_session, 3, Decimal("5000"))
        line = _line(db_session, 3)
        assert line.plan_part1 == Decimal("5000")
        assert line.plan_amount == Decimal("20000")

    def test_creates_zero_line_when_plan_is_only_planned_ops(self, db_session, cats):
        # Плана руками нет (сумма из плановых операций) — строку всё равно заводим.
        _split(db_session, 3, Decimal("8000"))
        line = _line(db_session, 3)
        assert line is not None
        assert line.plan_amount == Decimal("0")
        assert line.plan_part1 == Decimal("8000")

    def test_none_clears_split(self, db_session, cats):
        _plan(db_session, 3, "20000")
        _split(db_session, 3, Decimal("5000"))
        _split(db_session, 3, None)
        assert _line(db_session, 3).plan_part1 is None

    def test_none_without_line_creates_nothing(self, db_session, cats):
        _split(db_session, 3, None)
        assert _line(db_session, 3) is None

    def test_zero_means_all_in_second_part(self, db_session, cats):
        _plan(db_session, 3, "20000")
        _split(db_session, 3, Decimal("0"))
        assert _line(db_session, 3).plan_part1 == Decimal("0")

    def test_plan_change_keeps_split(self, db_session, cats):
        _plan(db_session, 3, "20000")
        _split(db_session, 3, Decimal("5000"))
        _plan(db_session, 3, "30000")
        line = _line(db_session, 3)
        assert line.plan_amount == Decimal("30000")
        assert line.plan_part1 == Decimal("5000")

    def test_negative_rejected(self, db_session, cats):
        with pytest.raises(BudgetValidationError):
            _split(db_session, 3, Decimal("-1"))

    def test_bad_kind_rejected(self, db_session, cats):
        with pytest.raises(BudgetValidationError):
            _split(db_session, 3, Decimal("1"), kind="TRANSFER")

    def test_split_is_per_month(self, db_session, cats):
        _plan(db_session, 3, "20000", month=12)
        _plan(db_session, 3, "20000", year=2027, month=1)
        _split(db_session, 3, Decimal("5000"), month=12)
        lines = (
            db_session.query(BudgetLine)
            .filter(BudgetLine.account_id == ACCOUNT, BudgetLine.category_id == 3)
            .order_by(BudgetLine.id)
            .all()
        )
        assert [ln.plan_part1 for ln in lines] == [Decimal("5000"), None]


class TestMatrixCarriesSplit:
    def _view(self, db, **kw):
        return BudgetMatrixService(db).build(
            account_id=ACCOUNT, grain="month", range_count=kw.get("range_count", 1),
            anchor_year=2026, anchor_month=12,
        )

    def test_category_cell_has_part1(self, db_session, cats):
        _plan(db_session, 3, "20000")
        _split(db_session, 3, Decimal("5000"))
        view = self._view(db_session)
        gifts = next(r for r in view["expense_rows"] if r["category_id"] == 3)
        assert gifts["cells"][0]["plan_part1"] == Decimal("5000")

    def test_unsplit_cell_is_none(self, db_session, cats):
        _plan(db_session, 3, "20000")
        view = self._view(db_session)
        gifts = next(r for r in view["expense_rows"] if r["category_id"] == 3)
        assert gifts["cells"][0]["plan_part1"] is None

    def test_group_cell_is_none_child_keeps_split(self, db_session, cats):
        _plan(db_session, 5, "6000")
        _split(db_session, 5, Decimal("6000"))
        view = self._view(db_session)
        home = next(r for r in view["expense_rows"] if r["category_id"] == 4)
        utilities = next(r for r in view["expense_rows"] if r["category_id"] == 5)
        assert home["is_group"] is True
        assert home["cells"][0]["plan_part1"] is None
        assert utilities["cells"][0]["plan_part1"] == Decimal("6000")

    def test_other_months_not_mixed(self, db_session, cats):
        _plan(db_session, 3, "20000", month=12)
        _plan(db_session, 3, "10000", year=2027, month=1)
        _split(db_session, 3, Decimal("5000"), month=12)
        view = self._view(db_session, range_count=2)
        gifts = next(r for r in view["expense_rows"] if r["category_id"] == 3)
        assert gifts["cells"][0]["plan_part1"] == Decimal("5000")
        assert gifts["cells"][1]["plan_part1"] is None
