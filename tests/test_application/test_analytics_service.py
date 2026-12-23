"""Аналитика денег: месяц — по Москве, а не по UTC.

Сервер и база живут в UTC: граница «1 января» без пояса означала 03:00
по Москве, а to_char(occurred_at) брал месяц по UTC. Операция в 00:30
1 января попадала в декабрь.
"""
from datetime import date, datetime, timezone
from decimal import Decimal

from app.application.analytics import AnalyticsService
from app.infrastructure.db.models import CategoryInfo, TransactionFeed

ACCT = 1
DEC_31_2330 = datetime(2026, 12, 31, 20, 30, tzinfo=timezone.utc)  # 23:30 31.12 по Москве
JAN_01_0030 = datetime(2026, 12, 31, 21, 30, tzinfo=timezone.utc)  # 00:30 01.01 по Москве


def _tx(db, tid, moment, amount, kind="EXPENSE"):
    db.add(TransactionFeed(
        transaction_id=tid, account_id=ACCT, operation_type=kind,
        amount=Decimal(amount), currency="RUB", wallet_id=1, category_id=1,
        description="", occurred_at=moment,
    ))
    db.flush()


def test_monthly_trend_uses_moscow_month(db_session):
    _tx(db_session, 1, DEC_31_2330, "300")
    _tx(db_session, 2, JAN_01_0030, "700")
    _tx(db_session, 3, JAN_01_0030, "5000", kind="INCOME")

    trend = AnalyticsService(db_session).get_monthly_trend(
        ACCT, "RUB", months=2, today=date(2027, 1, 10),
    )

    assert [(m["month"], m["income"], m["expense"]) for m in trend] == [
        ("2026-12", 0, 300.0),
        ("2027-01", 5000.0, 700.0),
    ]


def test_category_breakdown_uses_moscow_month(db_session):
    db_session.add(CategoryInfo(
        category_id=1, account_id=ACCT, title="Еда", category_type="EXPENSE",
        is_system=False, is_archived=False, created_at=datetime(2026, 1, 1),
    ))
    _tx(db_session, 1, DEC_31_2330, "300")
    _tx(db_session, 2, JAN_01_0030, "700")

    items = AnalyticsService(db_session).get_category_breakdown(ACCT, "RUB", "EXPENSE", "2027-01")

    assert [(i["category_name"], i["amount"]) for i in items] == [("Еда", 700.0)]


def test_plan_accuracy_fact_uses_moscow_month(db_session):
    """Точность плана берёт факт тем же бюджетным днём, что и матрица бюджета."""
    from app.application.plan_accuracy import build_fact_plan_maps

    _tx(db_session, 1, DEC_31_2330, "300")
    _tx(db_session, 2, JAN_01_0030, "700")

    fact_map, _, _, _ = build_fact_plan_maps(
        db_session, ACCT, [(2026, 12), (2027, 1)], date(2026, 12, 1), date(2027, 2, 1),
    )

    assert fact_map[(2026, 12, 1, "EXPENSE")] == 300.0
    assert fact_map[(2027, 1, 1, "EXPENSE")] == 700.0
