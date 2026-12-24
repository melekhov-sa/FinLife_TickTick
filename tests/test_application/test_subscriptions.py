"""Tests for Subscriptions module — CRUD, coverages, overlap, distribution, extend, compensate, notifications, analytics."""
import pytest
from datetime import date, datetime, timedelta
from decimal import Decimal

from app.infrastructure.db.models import (
    SubscriptionModel, SubscriptionMemberModel, SubscriptionCoverageModel,
    SubscriptionNotificationLog,
    CategoryInfo, TransactionFeed, WalletBalance, ContactModel,
)
from app.application.subscriptions import (
    CreateSubscriptionUseCase, RenewSubscriptionUseCase,
    CreateSubscriptionCoverageUseCase, CompensateSubscriptionUseCase,
    SubscriptionValidationError,
    _compute_months,
)
from app.application.subscription_notifications import (
    check_subscription_notifications, _already_notified,
)
from app.utils.clock import today_local

ACCOUNT = 1
_NOW = datetime(2026, 1, 1, 0, 0, 0)


@pytest.fixture
def wallet(db_session):
    w = WalletBalance(
        wallet_id=1, account_id=ACCOUNT,
        title="Наличные", currency="RUB", wallet_type="REGULAR",
        balance=100000, is_archived=False, created_at=_NOW,
    )
    db_session.add(w)
    db_session.flush()
    return w


@pytest.fixture
def expense_cat(db_session):
    c = CategoryInfo(
        category_id=10, account_id=ACCOUNT,
        title="Подписки", category_type="EXPENSE",
        is_system=False, is_archived=False, created_at=_NOW,
    )
    db_session.add(c)
    db_session.flush()
    return c


@pytest.fixture
def income_cat(db_session):
    c = CategoryInfo(
        category_id=20, account_id=ACCOUNT,
        title="Компенсации подписок", category_type="INCOME",
        is_system=False, is_archived=False, created_at=_NOW,
    )
    db_session.add(c)
    db_session.flush()
    return c


@pytest.fixture
def subscription(db_session, expense_cat, income_cat):
    sub_id = CreateSubscriptionUseCase(db_session).execute(
        account_id=ACCOUNT,
        name="YouTube Premium",
        expense_category_id=expense_cat.category_id,
        income_category_id=income_cat.category_id,
    )
    return db_session.query(SubscriptionModel).filter(
        SubscriptionModel.id == sub_id,
    ).first()


def _make_contact(db_session, name: str) -> int:
    """Контакт так же, как его создаёт POST /api/v2/contacts."""
    c = ContactModel(account_id=ACCOUNT, name=name)
    db_session.add(c)
    db_session.commit()
    return c.id


@pytest.fixture
def contact(db_session):
    cid = _make_contact(db_session, "Иван")
    return db_session.query(ContactModel).filter(
        ContactModel.id == cid,
    ).first()


@pytest.fixture
def member(db_session, subscription, contact):
    # Как ручка POST /subscriptions/{id}/members: участник — строка в таблице.
    m = SubscriptionMemberModel(
        subscription_id=subscription.id,
        account_id=ACCOUNT,
        contact_id=contact.id,
        is_archived=False,
    )
    db_session.add(m)
    db_session.commit()
    return m


def _make_tx(db, tx_id, op_type, amount, category_id):
    """Helper: create a TransactionFeed record."""
    tx = TransactionFeed(
        transaction_id=tx_id, account_id=ACCOUNT,
        operation_type=op_type, amount=Decimal(str(amount)),
        currency="RUB", wallet_id=1, category_id=category_id,
        description="test", occurred_at=_NOW,
    )
    db.add(tx)
    db.flush()
    return tx


# ======================================================================
# 0. _compute_months helper
# ======================================================================

class TestComputeMonths:
    def test_full_months(self):
        # 01.01 -> 31.03 = 3 months
        assert _compute_months(date(2026, 1, 1), date(2026, 3, 31)) == 3

    def test_mid_month_to_mid_month(self):
        # 05.05 -> 04.07: end_excl=05.07, 7-5=2
        assert _compute_months(date(2025, 5, 5), date(2025, 7, 4)) == 2

    def test_full_year(self):
        # 01.01 -> 31.12 = 12 months
        assert _compute_months(date(2026, 1, 1), date(2026, 12, 31)) == 12

    def test_same_day_returns_1(self):
        assert _compute_months(date(2026, 1, 1), date(2026, 1, 1)) == 1

    def test_within_same_month_returns_1(self):
        assert _compute_months(date(2026, 3, 5), date(2026, 3, 20)) == 1


