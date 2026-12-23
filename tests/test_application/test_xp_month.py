"""XP по месяцам — по московским суткам.

«XP за этот месяц» считался с 1-го числа по UTC (с 03:00 по Москве), а
рекорд месяца группировался сырым SQL через DATE_TRUNC по UTC — к тому же
на SQLite запрос не шёл вовсе, и /profile отвечал 500.
"""
from datetime import datetime, timezone
from unittest.mock import patch

from app.application.xp import XpService
from app.infrastructure.db.models import XpEvent
from app.utils import clock

USER = 1


def _xp(db, n, amount, at):
    db.add(XpEvent(user_id=USER, source_event_id=n, xp_amount=amount, reason="test", created_at=at))
    db.flush()


def test_xp_earned_after_moscow_midnight_counts_for_the_new_month(db_session):
    # 30.11 22:30 UTC — это уже 1 декабря 01:30 по Москве
    _xp(db_session, 1, 10, datetime(2026, 11, 30, 22, 30, tzinfo=timezone.utc))
    # 30.11 20:00 UTC — ещё 30 ноября (23:00 по Москве)
    _xp(db_session, 2, 5, datetime(2026, 11, 30, 20, 0, tzinfo=timezone.utc))

    with patch.object(clock, "now_utc", return_value=datetime(2026, 12, 15, 9, 0, tzinfo=timezone.utc)):
        profile = XpService(db_session).get_xp_profile(USER)

    assert profile["xp_this_month"] == 10


def test_record_month_groups_by_moscow_months(db_session):
    # Ноябрь по Москве: 5 + 7 = 12; декабрь по Москве: 10 + 4 = 14.
    # По UTC было бы иначе: ноябрь 5 + 7 + 10 = 22.
    _xp(db_session, 1, 5, datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc))
    _xp(db_session, 2, 7, datetime(2026, 11, 30, 20, 0, tzinfo=timezone.utc))
    _xp(db_session, 3, 10, datetime(2026, 11, 30, 22, 30, tzinfo=timezone.utc))
    _xp(db_session, 4, 4, datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc))

    assert XpService(db_session)._xp_record_month(USER) == 14
