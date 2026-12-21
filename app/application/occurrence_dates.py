"""Эффективная дата вхождения: перенос конкретного экземпляра.

Перенести вхождение — значит сдвинуть один экземпляр, а не всё правило
повторения. Поэтому `scheduled_date` остаётся нетронутым (он же ключ
уникальности и якорь для генератора вхождений), а новая дата пишется в
`display_date`.

Из этого следует правило: показывать и считать вхождение нужно по
`display_date`, если он есть. Пока это соблюдал только календарь, перенос
в остальном приложении просто не замечали — дашборд рисовал операцию на
прежней дате, а Telegram слал напоминание «завтра» в старый срок.

Выражения ниже — одна формулировка этого правила на всех, чтобы
следующий запрос не завёл свою.
"""
from sqlalchemy import func

from app.infrastructure.db.models import OperationOccurrence, TaskOccurrence

# Плановые операции
OP_OCC_DATE = func.coalesce(
    OperationOccurrence.display_date,
    OperationOccurrence.scheduled_date,
)

# Повторяющиеся задачи
TASK_OCC_DATE = func.coalesce(
    TaskOccurrence.display_date,
    TaskOccurrence.scheduled_date,
)


def effective_date(occ):
    """Дата вхождения для Python-кода (не для SQL).

    Годится и для OperationOccurrence, и для TaskOccurrence.
    """
    return occ.display_date or occ.scheduled_date