# ======================================================================
# 1. Create subscription
# ======================================================================

class TestCreateSubscription:
    def test_create_subscription(self, db_session, expense_cat, income_cat):
        sub_id = CreateSubscriptionUseCase(db_session).execute(
            account_id=ACCOUNT,
            name="Netflix",
            expense_category_id=expense_cat.category_id,
            income_category_id=income_cat.category_id,
        )
        sub = db_session.query(SubscriptionModel).filter(
            SubscriptionModel.id == sub_id,
        ).first()
        assert sub is not None
        assert sub.name == "Netflix"
        assert sub.is_archived is False

    def test_empty_name_fails(self, db_session, expense_cat, income_cat):
        with pytest.raises(SubscriptionValidationError, match="Название"):
            CreateSubscriptionUseCase(db_session).execute(
                account_id=ACCOUNT,
                name="  ",
                expense_category_id=expense_cat.category_id,
                income_category_id=income_cat.category_id,
            )


# ======================================================================
# 2. Archive / Unarchive subscription
# ======================================================================


# ======================================================================
# 3. Members
# ======================================================================


# ======================================================================
# 4. SELF coverage
# ======================================================================

class TestSelfCoverage:
    def test_create_self_coverage(self, db_session, wallet, subscription):
        _make_tx(db_session, 100, "EXPENSE", 900, subscription.expense_category_id)
        cov_id = CreateSubscriptionCoverageUseCase(db_session).execute(
            account_id=ACCOUNT,
            subscription_id=subscription.id,
            payer_type="SELF",
            member_id=None,
            transaction_id=100,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 31),
        )
        cov = db_session.query(SubscriptionCoverageModel).filter(
            SubscriptionCoverageModel.id == cov_id,
        ).first()
        assert cov is not None
        assert cov.end_date == date(2026, 3, 31)
        assert cov.payer_type == "SELF"

    def test_self_coverage_overlap_fails(self, db_session, wallet, subscription):
        _make_tx(db_session, 101, "EXPENSE", 900, subscription.expense_category_id)
        CreateSubscriptionCoverageUseCase(db_session).execute(
            account_id=ACCOUNT,
            subscription_id=subscription.id,
            payer_type="SELF",
            member_id=None,
            transaction_id=101,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 31),
        )
        # Overlapping: Feb 2026 falls in both
        _make_tx(db_session, 102, "EXPENSE", 600, subscription.expense_category_id)
        with pytest.raises(SubscriptionValidationError, match="пересекается"):
            CreateSubscriptionCoverageUseCase(db_session).execute(
                account_id=ACCOUNT,
                subscription_id=subscription.id,
                payer_type="SELF",
                member_id=None,
                transaction_id=102,
                start_date=date(2026, 2, 1),
                end_date=date(2026, 3, 31),
            )

    def test_self_coverage_adjacent_ok(self, db_session, wallet, subscription):
        _make_tx(db_session, 103, "EXPENSE", 300, subscription.expense_category_id)
        CreateSubscriptionCoverageUseCase(db_session).execute(
            account_id=ACCOUNT,
            subscription_id=subscription.id,
            payer_type="SELF",
            member_id=None,
            transaction_id=103,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 31),
        )
        # Adjacent: starts the day after previous ends
        _make_tx(db_session, 104, "EXPENSE", 300, subscription.expense_category_id)
        cov_id = CreateSubscriptionCoverageUseCase(db_session).execute(
            account_id=ACCOUNT,
            subscription_id=subscription.id,
            payer_type="SELF",
            member_id=None,
            transaction_id=104,
            start_date=date(2026, 4, 1),
            end_date=date(2026, 6, 30),
        )
        assert cov_id is not None

    def test_self_member_id_must_be_null(self, db_session, wallet, subscription, member):
        _make_tx(db_session, 105, "EXPENSE", 300, subscription.expense_category_id)
        with pytest.raises(SubscriptionValidationError, match="member_id"):
            CreateSubscriptionCoverageUseCase(db_session).execute(
                account_id=ACCOUNT,
                subscription_id=subscription.id,
                payer_type="SELF",
                member_id=member.id,
                transaction_id=105,
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 31),
            )


# ======================================================================
# 5. MEMBER coverage
# ======================================================================

