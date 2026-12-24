"""
Subscription use cases — CRUD подписок, участников, покрытий + расчёт окупаемости.

Модуль работает напрямую с ORM (без event sourcing).
"""
from datetime import date, timedelta
from decimal import Decimal
from sqlalchemy.orm import Session

from app.infrastructure.db.models import (
    SubscriptionModel, SubscriptionMemberModel, SubscriptionCoverageModel,
    TransactionFeed, ContactModel, WalletBalance,
)
from app.utils.clock import today_local


class SubscriptionValidationError(ValueError):
    pass


# ============================================================================
# Subscriptions CRUD
# ============================================================================


class CreateSubscriptionUseCase:
    def __init__(self, db: Session):
        self.db = db

    def execute(
        self,
        account_id: int,
        name: str,
        expense_category_id: int,
        income_category_id: int,
    ) -> int:
        name = name.strip()
        if not name:
            raise SubscriptionValidationError("Название не может быть пустым")

        sub = SubscriptionModel(
            account_id=account_id,
            name=name,
            expense_category_id=expense_category_id,
            income_category_id=income_category_id,
        )
        self.db.add(sub)
        self.db.flush()
        self.db.commit()
        return sub.id


# ============================================================================
# Members CRUD
# ============================================================================


class RenewSubscriptionUseCase:
    """Продление: меняется только срок, больше ничего.

    member_id=None — своя часть подписки (paid_until_self), иначе участник.
    Расход не создаётся: оплата вносится отдельно, и сумма на момент
    продления обычно ещё неизвестна.
    """

    def __init__(self, db: Session):
        self.db = db

    def execute(
        self,
        sub_id: int,
        account_id: int,
        paid_until: date,
        member_id: int | None = None,
    ) -> date:
        sub = self.db.query(SubscriptionModel).filter(
            SubscriptionModel.id == sub_id,
            SubscriptionModel.account_id == account_id,
        ).first()
        if not sub:
            raise SubscriptionValidationError("Подписка не найдена")

        if member_id is None:
            sub.paid_until_self = paid_until
        else:
            member = self.db.query(SubscriptionMemberModel).filter(
                SubscriptionMemberModel.id == member_id,
                SubscriptionMemberModel.subscription_id == sub_id,
                SubscriptionMemberModel.account_id == account_id,
            ).first()
            if not member:
                raise SubscriptionValidationError("Участник не найден")
            member.paid_until = paid_until

        self.db.commit()
        return paid_until


# ============================================================================
# Coverages
# ============================================================================


def _add_months(d: date, n: int) -> date:
    """Add n months to a date (1st-of-month safe)."""
    month = d.month - 1 + n
    year = d.year + month // 12
    month = month % 12 + 1
    return date(year, month, 1)


def _compute_months(start: date, end: date) -> int:
    """Billing months. end is inclusive (last paid day)."""
    end_excl = end + timedelta(days=1)
    months = (end_excl.year - start.year) * 12 + (end_excl.month - start.month)
    return max(months, 1)


def _coverage_overlaps(
    db: Session,
    subscription_id: int,
    payer_type: str,
    member_id: int | None,
    start_date: date,
    end_date: date,
    exclude_id: int | None = None,
) -> bool:
    """Check if a new coverage range overlaps existing ones (date-based)."""
    q = db.query(SubscriptionCoverageModel).filter(
        SubscriptionCoverageModel.subscription_id == subscription_id,
        SubscriptionCoverageModel.payer_type == payer_type,
    )
    if payer_type == "MEMBER":
        q = q.filter(SubscriptionCoverageModel.member_id == member_id)
    else:
        q = q.filter(SubscriptionCoverageModel.member_id.is_(None))

    if exclude_id:
        q = q.filter(SubscriptionCoverageModel.id != exclude_id)

    for cov in q.all():
        # Overlap: NOT (existing.end < new.start OR new.end < existing.start)
        if not (cov.end_date < start_date or end_date < cov.start_date):
            return True
    return False


