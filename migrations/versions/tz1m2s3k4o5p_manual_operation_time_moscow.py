"""Время операций, введённое вручную, — по Москве (шаг 2б)

До исправления 01c1963 форма слала время без пояса («2026-12-23T19:28»),
а сервер считал его UTC: операция, введённая на 19:28, ложилась на
22:28 по Москве, а введённая на 22:00 — уже на следующие сутки. На проде
так записано около 30 операций (проверено 23.12.2026).

Время без пояса в событиях операций бывает двух видов:
- серверные часы старого кода (utcnow()) — это UTC, и оно верное. Его
  узнаём по микросекундам (руками их не вводят) или по тому, что оно
  совпадает со временем записи события (event_log.created_at);
- введённое человеком — часы пользователя (TIMEZONE, Москва).
Первому дописываем явный «+00:00», смысл не меняется. Второе получает
московский пояс: момент встаёт на 3 часа раньше — туда, где его вводили.

У ручных записей меняется момент в событии (payload и event_log.occurred_at)
и в ленте операций. Ленту и event_log.occurred_at трогаем, только если
там ещё лежит прежнее неверное значение: операцию могли поправить позже.

Идемпотентна: после неё времени без пояса в событиях операций не
остаётся, повторный запуск ничего не найдёт. Строку, которую не удалось
разобрать, пропускает с предупреждением в лог — запуск приложения из-за
неё не встанет.

Revision ID: tz1m2s3k4o5p
Revises: ob6s1o2u3r4c
"""
import os
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from alembic import op

revision = "tz1m2s3k4o5p"
down_revision = "ob6s1o2u3r4c"
branch_labels = None
depends_on = None

_HAS_ZONE = re.compile(r"([+-]\d{2}:?\d{2}|Z)$")
# Серверные часы: время в событии и время его записи почти совпадают
_SAME_MOMENT = timedelta(minutes=10)


def fixed_moment(value, recorded_at: datetime | None, tz) -> tuple[str, datetime] | None:
    """(строка для события, момент) для времени без пояса; None — не трогать."""
    if not isinstance(value, str) or not value or _HAS_ZONE.search(value):
        return None
    try:
        wall = datetime.fromisoformat(value)
    except ValueError:
        print(f"  [время операций] не разобрано, пропущено: {value!r}")
        return None
    as_utc = wall.replace(tzinfo=timezone.utc)
    if recorded_at is not None and recorded_at.tzinfo is None:
        recorded_at = recorded_at.replace(tzinfo=timezone.utc)
    same_moment = recorded_at is not None and abs(as_utc - recorded_at) < _SAME_MOMENT
    if wall.microsecond or same_moment:
        moment = as_utc  # серверные часы: это UTC, только пишем явно
    else:
        moment = wall.replace(tzinfo=tz)  # введено человеком: часы пользователя
    return moment.isoformat(), moment


def upgrade() -> None:
    bind = op.get_bind()
    tz = ZoneInfo(os.environ.get("TIMEZONE") or "Europe/Moscow")
    rows = bind.execute(sa.text(
        """
        SELECT id, account_id, created_at,
               payload_json->>'occurred_at' AS occurred_at,
               payload_json->>'transaction_id' AS transaction_id
        FROM event_log
        WHERE event_type IN ('transaction_created', 'transaction_updated')
          AND payload_json->>'occurred_at' IS NOT NULL
        ORDER BY id
        """
    )).fetchall()

    marked = moved = 0
    for r in rows:
        fixed = fixed_moment(r.occurred_at, r.created_at, tz)
        if fixed is None:
            continue
        new_value, moment = fixed
        old = datetime.fromisoformat(r.occurred_at).replace(tzinfo=timezone.utc)
        bind.execute(
            sa.text(
                "UPDATE event_log SET payload_json = jsonb_set("
                "payload_json, '{occurred_at}', to_jsonb(CAST(:value AS text))) "
                "WHERE id = :id"
            ),
            {"value": new_value, "id": r.id},
        )
        if moment == old:
            marked += 1
            continue
        moved += 1
        bind.execute(
            sa.text("UPDATE event_log SET occurred_at = :moment WHERE id = :id AND occurred_at = :old"),
            {"moment": moment, "id": r.id, "old": old},
        )
        if r.transaction_id and str(r.transaction_id).isdigit():
            bind.execute(
                sa.text(
                    "UPDATE transactions_feed SET occurred_at = :moment "
                    "WHERE transaction_id = :tid AND account_id = :acct AND occurred_at = :old"
                ),
                {"moment": moment, "tid": int(r.transaction_id), "acct": r.account_id, "old": old},
            )
    print(f"  [время операций] ручных — передвинуто: {moved}, серверных — помечено UTC: {marked}")


def downgrade() -> None:
    # Обратно в неверное время не возвращаем: прежние значения были ошибкой,
    # а код прошлой версии работает и с исправленными.
    pass
