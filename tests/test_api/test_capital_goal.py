"""Цель по чистому капиталу: «хочу N ₽ к такой-то дате».

Смысл раздела — не красивая цифра, а честный ответ «успеваю или нет».
Поэтому проверяем три вещи: прогресс считается от точки старта, темп
берётся по закрытым месяцам, а вывод «успеваю» сходится с арифметикой.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.db.models import CapitalGoalModel, TransactionFeed, WalletBalance
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils.clock import today_local

ACCT = 1
TODAY = today_local()


@pytest.fixture()
def db(db_session):
    # Общая база тестов (tests/conftest.py): SQLite в памяти, в CI — Postgres.
    return db_session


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
    def test_pace_is_capital_growth_over_closed_months(self, client, db):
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
        # Перевод между своими рублёвыми кошельками капитал не меняет.
        _wallet(db, 1, 100_000)
        _wallet(db, 2, 200_000, wtype="SAVINGS")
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


# ── Прогресс как доля пути, в том числе из минуса ─────────────────────────────

class TestProgressFromMinus:
    """Пример из постановки: сегодня −1000, цель 500.

    Завтра −1050 — прогресс отрицательный; потом −900 — положительный.
    """

    def test_falling_below_the_start_gives_negative_progress(self, client, db):
        _wallet(db, 1, -1050, wtype="CREDIT")
        _goal(db, 500, TODAY + timedelta(days=365), start=-1000)
        body = client.get("/api/v2/capital-goal").json()
        assert body["progress"] == pytest.approx(-3.3)
        # Старым клиентам — по-прежнему в рамках 0..100.
        assert body["progress_pct"] == 0

    def test_rising_above_the_start_gives_positive_progress(self, client, db):
        _wallet(db, 1, -900, wtype="CREDIT")
        _goal(db, 500, TODAY + timedelta(days=365), start=-1000)
        body = client.get("/api/v2/capital-goal").json()
        assert body["progress"] == pytest.approx(6.7)
        assert body["remaining"] == 1400

    def test_overshooting_the_goal_goes_past_100(self, client, db):
        _wallet(db, 1, 800)
        _goal(db, 500, TODAY + timedelta(days=365), start=-1000)
        body = client.get("/api/v2/capital-goal").json()
        assert body["progress"] == pytest.approx(120.0)
        assert body["progress_pct"] == 100

    def test_a_goal_below_zero_can_be_set_from_a_deeper_minus(self, client, db):
        # «Выйти из минуса хотя бы до −100 000».
        _wallet(db, 1, -300_000, wtype="CREDIT")
        r = client.put("/api/v2/capital-goal", json={
            "target_amount": -100_000, "target_date": str(TODAY + timedelta(days=200)),
        })
        assert r.status_code == 200
        assert r.json()["goal"]["start_amount"] == -300_000

    def test_a_goal_not_above_the_current_capital_is_rejected(self, client, db):
        _wallet(db, 1, 100_000)
        r = client.put("/api/v2/capital-goal", json={
            "target_amount": 50_000, "target_date": str(TODAY + timedelta(days=200)),
        })
        assert r.status_code == 400
        assert "больше текущего капитала" in r.json()["detail"]

    def test_restart_moves_the_start_to_today(self, client, db):
        _wallet(db, 1, 700_000)
        _goal(db, 1_000_000, TODAY + timedelta(days=365), start=500_000,
              start_date=TODAY - timedelta(days=100))
        r = client.put("/api/v2/capital-goal", json={
            "target_amount": 1_000_000, "target_date": str(TODAY + timedelta(days=365)),
            "restart": True,
        })
        assert r.status_code == 200
        body = r.json()
        assert body["goal"]["start_amount"] == 700_000
        assert body["goal"]["start_date"] == str(TODAY)
        assert body["progress"] == 0


# ── Динамика: день, неделя, месяц ─────────────────────────────────────────────

def _op_on(db, tid, op_type, amount, days_ago, wallet_id=1):
    """Операция в полдень по Москве days_ago дней назад."""
    from app.utils.clock import local_midnight
    at = local_midnight(TODAY - timedelta(days=days_ago)) + timedelta(hours=12)
    db.add(TransactionFeed(
        transaction_id=tid, account_id=ACCT, operation_type=op_type,
        amount=Decimal(str(amount)), currency="RUB", wallet_id=wallet_id,
        description="", occurred_at=at,
    ))
    db.flush()


class TestDynamics:
    def test_changes_for_day_week_and_month(self, client, db):
        _wallet(db, 1, 100_000)
        _op_on(db, 1, "INCOME", 1_000, days_ago=0)    # сегодня
        _op_on(db, 2, "INCOME", 2_000, days_ago=3)    # на этой неделе
        _op_on(db, 3, "EXPENSE", 500, days_ago=20)    # в этом месяце
        _op_on(db, 4, "INCOME", 9_000, days_ago=40)   # раньше
        body = client.get("/api/v2/capital-goal").json()
        assert body["delta_day"] == 1_000
        assert body["delta_week"] == 3_000
        assert body["delta_month"] == 2_500

    def test_changes_in_points_of_progress(self, client, db):
        # Путь 1500 ₽: +15 ₽ за день — это +1 п.п.
        _wallet(db, 1, -985, wtype="CREDIT")
        _op_on(db, 1, "INCOME", 15, days_ago=0)
        _goal(db, 500, TODAY + timedelta(days=365), start=-1000)
        body = client.get("/api/v2/capital-goal").json()
        assert body["delta_day_pp"] == pytest.approx(1.0)

    def test_history_ends_with_todays_capital(self, client, db):
        # Полгода по дням: «Полгода» — период по умолчанию на карточке, и
        # он, как «1 мес» и «3 мес», рисуется без второго запроса.
        _wallet(db, 1, 100_000)
        _op_on(db, 1, "INCOME", 10_000, days_ago=5)
        body = client.get("/api/v2/capital-goal").json()
        hist = body["history"]
        assert len(hist) == 184
        assert hist[-1] == {"date": str(TODAY), "value": 100_000}
        assert hist[0]["value"] == 90_000


# ── История за выбранный период (кнопки на карточке) ─────────────────────────

class TestHistoryRange:
    """3 мес / полгода / год / 3 года — точки идут до сегодня ровным шагом."""

    @pytest.mark.parametrize("period, points, step", [
        ("3m", 91, 1), ("6m", 184, 1), ("1y", 122, 3), ("3y", 157, 7),
    ])
    def test_points_end_today_with_even_step(self, client, db, period, points, step):
        _wallet(db, 1, 100_000)
        hist = client.get(f"/api/v2/capital-goal/history?period={period}").json()
        assert len(hist) == points
        assert hist[-1] == {"date": str(TODAY), "value": 100_000}
        days = [date.fromisoformat(p["date"]) for p in hist]
        assert all((b - a).days == step for a, b in zip(days[:-1], days[1:], strict=True))

    def test_values_match_the_daily_history(self, client, db):
        _wallet(db, 1, 100_000)
        _op_on(db, 1, "INCOME", 10_000, days_ago=200)
        _op_on(db, 2, "EXPENSE", 4_000, days_ago=20)
        hist = {p["date"]: p["value"] for p in client.get("/api/v2/capital-goal/history?period=1y").json()}
        assert hist[str(TODAY)] == 100_000
        assert hist[str(TODAY - timedelta(days=21))] == 104_000   # до расхода
        assert hist[str(TODAY - timedelta(days=201))] == 94_000   # до дохода

    @pytest.mark.parametrize("period", ["1y", "3y"])
    def test_sparse_periods_keep_true_peak_and_low(self, client, db, period):
        """Шаг 3/7 дней не прячет пик и провал: их суммы подписаны на графике."""
        _wallet(db, 1, 100_000)
        _op_on(db, 1, "INCOME", 50_000, days_ago=10)   # пик в конце дня −10 …
        _op_on(db, 2, "EXPENSE", 50_000, days_ago=9)   # … и сразу вниз
        _op_on(db, 3, "EXPENSE", 30_000, days_ago=20)  # провал в конце дня −20 …
        _op_on(db, 4, "INCOME", 30_000, days_ago=19)   # … и сразу вверх
        hist = client.get(f"/api/v2/capital-goal/history?period={period}").json()
        values = {p["date"]: p["value"] for p in hist}
        assert values[str(TODAY - timedelta(days=10))] == 150_000
        assert values[str(TODAY - timedelta(days=20))] == 70_000
        assert max(values.values()) == 150_000
        assert min(values.values()) == 70_000
        dates = [p["date"] for p in hist]
        assert dates == sorted(dates) and len(set(dates)) == len(dates)

    def test_default_is_three_months(self, client, db):
        _wallet(db, 1, 100)
        assert len(client.get("/api/v2/capital-goal/history").json()) == 91

    def test_bad_period_is_400_with_text(self, client, db):
        r = client.get("/api/v2/capital-goal/history?period=5y")
        assert r.status_code == 400
        assert "3m" in r.json()["detail"]
