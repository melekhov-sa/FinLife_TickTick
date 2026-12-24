"""Сумма экземпляра плановой операции — одно правило на всех.

Порядок:
1. своя сумма платежа (`operation_occurrences.amount_override`) — в
   календаре открыл платёж на 10 ₽ и поставил 15: меняется только он;
2. график сумм шаблона (`operation_template_amounts`) — «с 1 января
   105 ₽, с 1 июля 115 ₽»: последняя строка с датой не позже даты платежа;
3. сумма шаблона (`operation_templates.amount`) — до первой строки графика.

Дата для графика — scheduled_date, своя дата платежа в серии: перенесённый
платёж остаётся по сумме своего срока.

Показывать и считать экземпляр нужно только через это правило: выражения
ниже — одна формулировка на всех (бюджет, план, главная, напоминания,
проведение), как OP_OCC_DATE для перенесённой даты.
Страж — tests/test_domain/test_occurrence_amount_guard.py.
"""
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select

from app.infrastructure.db.models import (
    OperationOccurrence, OperationTemplateAmount, OperationTemplateModel,
)

# Сумма по графику на дату экземпляра (коррелированный подзапрос).
_SCHEDULED = (
    select(OperationTemplateAmount.amount)
    .where(
        OperationTemplateAmount.template_id == OperationOccurrence.template_id,
        OperationTemplateAmount.effective_from <= OperationOccurrence.scheduled_date,
    )
    .order_by(OperationTemplateAmount.effective_from.desc())
    .limit(1)
    .correlate_except(OperationTemplateAmount)
    .scalar_subquery()
)

# Для SQL: запрос должен соединять экземпляры с шаблонами.
OP_OCC_AMOUNT = func.coalesce(
    OperationOccurrence.amount_override,
    _SCHEDULED,
    OperationTemplateModel.amount,
)


def occurrence_amount(occ: OperationOccurrence, tmpl: OperationTemplateModel | None) -> Decimal | None:
    """Сумма экземпляра для Python-кода (None — не задана)."""
    if occ.amount_override is not None:
        return occ.amount_override
    return series_amount(tmpl, occ.scheduled_date)


def series_amount(tmpl: OperationTemplateModel | None, on: date) -> Decimal | None:
    """Сумма повторов на дату по графику шаблона — «обычно …» у экземпляра."""
    if tmpl is None:
        return None
    amount = tmpl.amount
    for change in tmpl.amount_changes:  # по возрастанию даты
        if change.effective_from > on:
            break
        amount = change.amount
    return amount


def next_amount_change(tmpl: OperationTemplateModel | None, after: date) -> OperationTemplateAmount | None:
    """Ближайшая строка графика позже даты — «с 1 июля станет 115 ₽»."""
    if tmpl is None:
        return None
    return next((c for c in tmpl.amount_changes if c.effective_from > after), None)
