"""Tests for Planned Operations — CRUD, versioning, archive/unarchive, confirm/skip."""
import pytest
from datetime import datetime
from decimal import Decimal


from app.infrastructure.db.models import (
    WalletBalance, CategoryInfo, OperationTemplateModel,
)
from app.application.operation_templates import (
    CreateOperationTemplateUseCase,
    OperationTemplateValidationError,
)

ACCOUNT = 1
_NOW = datetime(2026, 1, 1, 0, 0, 0)


@pytest.fixture
def wallets(db_session):
    regular = WalletBalance(
        wallet_id=1, account_id=ACCOUNT,
        title="Наличные", currency="RUB", wallet_type="REGULAR", balance=10000,
        is_archived=False, created_at=_NOW,
    )
    savings = WalletBalance(
        wallet_id=2, account_id=ACCOUNT,
        title="Накопления", currency="RUB", wallet_type="SAVINGS", balance=50000,
        is_archived=False, created_at=_NOW,
    )
    credit = WalletBalance(
        wallet_id=3, account_id=ACCOUNT,
        title="Кредитка", currency="RUB", wallet_type="CREDIT", balance=-5000,
        is_archived=False, created_at=_NOW,
    )
    db_session.add_all([regular, savings, credit])
    db_session.flush()
    return {"regular": regular, "savings": savings, "credit": credit}


@pytest.fixture
def category(db_session):
    cat = CategoryInfo(
        category_id=1, account_id=ACCOUNT,
        title="Зарплата", category_type="INCOME",
        is_system=False, is_archived=False,
        created_at=_NOW,
    )
    db_session.add(cat)
    db_session.flush()
    return cat


@pytest.fixture
def expense_category(db_session):
    cat = CategoryInfo(
        category_id=2, account_id=ACCOUNT,
        title="Еда", category_type="EXPENSE",
        is_system=False, is_archived=False,
        created_at=_NOW,
    )
    db_session.add(cat)
    db_session.flush()
    return cat


def _get_template(db, template_id):
    return db.query(OperationTemplateModel).filter(
        OperationTemplateModel.template_id == template_id,
    ).first()


# ======================================================================
# 1. Create EXPENSE
# ======================================================================

class TestCreateExpense:
    def test_create_expense_template(self, db_session, wallets, expense_category):
        tid = CreateOperationTemplateUseCase(db_session).execute(
            account_id=ACCOUNT, title="Обед", freq="MONTHLY",
            interval=1, start_date="2026-03-01", kind="EXPENSE",
            amount="500", wallet_id=1, category_id=2,
        )
        tmpl = _get_template(db_session, tid)
        assert tmpl is not None
        assert tmpl.title == "Обед"
        assert tmpl.kind == "EXPENSE"
        assert tmpl.amount == Decimal("500")
        assert tmpl.wallet_id == 1
        assert tmpl.category_id == 2
        assert tmpl.is_archived is False

    def test_expense_without_wallet_fails(self, db_session, wallets, expense_category):
        with pytest.raises(OperationTemplateValidationError, match="Кошелёк обязателен"):
            CreateOperationTemplateUseCase(db_session).execute(
                account_id=ACCOUNT, title="Обед", freq="MONTHLY",
                interval=1, start_date="2026-03-01", kind="EXPENSE",
                amount="500", wallet_id=None, category_id=2,
            )

    def test_expense_without_category_fails(self, db_session, wallets):
        with pytest.raises(OperationTemplateValidationError, match="Категория обязательна"):
            CreateOperationTemplateUseCase(db_session).execute(
                account_id=ACCOUNT, title="Обед", freq="MONTHLY",
                interval=1, start_date="2026-03-01", kind="EXPENSE",
                amount="500", wallet_id=1, category_id=None,
            )


# ======================================================================
# 2. Create INCOME
# ======================================================================

class TestCreateIncome:
    def test_create_income_template(self, db_session, wallets, category):
        tid = CreateOperationTemplateUseCase(db_session).execute(
            account_id=ACCOUNT, title="Зарплата", freq="MONTHLY",
            interval=1, start_date="2026-03-01", kind="INCOME",
            amount="100000", wallet_id=1, category_id=1,
        )
        tmpl = _get_template(db_session, tid)
        assert tmpl is not None
        assert tmpl.kind == "INCOME"
        assert tmpl.amount == Decimal("100000")

    def test_income_without_category_fails(self, db_session, wallets):
        with pytest.raises(OperationTemplateValidationError, match="Категория обязательна"):
            CreateOperationTemplateUseCase(db_session).execute(
                account_id=ACCOUNT, title="ЗП", freq="MONTHLY",
                interval=1, start_date="2026-03-01", kind="INCOME",
                amount="100000", wallet_id=1, category_id=None,
            )


# ======================================================================
# 3. No TRANSFER
# ======================================================================

class TestNoTransfer:
    def test_transfer_requires_destination(self, db_session, wallets, category):
        with pytest.raises(OperationTemplateValidationError, match="Кошелёк назначения обязателен"):
            CreateOperationTemplateUseCase(db_session).execute(
                account_id=ACCOUNT, title="Перевод", freq="MONTHLY",
                interval=1, start_date="2026-03-01", kind="TRANSFER",
                amount="1000", wallet_id=1, category_id=None,
            )


# ======================================================================
# 4. Versioning
# ======================================================================


# ======================================================================
# 5. Archive / Unarchive
# ======================================================================


# ======================================================================
# 6. Confirm occurrence
# ======================================================================


# ======================================================================
# 7. Skip occurrence
# ======================================================================


# ======================================================================
# 8. Credit wallet restriction
# ======================================================================

class TestCreditWalletRestriction:
    def test_credit_wallet_rejected(self, db_session, wallets, expense_category):
        with pytest.raises(OperationTemplateValidationError, match="Кредитные кошельки"):
            CreateOperationTemplateUseCase(db_session).execute(
                account_id=ACCOUNT, title="С кредитки", freq="MONTHLY",
                interval=1, start_date="2026-03-01", kind="EXPENSE",
                amount="500", wallet_id=3, category_id=2,
            )


# ======================================================================
# 9. Amount validation
# ======================================================================

class TestAmountValidation:
    def test_zero_amount_fails(self, db_session, wallets, expense_category):
        with pytest.raises(OperationTemplateValidationError, match="больше нуля"):
            CreateOperationTemplateUseCase(db_session).execute(
                account_id=ACCOUNT, title="Ноль", freq="MONTHLY",
                interval=1, start_date="2026-03-01", kind="EXPENSE",
                amount="0", wallet_id=1, category_id=2,
            )

    def test_negative_amount_fails(self, db_session, wallets, expense_category):
        with pytest.raises(OperationTemplateValidationError, match="больше нуля"):
            CreateOperationTemplateUseCase(db_session).execute(
                account_id=ACCOUNT, title="Минус", freq="MONTHLY",
                interval=1, start_date="2026-03-01", kind="EXPENSE",
                amount="-100", wallet_id=1, category_id=2,
            )
