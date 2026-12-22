"""
Блок «Сегодня» и ближайшие платежи на дашборде: шаблоны, события и
привычки догружаются пачкой (prefetch_into), а не запросом на каждое
вхождение. Просроченные вхождения ничем не ограничены, так что N+1 здесь
рос бы вместе с хвостом невыполненного.
"""
from app.application.dashboard import DashboardService

from tests.test_application.test_plan_summary_queries import (  # noqa: F401 — фикстура
    ACCT,
    TODAY,
    _add_batch,
    _count_queries,
    mixed,
)


def _run(db):
    svc = DashboardService(db)
    return svc.get_today_block(ACCT, TODAY), svc.get_upcoming_payments(ACCT, TODAY)


def test_today_block_query_count_does_not_grow(mixed):
    db = mixed
    _add_batch(db, 100)
    with_15 = _count_queries(db, lambda: _run(db))
    _add_batch(db, 200)
    with_30 = _count_queries(db, lambda: _run(db))
    assert with_30 == with_15, f"запросов стало {with_30} вместо {with_15}"


def test_today_block_still_lists_items(mixed):
    db = mixed
    _add_batch(db, 100)
    today_block, _ = _run(db)
    blob = repr(today_block)
    # по виду дел из батча: задача, привычка и событие попали в блок
    for title in ("'T100'", "'H100'", "'E100'"):
        assert title in blob, title