class TestMemberCoverage:
    def test_create_member_coverage(self, db_session, wallet, subscription, member):
        _make_tx(db_session, 200, "INCOME", 300, subscription.income_category_id)
        cov_id = CreateSubscriptionCoverageUseCase(db_session).execute(
            account_id=ACCOUNT,
            subscription_id=subscription.id,
            payer_type="MEMBER",
            member_id=member.id,
            transaction_id=200,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 31),
        )
        cov = db_session.query(SubscriptionCoverageModel).filter(
            SubscriptionCoverageModel.id == cov_id,
        ).first()
        assert cov is not None
        assert cov.payer_type == "MEMBER"
        assert cov.member_id == member.id

    def test_member_coverage_overlap_fails(self, db_session, wallet, subscription, member):
        _make_tx(db_session, 201, "INCOME", 300, subscription.income_category_id)
        CreateSubscriptionCoverageUseCase(db_session).execute(
            account_id=ACCOUNT,
            subscription_id=subscription.id,
            payer_type="MEMBER",
            member_id=member.id,
            transaction_id=201,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 31),
        )
        _make_tx(db_session, 202, "INCOME", 300, subscription.income_category_id)
        with pytest.raises(SubscriptionValidationError, match="пересекается"):
            CreateSubscriptionCoverageUseCase(db_session).execute(
                account_id=ACCOUNT,
                subscription_id=subscription.id,
                payer_type="MEMBER",
                member_id=member.id,
                transaction_id=202,
                start_date=date(2026, 2, 1),
                end_date=date(2026, 3, 31),
            )

    def test_member_requires_member_id(self, db_session, wallet, subscription):
        _make_tx(db_session, 203, "INCOME", 300, subscription.income_category_id)
        with pytest.raises(SubscriptionValidationError, match="member_id"):
            CreateSubscriptionCoverageUseCase(db_session).execute(
                account_id=ACCOUNT,
                subscription_id=subscription.id,
                payer_type="MEMBER",
                member_id=None,
                transaction_id=203,
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 31),
            )


# ======================================================================
# 6. Monthly distribution
# ======================================================================


# ======================================================================
# 7. Paid until
# ======================================================================


# ======================================================================
# 8. Duplicate transaction
# ======================================================================

class TestDuplicateTransaction:
    def test_same_transaction_id_twice_fails(self, db_session, wallet, subscription):
        _make_tx(db_session, 500, "EXPENSE", 300, subscription.expense_category_id)
        CreateSubscriptionCoverageUseCase(db_session).execute(
            account_id=ACCOUNT,
            subscription_id=subscription.id,
            payer_type="SELF",
            member_id=None,
            transaction_id=500,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 31),
        )
        with pytest.raises(SubscriptionValidationError, match="уже привязана"):
            CreateSubscriptionCoverageUseCase(db_session).execute(
                account_id=ACCOUNT,
                subscription_id=subscription.id,
                payer_type="SELF",
                member_id=None,
                transaction_id=500,
                start_date=date(2026, 5, 1),
                end_date=date(2026, 5, 31),
            )


# ======================================================================
# 9. Category validation
# ======================================================================

class TestCategoryValidation:
    def test_self_requires_expense_category(self, db_session, wallet, subscription):
        # Transaction with INCOME category but payer_type=SELF
        _make_tx(db_session, 600, "EXPENSE", 300, subscription.income_category_id)
        with pytest.raises(SubscriptionValidationError, match="статьёй расхода"):
            CreateSubscriptionCoverageUseCase(db_session).execute(
                account_id=ACCOUNT,
                subscription_id=subscription.id,
                payer_type="SELF",
                member_id=None,
                transaction_id=600,
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 31),
            )

    def test_member_requires_income_category(self, db_session, wallet, subscription, member):
        # Transaction with EXPENSE category but payer_type=MEMBER
        _make_tx(db_session, 601, "INCOME", 300, subscription.expense_category_id)
        with pytest.raises(SubscriptionValidationError, match="статьёй дохода"):
            CreateSubscriptionCoverageUseCase(db_session).execute(
                account_id=ACCOUNT,
                subscription_id=subscription.id,
                payer_type="MEMBER",
                member_id=member.id,
                transaction_id=601,
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 31),
            )


# ======================================================================
# 10. INITIAL coverage — SELF
# ======================================================================


# ======================================================================
# 11. INITIAL coverage — MEMBER
# ======================================================================


# ======================================================================
# 12. INITIAL + OPERATION overlap
# ======================================================================


# ======================================================================
# 13. source_type / transaction_id consistency
# ======================================================================

