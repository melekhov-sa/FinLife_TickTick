"""Миграция tz1m2s3k4o5p: ручное время операций — на московский момент.

Разбор одной записи проверяем везде; весь проход по базе — только на
Postgres (jsonb_set, ->>, timestamptz), то есть в CI-джобе на Postgres.
"""
import importlib.util
import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.infrastructure.db.models import EventLog, TransactionFeed

MSK = ZoneInfo("Europe/Moscow")
_PATH = Path(__file__).resolve().parents[2] / "migrations" / "versions" / "tz1m2s3k4o5p_manual_operation_time_moscow.py"


def _migration():
    spec = importlib.util.spec_from_file_location("mig_manual_time", _PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixed_moment = _migration().fixed_moment
RECORDED = datetime(2026, 12, 23, 16, 30, 5, tzinfo=timezone.utc)  # 19:30 по Москве


class TestFixedMoment:
    def test_manual_time_becomes_moscow(self):
        value, moment = fixed_moment("2026-12-23T19:28:00", RECORDED, MSK)
        assert value == "2026-12-23T19:28:00+03:00"
        assert moment == datetime(2026, 12, 23, 16, 28, tzinfo=timezone.utc)

    def test_server_clock_with_microseconds_stays_utc(self):
        value, moment = fixed_moment("2026-02-18T16:29:55.757911",
                                     datetime(2026, 2, 18, 16, 29, 56, tzinfo=timezone.utc), MSK)
        assert value == "2026-02-18T16:29:55.757911+00:00"
        assert moment == datetime(2026, 2, 18, 16, 29, 55, 757911, tzinfo=timezone.utc)

    def test_server_clock_matching_record_time_stays_utc(self):
        """Ровно 0 микросекунд у серверных часов — но совпало со временем записи."""
        value, moment = fixed_moment("2026-12-23T16:30:00", RECORDED, MSK)
        assert moment == datetime(2026, 12, 23, 16, 30, tzinfo=timezone.utc)

    def test_naive_record_time_is_utc(self):
        """SQLite отдаёт created_at без пояса — это UTC."""
        _, moment = fixed_moment("2026-12-23T16:30:00", RECORDED.replace(tzinfo=None), MSK)
        assert moment == datetime(2026, 12, 23, 16, 30, tzinfo=timezone.utc)

    @pytest.mark.parametrize("value", [
        "2026-12-23T19:28:00+03:00", "2026-12-23T16:28:00Z", "", None, 42, "вчера",
    ])
    def test_leaves_alone(self, value):
        assert fixed_moment(value, RECORDED, MSK) is None


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="jsonb_set и timestamptz — только Postgres")
def test_upgrade_moves_manual_time_and_keeps_edited_rows(db_session):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    def event(eid, tid, sent, recorded):
        bad = datetime.fromisoformat(sent).replace(tzinfo=timezone.utc)
        db_session.add(EventLog(
            id=eid, account_id=1, event_type="transaction_created",
            payload_json={"transaction_id": tid, "occurred_at": sent},
            occurred_at=bad, created_at=recorded,
        ))
        db_session.add(TransactionFeed(
            transaction_id=tid, account_id=1, operation_type="EXPENSE", amount=Decimal("1"),
            currency="RUB", wallet_id=1, category_id=1, description="", occurred_at=bad,
        ))

    event(900001, 900001, "2026-12-23T19:28:00", RECORDED)                    # ручное
    event(900002, 900002, "2026-02-18T16:29:55.757911",
          datetime(2026, 2, 18, 16, 29, 56, tzinfo=timezone.utc))              # серверное
    event(900003, 900003, "2026-07-07T12:00:00", RECORDED)                    # ручное, но
    db_session.flush()
    edited = datetime(2026, 7, 8, 9, 0, tzinfo=timezone.utc)
    db_session.get(TransactionFeed, 900003).occurred_at = edited              # …потом поправили
    db_session.flush()

    conn = db_session.connection()
    with Operations.context(MigrationContext.configure(conn)):
        _migration().upgrade()
    db_session.expire_all()

    def feed(tid):
        return db_session.get(TransactionFeed, tid).occurred_at

    def ev(eid):
        return db_session.get(EventLog, eid)

    assert feed(900001) == datetime(2026, 12, 23, 16, 28, tzinfo=timezone.utc)
    assert ev(900001).occurred_at == datetime(2026, 12, 23, 16, 28, tzinfo=timezone.utc)
    assert ev(900001).payload_json["occurred_at"] == "2026-12-23T19:28:00+03:00"

    assert feed(900002) == datetime(2026, 2, 18, 16, 29, 55, 757911, tzinfo=timezone.utc)
    assert ev(900002).payload_json["occurred_at"] == "2026-02-18T16:29:55.757911+00:00"

    assert feed(900003) == edited  # правку не трогаем
    assert ev(900003).payload_json["occurred_at"] == "2026-07-07T12:00:00+03:00"

    # повторный запуск ничего не меняет
    with Operations.context(MigrationContext.configure(conn)):
        _migration().upgrade()
    db_session.expire_all()
    assert feed(900001) == datetime(2026, 12, 23, 16, 28, tzinfo=timezone.utc)
