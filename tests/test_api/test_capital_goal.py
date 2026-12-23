"""Цель по чистому капиталу: «хочу N ₽ к такой-то дате».

Смысл раздела — не красивая цифра, а честный ответ «успеваю или нет».
Поэтому проверяем три вещи: прогресс считается от точки старта, темп
берётся по закрытым месяцам, а вывод «успеваю» сходится с арифметикой.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import JSON, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.db.models import CapitalGoalModel, TransactionFeed, WalletBalance
from app.infrastructure.db.session import Base, get_db
from app.main import app
from app.utils.clock import today_local

ACCT = 1
TODAY = today_local()


@pytest.fixture()
def engine():
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine):
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()


@pytest.fixture()
def client(db):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    from app.api.v2.deps import get_user_id
    app.dependency_overrides[get_user_id] = lambda: ACCT
    yield TestClient(app)
    app.dependency_overrides.clear()


def _wallet(db, wid, balance, wtype="REGULAR"):
    # is_archived задаём явно: на SQLite server_default="false" ложится
    # строкой и фильтр `== False` такую запись не находит.
    db.add(WalletBalance(
        wallet_id=wid, account_id=ACCT, title=f"W{wid}", currency="RUB",
        wallet_type=wtype, balance=Decimal(str(balance)), is_archived=False,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    ))
    db.flush()


def _month_start(d: date, back: int) -> date:
    y, m = d.year, d.month
    for _ in range(back):
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return date(y, m, 1)


def _op(db, tid, op_type, amount, months_back=1, wallet_id=1):
    """Операция в середине месяца, отстоящего на months_back назад."""
    d = _month_start(TODAY, months_back) + timedelta(days=14)
    db.add(TransactionFeed(
        transaction_id=tid, account_id=ACCT, operation_type=op_type,
        amount=Decimal(str(amount)), currency="RUB", wallet_id=wallet_id,
        description="", occurred_at=datetime(d.year, d.month, d.day, tzinfo=timezone.utc),
    ))
    db.flush()


def _goal(db, target, target_date, start, start_date=None):
    db.add(CapitalGoalModel(
        account_id=ACCT, target_amount=Decimal(str(target)), target_date=target_date,
        start_amount=Decimal(str(start)), start_date=start_date or TODAY,
    ))
    db.flush()


# ── Без цели ──────────────────────────────────────────────────────────────────

class TestNoGoal:
    def test_capital_is_shown_even_without_a_goal(self, client, db):
        _wallet(db, 1, 500_000)
        r = client.get("/api/v2/capital-goal")
        assert r.status_code == 200
        body = r.json()
        assert body["goal"] is None
        assert body["current_capital"] == 500_000
        assert body["remaining"] is None

    def test_credit_debt_lowers_capital(self, client, db):
        _wallet(db, 1, 500_000)
        _wallet(db, 2, -120_000, wtype="CREDIT")
        body = client.get("/api/v2/capital-goal").json()
        assert body["current_capital"] == 380_000


# ── Постановка цели ───────────────────────────────────────────────────────────

class TestSetGoal:
    def test_start_point_is_fixed_at_the_current_capital(self, client, db):
        _wallet(db, 1, 500_000)
        r = client.put("/api/v2/capital-goal", json={
            "target_amount": 1_000_000, "target_date": str(TODAY + timedelta(days=365)),
        })
        assert r.status_code == 200
        goal = r.json()["goal"]
        assert goal["start_amount"] == 500_000
        assert goal["start_date"] == str(TODAY)

    def test_progress_counts_from_the_start_not_from_zero(self, client, db):
        # Старт 500к, цель 1 млн, сейчас 750к — пройдена половина пути,
        # а не три четверти.
        _wallet(db, 1, 750_000)
        _goal(db, 1_000_000, TODAY + timedelta(days=365), start=500_000)
        body = client.get("/api/v2/capital-goal").json()
        assert body["progress_pct"] == 50
        assert body["remaining"] == 250_000

    def test_a_date_in_the_past_is_rejected(self, client, db):
        _wallet(db, 1, 100_000)
        r = client.put("/api/v2/capital-goal", json={
            "target_amount": 200_000, "target_date": str(TODAY - timedelta(days=1)),
        })
        assert r.status_code == 400

    def test_editing_the_goal_keeps_the_start_point(self, client, db):
        _wallet(db, 1, 500_000)
        client.put("/api/v2/capital-goal", json={
            "target_amount": 1_000_000, "target_date": str(TODAY + timedelta(days=365)),
        })
        # Капитал вырос, цель подняли — точка отсчёта прежняя.
        db.query(WalletBalance).filter(WalletBalance.wallet_id == 1).update(
            {"balance": Decimal("700000")}
        )
        db.flush()
        r = client.put("/api/v2/capital-goal", json={
            "target_amount": 1_500_000, "target_date": str(TODAY + timedelta(days=730)),
        })
        goal = r.json()["goal"]
        assert goal["start_amount"] == 500_000
        assert goal["target_amount"] == 1_500_000

    def test_only_one_goal_per_account(self, client, db):
        _wallet(db, 1, 100_000)
        for amount in (200_000, 300_000):
            client.put("/api/v2/capital-goal", json={
                "target_amount": amount, "target_date": str(TODAY + timedelta(days=200)),
            })
        assert db.query(CapitalGoalModel).count() == 1


# ── Темп и прогноз ────────────────────────────────────────────────────────────

class TestPace:
    def test_pace_is_income_minus_expense_over_closed_months(self, client, db):
        _wallet(db, 1, 300_000)
        _goal(db, 600_000, TODAY + timedelta(days=365), start=300_000)
        for i, m in enumerate((1, 2, 3), start=1):
            _op(db, i, "INCOME", 100_000, months_back=m)
            _op(db, i + 10, "EXPENSE", 40_000, months_back=m)
        body = client.get("/api/v2/capital-goal").json()
        assert body["pace_per_month"] == 60_000
        assert body["pace_months_used"] == 3

    def test_the_current_month_does_not_count(self, client, db):
        # Зарплата этого месяца пришла, расходы ещё нет — иначе темп
        # показал бы вымышленный рывок.
        _wallet(db, 1, 300_000)
        _goal(db, 600_000, TODAY + timedelta(days=365), start=300_000)
        _op(db, 1, "INCOME", 300_000, months_back=0)
        body = client.get("/api/v2/capital-goal").json()
        assert body["pace_per_month"] == 0

    def test_transfers_do_not_change_the_pace(self, client, db):
        _wallet(db, 1, 300_000)
        _goal(db, 600_000, TODAY + timedelta(days=365), start=300_000)
        db.add(TransactionFeed(
            transaction_id=1, account_id=ACCT, operation_type="TRANSFER",
            amount=Decimal("200000"), currency="RUB",
            from_wallet_id=1, to_wallet_id=2, description="",
            occurred_at=datetime(
                _month_start(TODAY, 1).year, _month_start(TODAY, 1).month, 14,
                tzinfo=timezone.utc,
            ),
        ))
        db.flush()
        body = client.get("/api/v2/capital-goal").json()
        assert body["pace_per_month"] == 0

    def test_spending_more_than_earning_gives_a_negative_pace(self, client, db):
        _wallet(db, 1, 300_000)
        _goal(db, 600_000, TODAY + timedelta(days=365), start=300_000)
        _op(db, 1, "INCOME", 30_000, months_back=1)
        _op(db, 2, "EXPENSE", 90_000, months_back=1)
        body = client.get("/api/v2/capital-goal").json()
        assert body["pace_per_month"] == pytest.approx(-20_000)
        assert body["on_track"] is False
        assert body["forecast_date"] is None


# ── Успеваю или нет ───────────────────────────────────────────────────────────

class TestOnTrack:
    def test_pace_above_the_required_rate_means_on_track(self, client, db):
        # До цели 300к, срок ~12 месяцев → нужно ~25к/мес; темп 60к.
        _wallet(db, 1, 300_000)
        _goal(db, 600_000, TODAY + timedelta(days=365), start=300_000)
        for i, m in enumerate((1, 2, 3), start=1):
            _op(db, i, "INCOME", 100_000, months_back=m)
            _op(db, i + 10, "EXPENSE", 40_000, months_back=m)
        body = client.get("/api/v2/capital-goal").json()
        assert body["need_per_month"] < body["pace_per_month"]
        assert body["on_track"] is True
        assert body["forecast_date"] is not None

    def test_pace_below_the_required_rate_means_behind(self, client, db):
        # До цели 300к, срок ~3 месяца → нужно ~100к/мес; темп 10к.
        _wallet(db, 1, 300_000)
        _goal(db, 600_000, TODAY + timedelta(days=92), start=300_000)
        _op(db, 1, "INCOME", 40_000, months_back=1)
        _op(db, 2, "EXPENSE", 30_000, months_back=1)
        body = client.get("/api/v2/capital-goal").json()
        assert body["on_track"] is False

    def test_no_movement_at_all_is_not_on_track(self, client, db):
        _wallet(db, 1, 300_000)
        _goal(db, 600_000, TODAY + timedelta(days=365), start=300_000)
        body = client.get("/api/v2/capital-goal").json()
        assert body["pace_per_month"] == 0
        assert body["on_track"] is False
        assert body["forecast_date"] is None

    def test_a_reached_goal_is_done_regardless_of_pace(self, client, db):
        _wallet(db, 1, 1_200_000)
        _goal(db, 1_000_000, TODAY + timedelta(days=365), start=500_000)
        body = client.get("/api/v2/capital-goal").json()
        assert body["remaining"] <= 0
        assert body["progress_pct"] == 100
        assert body["on_track"] is True
        assert body["forecast_date"] == str(TODAY)


# ── Снятие цели ───────────────────────────────────────────────────────────────

class TestDeleteGoal:
    def test_goal_can_be_dropped(self, client, db):
        _wallet(db, 1, 100_000)
        _goal(db, 200_000, TODAY + timedelta(days=200), start=100_000)
        assert client.delete("/api/v2/capital-goal").status_code == 204
        assert client.get("/api/v2/capital-goal").json()["goal"] is None

    def test_dropping_a_missing_goal_is_not_an_error(self, client, db):
        _wallet(db, 1, 100_000)
        assert client.delete("/api/v2/capital-goal").status_code == 204