class TestSourceTypeValidation:
    def test_operation_has_source_type_operation(self, db_session, wallet, subscription):
        _make_tx(db_session, 800, "EXPENSE", 300, subscription.expense_category_id)
        cov_id = CreateSubscriptionCoverageUseCase(db_session).execute(
            account_id=ACCOUNT,
            subscription_id=subscription.id,
            payer_type="SELF",
            member_id=None,
            transaction_id=800,
            start_date=date(2026, 7, 1),
            end_date=date(2026, 7, 31),
        )
        cov = db_session.query(SubscriptionCoverageModel).filter(
            SubscriptionCoverageModel.id == cov_id,
        ).first()
        assert cov.source_type == "OPERATION"
        assert cov.transaction_id == 800


# ======================================================================
# 14. Combined INITIAL + OPERATION detail
# ======================================================================


# ======================================================================
# 15. Extend subscription
# ======================================================================


# ======================================================================
# 16. Compensate subscription
# ======================================================================

class TestCompensateSubscription:
    # Относительно сегодня, а не фиксированная дата: бизнес-правило требует
    # будущую дату, и зашитая однажды протухает (так и случилось в ноябре 2026).
    _FUTURE = today_local() + timedelta(days=365)

    def test_compensate_creates_income_and_updates_paid_until(self, db_session, wallet, subscription, member):
        result = CompensateSubscriptionUseCase(db_session).execute(
            account_id=ACCOUNT,
            subscription_id=subscription.id,
            wallet_id=wallet.wallet_id,
            amount=Decimal("300"),
            member_id=member.id,
            new_paid_until=self._FUTURE,
            actor_user_id=ACCOUNT,
        )
        assert result["transaction_id"] is not None

        # Check INCOME created
        tx = db_session.query(TransactionFeed).filter(
            TransactionFeed.transaction_id == result["transaction_id"],
        ).first()
        assert tx is not None
        assert tx.operation_type == "INCOME"
        assert tx.amount == Decimal("300")
        assert tx.category_id == subscription.income_category_id

        # Check paid_until updated
        db_session.refresh(member)
        assert member.paid_until == self._FUTURE

        # Check coverage created
        cov = db_session.query(SubscriptionCoverageModel).filter(
            SubscriptionCoverageModel.member_id == member.id,
            SubscriptionCoverageModel.payer_type == "MEMBER",
            SubscriptionCoverageModel.source_type == "OPERATION",
        ).first()
        assert cov is not None
        assert cov.end_date == self._FUTURE
        assert cov.transaction_id == result["transaction_id"]

    def test_compensate_member_not_found(self, db_session, wallet, subscription):
        with pytest.raises(SubscriptionValidationError, match="Участник не найден"):
            CompensateSubscriptionUseCase(db_session).execute(
                account_id=ACCOUNT,
                subscription_id=subscription.id,
                wallet_id=wallet.wallet_id,
                amount=Decimal("300"),
                member_id=9999,
                new_paid_until=self._FUTURE,
                actor_user_id=ACCOUNT,
            )

    def test_compensate_amount_positive(self, db_session, wallet, subscription, member):
        with pytest.raises(SubscriptionValidationError, match="больше нуля"):
            CompensateSubscriptionUseCase(db_session).execute(
                account_id=ACCOUNT,
                subscription_id=subscription.id,
                wallet_id=wallet.wallet_id,
                amount=Decimal("0"),
                member_id=member.id,
                new_paid_until=self._FUTURE,
                actor_user_id=ACCOUNT,
            )

    def test_compensate_description_includes_contact_name(self, db_session, wallet, subscription, member):
        result = CompensateSubscriptionUseCase(db_session).execute(
            account_id=ACCOUNT,
            subscription_id=subscription.id,
            wallet_id=wallet.wallet_id,
            amount=Decimal("100"),
            member_id=member.id,
            new_paid_until=self._FUTURE,
            actor_user_id=ACCOUNT,
        )
        tx = db_session.query(TransactionFeed).filter(
            TransactionFeed.transaction_id == result["transaction_id"],
        ).first()
        assert "Иван" in tx.description  # contact name from fixture

    def test_compensate_date_advances_paid_until(self, db_session, wallet, subscription, member):
        start = today_local() + timedelta(days=30)
        advanced = today_local() + timedelta(days=60)
        member.paid_until = start
        db_session.commit()

        CompensateSubscriptionUseCase(db_session).execute(
            account_id=ACCOUNT,
            subscription_id=subscription.id,
            wallet_id=wallet.wallet_id,
            amount=Decimal("300"),
            member_id=member.id,
            new_paid_until=advanced,
            actor_user_id=ACCOUNT,
        )

        db_session.refresh(member)
        assert member.paid_until == advanced

        cov = db_session.query(SubscriptionCoverageModel).filter(
            SubscriptionCoverageModel.member_id == member.id,
            SubscriptionCoverageModel.payer_type == "MEMBER",
        ).first()
        assert cov is not None
        assert cov.start_date == start + timedelta(days=1)  # day after old paid_until

    def test_compensate_date_must_be_later_than_current(self, db_session, wallet, subscription, member):
        member.paid_until = today_local() + timedelta(days=30)
        db_session.commit()

        with pytest.raises(SubscriptionValidationError, match="позже текущей"):
            CompensateSubscriptionUseCase(db_session).execute(
                account_id=ACCOUNT,
                subscription_id=subscription.id,
                wallet_id=wallet.wallet_id,
                amount=Decimal("300"),
                member_id=member.id,
                new_paid_until=today_local() + timedelta(days=30),
                actor_user_id=ACCOUNT,
            )

    def test_compensate_date_must_be_after_today(self, db_session, wallet, subscription, member):
        with pytest.raises(SubscriptionValidationError, match="позже сегодняшней"):
            CompensateSubscriptionUseCase(db_session).execute(
                account_id=ACCOUNT,
                subscription_id=subscription.id,
                wallet_id=wallet.wallet_id,
                amount=Decimal("300"),
                member_id=member.id,
                new_paid_until=date(2020, 1, 1),
                actor_user_id=ACCOUNT,
            )


