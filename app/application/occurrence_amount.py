"""Сумма экземпляра плановой операции: правка одного платежа.

В календаре можно открыть один платёж (скажем, 10 ₽) и поставить ему 15 —
меняется только этот экземпляр, остальные повторы и сам шаблон остаются
как были. Своя сумма пишется в `operation_occurrences.amount_override`;
пусто — значит сумма шаблона.

Правило: показывать и считать экземпляр нужно по его сумме, если она
задана. Выражения ниже — одна формулировка на всех (бюджет, план,
главная, напоминания, проведение), как OP_OCC_DATE для перенесённой даты.
Страж — tests/test_domain/test_occurrence_amount_guard.py.
"""
from decimal import Decimal

from sqlalchemy import func

from app.infrastructure.db.models import OperationOccurrence, OperationTemplateModel

# Для SQL: запрос должен соединять экземпляры с шаблонами.
OP_OCC_AMOUNT = func.coalesce(
    OperationOccurrence.amount_override,
    OperationTemplateModel.amount,
)


def occurrence_amount(occ: OperationOccurrence, tmpl: OperationTemplateModel | None) -> Decimal | None:
    """Сумма экземпляра для Python-кода: своя, иначе шаблона (None — не задана)."""
    if occ.amount_override is not None:
        return occ.amount_override
    return series_amount(tmpl)


def series_amount(tmpl: OperationTemplateModel | None) -> Decimal | None:
    """Сумма всех повторов (шаблона) — для подсказки «обычно …» у экземпляра."""
    return tmpl.amount if tmpl is not None else None
