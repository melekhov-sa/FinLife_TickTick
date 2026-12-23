"""Бюджетный день операции: по нему её относят к дню, неделе и месяцу бюджета.

Правило: если месяц бюджета выбран вручную (зарплата 31 января «по
смыслу» февральская), считается он; иначе — день операции по Москве.

Это дата, а не момент времени, и сравнивать её надо с датами:
  BUDGET_DAY >= date(2027, 1, 1), BUDGET_DAY < date(2027, 2, 1).
Раньше здесь был coalesce(budget_month::timestamptz, occurred_at) и
границы datetime(y, m, 1) без пояса. База читает такие границы как
полночь UTC, то есть 03:00 по Москве: всё, что потрачено в первые три
часа месяца, уходило в прошлый месяц. А на SQLite приведение даты к
TIMESTAMP давало число, и операции с выбранным месяцем терялись.

Выражение одно на всех — матрицу бюджета, точность плана, подсказку
плана, аналитику и список операций, — чтобы цифры везде совпадали.
"""
from sqlalchemy import func

from app.infrastructure.db.models import TransactionFeed
from app.utils.clock import local_date

BUDGET_DAY = func.coalesce(
    TransactionFeed.budget_month,
    local_date(TransactionFeed.occurred_at),
)