# ======================================================================
# 9. Subscription Notifications
# ======================================================================


class TestSubscriptionNotifications:

    def test_notification_fires_on_trigger_day(self, db_session, subscription):
        """Notification should be created when today == paid_until - notify_days_before."""
        subscription.paid_until_self = date(2026, 2, 10)
        subscription.notify_enabled = True
        subscription.notify_days_before = 3
        db_session.commit()

        # trigger day = 2026-02-07 (10 - 3)
        check_subscription_notifications(db_session, today=date(2026, 2, 7))
        # No push subscriptions, so 0 sent, but notification should be logged
        assert _already_notified(db_session, subscription.id, None, date(2026, 2, 10))

    def test_notification_does_not_fire_before_trigger(self, db_session, subscription):
        """До дня напоминания — молчим."""
        subscription.paid_until_self = date(2026, 2, 10)
        subscription.notify_enabled = True
        subscription.notify_days_before = 3
        db_session.commit()

        check_subscription_notifications(db_session, today=date(2026, 2, 6))
        assert not _already_notified(db_session, subscription.id, None, date(2026, 2, 10))

    def test_notification_catches_up_after_a_missed_day(self, db_session, subscription):
        """День напоминания — 7 февраля. Планировщик тогда не отработал.

        Раньше условие было строгим равенством, и напоминание терялось
        навсегда. Теперь оно догоняется в пределах окна.
        """
        subscription.paid_until_self = date(2026, 2, 10)
        subscription.notify_enabled = True
        subscription.notify_days_before = 3
        db_session.commit()

        check_subscription_notifications(db_session, today=date(2026, 2, 8))
        assert _already_notified(db_session, subscription.id, None, date(2026, 2, 10))

    def test_notification_gives_up_after_the_catchup_window(self, db_session, subscription):
        """Через неделю после дня напоминания догонять уже поздно."""
        subscription.paid_until_self = date(2026, 2, 10)
        subscription.notify_enabled = True
        subscription.notify_days_before = 3
        db_session.commit()

        check_subscription_notifications(db_session, today=date(2026, 2, 20))
        assert not _already_notified(db_session, subscription.id, None, date(2026, 2, 10))

    def test_notification_not_duplicated(self, db_session, subscription):
        """Running twice on trigger day should not create duplicate log entries."""
        subscription.paid_until_self = date(2026, 2, 10)
        subscription.notify_enabled = True
        subscription.notify_days_before = 3
        db_session.commit()

        check_subscription_notifications(db_session, today=date(2026, 2, 7))
        check_subscription_notifications(db_session, today=date(2026, 2, 7))

        count = db_session.query(SubscriptionNotificationLog).filter(
            SubscriptionNotificationLog.subscription_id == subscription.id,
        ).count()
        assert count == 1

    def test_notification_disabled(self, db_session, subscription):
        """No notification when notify_enabled=False."""
        subscription.paid_until_self = date(2026, 2, 10)
        subscription.notify_enabled = False
        subscription.notify_days_before = 3
        db_session.commit()

        check_subscription_notifications(db_session, today=date(2026, 2, 7))
        assert not _already_notified(db_session, subscription.id, None, date(2026, 2, 10))

    def test_notification_for_member(self, db_session, subscription, member):
        """Notification fires for member paid_until too."""
        subscription.notify_enabled = True
        subscription.notify_days_before = 2
        member.paid_until = date(2026, 3, 15)
        db_session.commit()

        check_subscription_notifications(db_session, today=date(2026, 3, 13))
        assert _already_notified(db_session, subscription.id, member.id, date(2026, 3, 15))

    def test_notification_archived_subscription_ignored(self, db_session, subscription):
        """Archived subscriptions should not trigger notifications."""
        subscription.paid_until_self = date(2026, 2, 10)
        subscription.notify_enabled = True
        subscription.notify_days_before = 3
        subscription.is_archived = True
        db_session.commit()

        check_subscription_notifications(db_session, today=date(2026, 2, 7))
        assert not _already_notified(db_session, subscription.id, None, date(2026, 2, 10))