class CreateSubscriptionCoverageUseCase:
    def __init__(self, db: Session):
        self.db = db

    def execute(
        self,
        account_id: int,
        subscription_id: int,
        payer_type: str,
        member_id: int | None,
        transaction_id: int,
        start_date: date,
        end_date: date,
    ) -> int:
        # 1. end_date must be >= start_date
        if end_date < start_date:
            raise SubscriptionValidationError("Дата окончания должна быть >= даты начала")

        # 2. payer_type validation
        if payer_type not in ("SELF", "MEMBER"):
            raise SubscriptionValidationError("payer_type должен быть SELF или MEMBER")

        if payer_type == "SELF" and member_id is not None:
            raise SubscriptionValidationError("SELF оплата не должна указывать member_id")

        if payer_type == "MEMBER" and not member_id:
            raise SubscriptionValidationError("MEMBER оплата должна указывать member_id")

        # 3. Subscription exists
        sub = self.db.query(SubscriptionModel).filter(
            SubscriptionModel.id == subscription_id,
            SubscriptionModel.account_id == account_id,
        ).first()
        if not sub:
            raise SubscriptionValidationError("Подписка не найдена")

        # 4. Member exists (if MEMBER)
        if payer_type == "MEMBER":
            m = self.db.query(SubscriptionMemberModel).filter(
                SubscriptionMemberModel.id == member_id,
                SubscriptionMemberModel.subscription_id == subscription_id,
            ).first()
            if not m:
                raise SubscriptionValidationError("Участник не найден")

        # 5. Transaction exists and unique
        tx = self.db.query(TransactionFeed).filter(
            TransactionFeed.transaction_id == transaction_id,
            TransactionFeed.account_id == account_id,
        ).first()
        if not tx:
            raise SubscriptionValidationError("Операция не найдена")

        dup = self.db.query(SubscriptionCoverageModel).filter(
            SubscriptionCoverageModel.transaction_id == transaction_id,
        ).first()
        if dup:
            raise SubscriptionValidationError("Эта операция уже привязана к покрытию")

        # 6. Category validation
        if payer_type == "SELF":
            if tx.category_id != sub.expense_category_id:
                raise SubscriptionValidationError(
                    "Для SELF оплаты категория операции должна совпадать "
                    "со статьёй расхода подписки"
                )
        else:
            if tx.category_id != sub.income_category_id:
                raise SubscriptionValidationError(
                    "Для MEMBER компенсации категория операции должна совпадать "
                    "со статьёй дохода подписки"
                )

        # 7. Overlap check
        if _coverage_overlaps(self.db, subscription_id, payer_type, member_id,
                              start_date, end_date):
            raise SubscriptionValidationError(
                "Период покрытия пересекается с существующим"
            )

        # 8. Insert
        cov = SubscriptionCoverageModel(
            subscription_id=subscription_id,
            account_id=account_id,
            source_type="OPERATION",
            payer_type=payer_type,
            member_id=member_id,
            transaction_id=transaction_id,
            start_date=start_date,
            end_date=end_date,
        )
        self.db.add(cov)
        self.db.flush()

        # 9. Update paid_until on subscription / member
        if payer_type == "SELF":
            if sub.paid_until_self is None or end_date > sub.paid_until_self:
                sub.paid_until_self = end_date
        else:
            m = self.db.query(SubscriptionMemberModel).filter(
                SubscriptionMemberModel.id == member_id,
            ).first()
            if m and (m.paid_until is None or end_date > m.paid_until):
                m.paid_until = end_date

        self.db.commit()
        return cov.id


# ============================================================================
# Pre-creation validation (for transaction hook)
# ============================================================================


def validate_coverage_before_transaction(
    db: Session,
    account_id: int,
    subscription_id: int,
    payer_type: str,
    member_id: int | None,
    start_date: date,
    end_date: date,
) -> None:
    """Validate coverage data BEFORE creating the transaction.

    Raises SubscriptionValidationError if data is invalid.
    Does NOT insert anything — just validates.
    """
    if end_date < start_date:
        raise SubscriptionValidationError("Дата окончания должна быть >= даты начала")

    if payer_type not in ("SELF", "MEMBER"):
        raise SubscriptionValidationError("payer_type должен быть SELF или MEMBER")

    if payer_type == "SELF" and member_id is not None:
        raise SubscriptionValidationError("SELF оплата не должна указывать member_id")

    if payer_type == "MEMBER" and not member_id:
        raise SubscriptionValidationError("MEMBER оплата должна указывать member_id")

    sub = db.query(SubscriptionModel).filter(
        SubscriptionModel.id == subscription_id,
        SubscriptionModel.account_id == account_id,
    ).first()
    if not sub:
        raise SubscriptionValidationError("Подписка не найдена")

    if payer_type == "MEMBER":
        m = db.query(SubscriptionMemberModel).filter(
            SubscriptionMemberModel.id == member_id,
            SubscriptionMemberModel.subscription_id == subscription_id,
        ).first()
        if not m:
            raise SubscriptionValidationError("Участник не найден")

    if _coverage_overlaps(db, subscription_id, payer_type, member_id,
                          start_date, end_date):
        raise SubscriptionValidationError(
            "Период покрытия пересекается с существующим"
        )


# ============================================================================
# Extend / Compensate
# ============================================================================


