"""Operation Template use cases - planned financial operations"""
from decimal import Decimal
from sqlalchemy.orm import Session

from app.infrastructure.eventlog.repository import EventLogRepository
from app.infrastructure.db.models import OperationTemplateModel, WalletBalance
from app.domain.operation_template import OperationTemplate
from app.readmodels.projectors.operation_templates import OperationTemplatesProjector
from app.application.recurrence_rules import CreateRecurrenceRuleUseCase
from app.application.id_sequence import next_entity_id


class OperationTemplateValidationError(ValueError):
    pass


MONEY_FIELDS = {"kind", "amount", "wallet_id", "destination_wallet_id", "category_id"}


class CreateOperationTemplateUseCase:
    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(
        self,
        account_id: int,
        title: str,
        freq: str,
        interval: int,
        start_date: str,
        kind: str,
        amount: str,
        wallet_id: int | None = None,
        category_id: int | None = None,
        note: str | None = None,
        active_until: str | None = None,
        work_category_id: int | None = None,
        by_weekday: str | None = None,
        by_monthday: int | None = None,
        destination_wallet_id: int | None = None,
        actor_user_id: int | None = None,
    ) -> int:
        title = title.strip()
        if not title:
            raise OperationTemplateValidationError("Название не может быть пустым")
        if kind not in ("INCOME", "EXPENSE", "TRANSFER"):
            raise OperationTemplateValidationError(f"Неверный тип операции: {kind}")

        amt = Decimal(amount)
        if amt <= 0:
            raise OperationTemplateValidationError("Сумма должна быть больше нуля")

        if kind in ("INCOME", "EXPENSE"):
            if not wallet_id:
                raise OperationTemplateValidationError("Кошелёк обязателен для дохода/расхода")
            if not category_id:
                raise OperationTemplateValidationError("Категория обязательна для дохода/расхода")
        elif kind == "TRANSFER":
            if not wallet_id:
                raise OperationTemplateValidationError("Кошелёк источника обязателен для перевода")
            if not destination_wallet_id:
                raise OperationTemplateValidationError("Кошелёк назначения обязателен для перевода")
            if wallet_id == destination_wallet_id:
                raise OperationTemplateValidationError("Кошельки источника и назначения должны различаться")

        # --- CREDIT wallet check ---
        if wallet_id:
            credit = self.db.query(WalletBalance.wallet_id).filter(
                WalletBalance.wallet_id == wallet_id,
                WalletBalance.wallet_type == "CREDIT",
            ).first()
            if credit:
                raise OperationTemplateValidationError(
                    "Кредитные кошельки недоступны для плановых операций"
                )

        if destination_wallet_id:
            credit = self.db.query(WalletBalance.wallet_id).filter(
                WalletBalance.wallet_id == destination_wallet_id,
                WalletBalance.wallet_type == "CREDIT",
            ).first()
            if credit:
                raise OperationTemplateValidationError(
                    "Кредитные кошельки недоступны для плановых операций"
                )

        rule_uc = CreateRecurrenceRuleUseCase(self.db)
        rule_id = rule_uc.execute(
            account_id=account_id,
            freq=freq,
            interval=interval,
            start_date=start_date,
            until_date=active_until,
            by_weekday=by_weekday,
            by_monthday=by_monthday,
            actor_user_id=actor_user_id,
        )

        template_id = self._generate_id()
        payload = OperationTemplate.create(
            account_id=account_id,
            template_id=template_id,
            title=title,
            rule_id=rule_id,
            active_from=start_date,
            kind=kind,
            amount=amount,
            wallet_id=wallet_id,
            destination_wallet_id=destination_wallet_id,
            category_id=category_id,
            note=note,
            active_until=active_until,
            work_category_id=work_category_id,
        )

        self.event_repo.append_event(
            account_id=account_id,
            event_type="operation_template_created",
            payload=payload,
            actor_user_id=actor_user_id,
        )
        OperationTemplatesProjector(self.db).run(account_id, event_types=["operation_template_created"])
        return template_id

    def _generate_id(self) -> int:
        return next_entity_id(
            self.db,
            event_type='operation_template_created',
            payload_key='template_id',
            column=OperationTemplateModel.template_id,
        )