# ======================================================================
# 10. Subscription Analytics
# ======================================================================


# ============================================================================
# Renew — продление одной кнопкой с дашборда
# ============================================================================


class TestRenewSubscription:
    """Продление меняет только срок: ни операций, ни покрытий не создаётся."""

    def test_renews_own_part(self, db_session, subscription):
        subscription.paid_until_self = date(2026, 10, 15)
        db_session.flush()

        RenewSubscriptionUseCase(db_session).execute(
            sub_id=subscription.id, account_id=ACCOUNT,
            paid_until=date(2027, 10, 15),
        )

        db_session.refresh(subscription)
        assert subscription.paid_until_self == date(2027, 10, 15)

    def test_renews_member(self, db_session, subscription, member):
        member.paid_until = date(2026, 10, 15)
        db_session.flush()

        RenewSubscriptionUseCase(db_session).execute(
            sub_id=subscription.id, account_id=ACCOUNT,
            paid_until=date(2027, 10, 15), member_id=member.id,
        )

        db_session.refresh(member)
        assert member.paid_until == date(2027, 10, 15)

    def test_member_renewal_does_not_touch_own_part(self, db_session, subscription, member):
        subscription.paid_until_self = date(2026, 1, 1)
        member.paid_until = date(2026, 10, 15)
        db_session.flush()

        RenewSubscriptionUseCase(db_session).execute(
            sub_id=subscription.id, account_id=ACCOUNT,
            paid_until=date(2027, 10, 15), member_id=member.id,
        )

        db_session.refresh(subscription)
        assert subscription.paid_until_self == date(2026, 1, 1)

    def test_expired_subscription_can_be_renewed(self, db_session, subscription):
        """Главный сценарий: подписка давно истекла, продлеваем задним числом."""
        subscription.paid_until_self = date(2025, 9, 15)
        db_session.flush()

        RenewSubscriptionUseCase(db_session).execute(
            sub_id=subscription.id, account_id=ACCOUNT,
            paid_until=date(2026, 9, 15),
        )

        db_session.refresh(subscription)
        assert subscription.paid_until_self == date(2026, 9, 15)

    def test_creates_no_transactions(self, db_session, subscription):
        subscription.paid_until_self = date(2026, 10, 15)
        db_session.flush()
        before = db_session.query(TransactionFeed).count()

        RenewSubscriptionUseCase(db_session).execute(
            sub_id=subscription.id, account_id=ACCOUNT,
            paid_until=date(2027, 10, 15),
        )

        assert db_session.query(TransactionFeed).count() == before

    def test_foreign_subscription_is_rejected(self, db_session, subscription):
        with pytest.raises(SubscriptionValidationError):
            RenewSubscriptionUseCase(db_session).execute(
                sub_id=subscription.id, account_id=ACCOUNT + 999,
                paid_until=date(2027, 10, 15),
            )

    def test_member_from_another_subscription_is_rejected(self, db_session, subscription, member):
        other_id = CreateSubscriptionUseCase(db_session).execute(
            account_id=ACCOUNT, name="Spotify",
            expense_category_id=10, income_category_id=20,
        )
        with pytest.raises(SubscriptionValidationError):
            RenewSubscriptionUseCase(db_session).execute(
                sub_id=other_id, account_id=ACCOUNT,
                paid_until=date(2027, 10, 15), member_id=member.id,
            )