class CompensateSubscriptionUseCase:
    """Получить компенсацию от участника: создать INCOME + опционально обновить paid_until."""

    def __init__(self, db: Session):
        self.db = db

    def execute(
        self,
        account_id: int,
        subscription_id: int,
        wallet_id: int,
        amount: Decimal,
        member_id: int,
        new_paid_until: date,
        description: str = "",
        actor_user_id: int | None = None,
    ) -> dict:
        from app.application.transactions import CreateTransactionUseCase

        sub = self.db.query(SubscriptionModel).filter(
            SubscriptionModel.id == subscription_id,
            SubscriptionModel.account_id == account_id,
        ).first()
        if not sub:
            raise SubscriptionValidationError("Подписка не найдена")
        if sub.is_archived:
            raise SubscriptionValidationError("Подписка в архиве")

        member = self.db.query(SubscriptionMemberModel).filter(
            SubscriptionMemberModel.id == member_id,
            SubscriptionMemberModel.subscription_id == subscription_id,
        ).first()
        if not member:
            raise SubscriptionValidationError("Участник не найден")
        if member.is_archived:
            raise SubscriptionValidationError("Участник в архиве")

        wallet = self.db.query(WalletBalance).filter(
            WalletBalance.wallet_id == wallet_id,
            WalletBalance.account_id == account_id,
        ).first()
        if not wallet:
            raise SubscriptionValidationError("Кошелёк не найден")
        if wallet.is_archived:
            raise SubscriptionValidationError("Кошелёк в архиве")

        if amount <= 0:
            raise SubscriptionValidationError("Сумма должна быть больше нуля")

        if not new_paid_until:
            raise SubscriptionValidationError("Укажите дату «оплачено до»")

        if new_paid_until <= today_local():
            raise SubscriptionValidationError(
                "Дата «оплачено до» должна быть позже сегодняшней"
            )

        if member.paid_until and new_paid_until <= member.paid_until:
            raise SubscriptionValidationError(
                "Новая дата «оплачено до» должна быть позже текущей"
            )

        # Resolve contact name for description
        contact = self.db.query(ContactModel).filter(
            ContactModel.id == member.contact_id,
        ).first()
        contact_name = contact.name if contact else "?"

        # Create INCOME
        tx_id = CreateTransactionUseCase(self.db).execute_income(
            account_id=account_id,
            wallet_id=wallet_id,
            amount=amount,
            currency=wallet.currency,
            category_id=sub.income_category_id,
            description=description or f"Компенсация от {contact_name}",
            actor_user_id=actor_user_id,
        )

        # Update member paid_until + create MEMBER coverage
        old_paid = member.paid_until
        cov_start = (old_paid + timedelta(days=1)) if old_paid else new_paid_until
        cov = SubscriptionCoverageModel(
            subscription_id=sub.id,
            account_id=account_id,
            source_type="OPERATION",
            payer_type="MEMBER",
            member_id=member.id,
            transaction_id=tx_id,
            start_date=cov_start,
            end_date=new_paid_until,
        )
        self.db.add(cov)
        member.paid_until = new_paid_until

        self.db.commit()
        return {"transaction_id": tx_id}


# ============================================================================
# Detail calculation
# ============================================================================


# ============================================================================
# Financial analytics
# ============================================================================


# ============================================================================
# Subscriptions overview (progress bars)
# ============================================================================


def _progress_from_paid_until(paid_until: date, today: date, start: date | None = None) -> dict:
    """Build progress info from a paid_until date."""
    if start is None:
        # Default: assume 30-day period for progress bar
        start = paid_until - timedelta(days=30)
    total_days = (paid_until - start).days + 1
    days_left = (paid_until - today).days
    pct = max(0, min(100, (days_left + 1) / total_days * 100)) if total_days > 0 else 0
    return {
        "paid_until": paid_until,
        "pct": round(pct, 1),
        "days_left": days_left,
        "expired": days_left < 0,
    }


def _progress_info(coverages: list, today: date) -> dict | None:
    """Compute paid_until + progress from a list of coverages for one payer."""
    if not coverages:
        return None
    # paid_until = max end_date
    best = max(coverages, key=lambda c: c.end_date)
    paid_until = best.end_date
    start = best.start_date
    total_days = (paid_until - start).days + 1
    days_left = (paid_until - today).days
    # Progress bar shows "days remaining" (100% = fully paid, 0% = expired)
    pct = max(0, min(100, (days_left + 1) / total_days * 100)) if total_days > 0 else 0
    return {
        "paid_until": paid_until,
        "pct": round(pct, 1),
        "days_left": days_left,
        "expired": days_left < 0,
    }


