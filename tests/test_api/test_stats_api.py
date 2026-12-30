"""Страница «Статистика»: деньги, задачи, события, привычки.

«Сегодня» зафиксировано — среда, 23 декабря 2026 года: период «месяц» —
1–23 декабря, сравнение — с 1–23 ноября.
"""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.api.v2.deps import get_user_id
from app.infrastructure.db.models import (
    BudgetLine,
    BudgetMonth,
    CalendarEventModel,
    CategoryInfo,
    MandatoryCategory,
    OperationOccurrence,
    OperationTemplateModel,
    RegularCategory,
    EventLog,
    EventOccurrenceModel,
    HabitModel,
    HabitOccurrence,
    TaskModel,
    TaskOccurrence,
    TaskTemplateModel,
    TransactionFeed,
    WalletBalance,
    WorkCategory,
)
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils import clock

ACCT = 1
OTHER = 2
NOW = datetime(2026, 12, 23, 9, 0, tzinfo=timezone.utc)  # 12:00 по Москве
TODAY = date(2026, 12, 23)


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_user_id] = lambda: ACCT
    with patch.object(clock, "now_utc", return_value=NOW):
        yield TestClient(app)
    app.dependency_overrides.clear()


def _at(d: date, hour: int = 12) -> datetime:
    """Момент d в hour:00 по Москве."""
    return clock.local_midnight(d) + timedelta(hours=hour)


_ids = iter(range(1, 100_000))


# ── Деньги ────────────────────────────────────────────────────────────────────

def _cat(db, cid, title, kind="EXPENSE", parent=None, account=ACCT):
    db.add(CategoryInfo(
        category_id=cid, account_id=account, title=title, category_type=kind,
        parent_id=parent, is_archived=False, is_system=False, sort_order=0,
        created_at=NOW, updated_at=NOW,
    ))


def _op(db, kind, amount, d, category_id=None, budget_month=None, account=ACCT, **kw):
    db.add(TransactionFeed(
        transaction_id=next(_ids), account_id=account, operation_type=kind,
        amount=Decimal(str(amount)), currency="RUB", wallet_id=kw.pop("wallet_id", 1),
        category_id=category_id, description=kw.pop("description", ""),
        occurred_at=_at(d), budget_month=budget_month, **kw,
    ))


@pytest.fixture()
def money(db_session):
    db = db_session
    db.add(WalletBalance(
        wallet_id=1, account_id=ACCT, title="Карта", currency="RUB", wallet_type="REGULAR",
        balance=Decimal("100000"), is_archived=False, created_at=NOW,
    ))
    _cat(db, 10, "Еда")
    _cat(db, 11, "Кафе", parent=10)
    _cat(db, 20, "Транспорт")
    _cat(db, 30, "Зарплата", kind="INCOME")
    # Декабрь
    _op(db, "INCOME", 50_000, date(2026, 12, 1), 30)
    _op(db, "EXPENSE", 1_000, date(2026, 12, 5), 11, description="Ужин")
    _op(db, "EXPENSE", 500, date(2026, 12, 10), 20)
    _op(db, "TRANSFER", 7_000, date(2026, 12, 7), wallet_id=None, from_wallet_id=1, to_wallet_id=2)
    # Зарплата 30 ноября «по смыслу» декабрьская
    _op(db, "INCOME", 10_000, date(2026, 11, 30), 30, budget_month=date(2026, 12, 1))
    # Ноябрь: 1–23 — в сравнении, 25-е — уже нет
    _op(db, "EXPENSE", 3_000, date(2026, 11, 5), 10)
    _op(db, "EXPENSE", 9_999, date(2026, 11, 25), 20)
    # Чужие деньги
    _op(db, "EXPENSE", 777_777, date(2026, 12, 6), 10, account=OTHER)
    db.flush()


class TestMoney:
    def test_totals_follow_the_budget_day(self, client, money):
        t = client.get("/api/v2/stats/money?period=month").json()["totals"]
        assert t["income"] == 60_000
        assert t["expense"] == 1_500
        assert t["net"] == 58_500
        assert t["savings_rate"] == 97.5

    def test_comparison_uses_the_same_days_of_last_month(self, client, money):
        body = client.get("/api/v2/stats/money?period=month").json()
        assert body["totals"]["prev_expense"] == 3_000
        assert body["period"]["prev_to"] == "2026-11-23"
        texts = [i["text"] for i in body["insights"]]
        # Изменение расходов объясняется главной статьёй.
        assert any(
            t.startswith("Расходы на 50 % меньше, чем за тот же срок месяцем раньше; "
                         "больше всего снизились траты на «Еда»")
            for t in texts
        ), texts

    def test_subcategories_roll_up_with_change(self, client, money):
        cats = client.get("/api/v2/stats/money?period=month").json()["categories"]
        food = next(c for c in cats if c["title"] == "Еда")
        assert food["amount"] == 1_000
        assert food["prev_amount"] == 3_000
        assert food["change"] == -2_000
        assert cats[0]["title"] == "Еда"

    def test_top_expenses_and_days_without_spending(self, client, money):
        body = client.get("/api/v2/stats/money?period=month").json()
        top = body["top_expenses"][0]
        assert (top["amount"], top["category"], top["description"]) == (1_000, "Кафе", "Ужин")
        # 1–22 декабря (сегодня не в счёт), траты были 5-го и 10-го.
        assert body["totals"]["no_spend_days"] == 20

    def test_series_and_cumulative(self, client, money):
        body = client.get("/api/v2/stats/money?period=month").json()
        assert len(body["series"]) == 31
        assert body["series"][4]["expense"] == 1_000
        assert body["series"][30]["expense"] is None  # 31 декабря ещё впереди
        assert body["cumulative"]["current"][-1] == 1_500
        assert len(body["cumulative"]["previous"]) == 30

    def test_year_buckets_are_months(self, client, money):
        body = client.get("/api/v2/stats/money?period=year").json()
        assert [s["label"] for s in body["series"]][:2] == ["янв", "фев"]
        assert body["series"][11]["expense"] == 1_500

    def test_capital_block_ends_at_todays_capital(self, client, money):
        cap = client.get("/api/v2/stats/money?period=month").json()["capital"]
        assert cap["end"] == 100_000
        assert cap["points"][-1]["date"] == "2026-12-23"

    def test_bad_period_is_422(self, client, money):
        assert client.get("/api/v2/stats/money?period=decade").status_code == 422
        assert client.get("/api/v2/stats/money?offset=1").status_code == 422

    def test_past_period(self, client, money):
        body = client.get("/api/v2/stats/money?period=month&offset=-1").json()
        assert body["period"]["label"] == "Ноябрь 2026"
        assert body["totals"]["expense"] == 12_999


def _money(client, period="month", offset=0):
    resp = client.get(f"/api/v2/stats/money?period={period}&offset={offset}")
    assert resp.status_code == 200, resp.text
    return resp.json()


class TestMoneyWidgets:
    """Блоки вкладки «Деньги» (docs/statistics/finance.md)."""

    def test_savings_block(self, client, money):
        s = _money(client)["savings"]
        assert s["amount"] == 58_500
        assert s["rate"] == 97.5
        assert s["spent_share"] == 2.5
        assert s["is_deficit"] is False
        # Нарастающая доля с начала месяца: 1-го — 100 %, после ужина 5-го — 98,3 %.
        assert s["points"][0]["rate"] == 100.0
        assert s["points"][4]["rate"] == 98.3
        assert s["points"][30]["rate"] is None   # 31-е ещё впереди

    def test_series_result_and_interval_counts(self, client, money):
        body = _money(client)
        assert body["series"][0]["net"] == 60_000
        assert body["series"][4]["net"] == -1_000
        assert body["series"][30]["net"] is None
        # 23 прошедших дня: профицит 1-го, дефицит 5-го и 10-го, остальные — ноль.
        assert body["series_summary"] == {"surplus": 1, "deficit": 2, "zero": 20}

    def test_subcategories_inside_category(self, client, money):
        food = next(c for c in _money(client)["categories"] if c["title"] == "Еда")
        kids = {c["title"]: c for c in food["children"]}
        assert kids["Кафе"]["amount"] == 1_000
        assert kids["Кафе"]["share"] == 100.0          # доля от родителя
        assert kids["Без подстатьи"]["own"] is True
        assert kids["Без подстатьи"]["prev_amount"] == 3_000
        assert food["children"][-1]["own"] is True      # «без подстатьи» — последней

    def test_third_level_folds_into_second(self, client, money, db_session):
        _cat(db_session, 12, "Кофе", parent=11)
        _op(db_session, "EXPENSE", 200, date(2026, 12, 8), 12)
        db_session.flush()
        food = next(c for c in _money(client)["categories"] if c["title"] == "Еда")
        assert food["amount"] == 1_200
        assert {c["title"]: c["amount"] for c in food["children"]}["Кафе"] == 1_200

    def test_what_changed_expenses(self, client, money):
        d = _money(client)["expense_drivers"]
        assert [x["title"] for x in d["up"]] == ["Транспорт"]
        assert [x["title"] for x in d["down"]] == ["Еда"]

    def test_income_diversification(self, client, money):
        s = _money(client)["income_summary"]
        assert s == {"sources": 1, "top_id": 30, "top_title": "Зарплата",
                     "top_share": 100.0, "without_top": 0.0}

    def test_behaviour(self, client, money):
        b = _money(client)["behaviour"]
        assert (b["ops_count"], b["avg_op"], b["median_op"]) == (2, 750, 750)
        assert (b["prev_ops_count"], b["prev_avg_op"]) == (1, 3_000)
        assert b["per_day"] == round(1_500 / 23, 2)
        assert b["max_day"] == {"date": "2026-12-05", "amount": 1_000, "share": 66.7}

    def test_calendar_all_days_future_marked(self, client, money):
        body = _money(client)
        cal = body["calendar"]
        assert len(cal) == 31
        assert cal[4] == {"date": "2026-12-05", "value": 1_000, "future": False}
        assert cal[23] == {"date": "2026-12-24", "value": None, "future": True}
        cs = body["calendar_summary"]
        assert (cs["no_spend_days"], cs["spend_days"]) == (20, 2)
        assert (cs["above_avg"], cs["below_avg"]) == (2, 0)

    def test_daily_analytics_use_the_real_date(self, client, money, db_session):
        # Расход 30 ноября, отнесённый к декабрьскому бюджету: в итогах
        # декабря он есть, а в календаре декабря — нет (он был в ноябре).
        _op(db_session, "EXPENSE", 2_000, date(2026, 11, 30), 20, budget_month=date(2026, 12, 1))
        db_session.flush()
        body = _money(client)
        assert body["totals"]["expense"] == 3_500
        assert body["calendar"][0]["value"] == 0
        assert body["calendar_summary"]["total"] == 1_500

    def test_top_expenses_extras(self, client, money):
        body = _money(client)
        assert body["top_expenses"][0]["share"] == 66.7
        assert body["top_summary"] == {
            "total": 1_500, "share": 100.0, "rest_total": 0.0, "rest_per_day": 0.0,
        }

    def test_mandatory_with_previous_share(self, client, money, db_session):
        db_session.add(MandatoryCategory(account_id=ACCT, category_id=10))
        db_session.flush()
        m = _money(client)["mandatory"]
        # «Еда» с подстатьёй «Кафе»: 1 000 из 1 500; в ноябре — 3 000 из 3 000.
        assert m["amount"] == 1_000
        assert m["share"] == 66.7
        assert m["prev_share"] == 100.0
        assert m["other_amount"] == 500

    def test_average_uses_periods_with_data(self, client, money):
        body = _money(client)
        # Из 12 прошлых месяцев данные есть только в ноябре.
        assert body["totals"]["avg_periods"] == 1
        assert body["totals"]["avg_expense"] == 12_999
        avg = body["cumulative"]["average"]
        assert len(avg) == 31
        assert avg[4] == 3_000 and avg[-1] == 12_999

    def test_all_insights_are_returned(self, client, money):
        # Сайт показывает шесть, остальные — по кнопке; сервер отдаёт все.
        assert isinstance(_money(client)["insights"], list)


class TestMoneyCapital:
    @staticmethod
    def _wallet(db, wid, balance, wtype="REGULAR", created=NOW):
        db.add(WalletBalance(
            wallet_id=wid, account_id=ACCT, title=f"Кошелёк {wid}", currency="RUB",
            wallet_type=wtype, balance=Decimal(str(balance)), is_archived=False, created_at=created,
        ))

    def test_credit_dynamics_and_structure(self, client, db_session):
        self._wallet(db_session, 1, 100_000, created=_at(date(2026, 1, 1)))
        self._wallet(db_session, 5, -20_000, "CREDIT", created=_at(date(2026, 1, 1)))
        _op(db_session, "EXPENSE", 5_000, date(2026, 12, 10), wallet_id=5)
        db_session.flush()
        body = _money(client)
        cr = body["credit"]
        assert (cr["start"], cr["end"], cr["change"], cr["change_pct"]) == (15_000, 20_000, 5_000, 33.3)
        assert [w["title"] for w in cr["wallets"]] == ["Кошелёк 5"]
        assert cr["points"][-1]["values"] == [20_000]
        st = body["structure"]
        assert (st["assets_total"], st["liabilities_total"], st["net"]) == (100_000, 20_000, 80_000)
        credit_row = next(x for x in st["liabilities"] if x["key"] == "credit")
        assert credit_row == {"key": "credit", "title": "Кредитные карты", "amount": 20_000, "share": 100.0}
        texts = [i["text"] for i in body["insights"]]
        assert "Кредитный долг вырос на 5\u00a0000\u00a0₽ (+33 %)" in texts

    def test_no_credit_cards_shows_zero(self, client, db_session):
        self._wallet(db_session, 1, 1_000, created=_at(date(2026, 1, 1)))
        db_session.flush()
        cr = _money(client)["credit"]
        assert (cr["start"], cr["end"], cr["wallets"]) == (0, 0, [])

    def test_nothing_before_accounting_start(self, client, db_session):
        self._wallet(db_session, 1, 1_000, created=_at(date(2026, 12, 10)))
        db_session.flush()
        body = _money(client)
        assert body["accounting_start"] == "2026-12-10"
        assert body["capital"]["start"] is None and body["capital"]["end"] == 1_000
        assert body["capital"]["points"][0]["date"] == "2026-12-10"
        past = _money(client, offset=-1)
        assert past["capital"]["end"] is None
        assert past["credit"] is None and past["structure"] is None


class TestMoneyBudgetAndRegular:
    @pytest.fixture()
    def planned(self, db_session, money):
        db = db_session
        bm = BudgetMonth(account_id=ACCT, year=2026, month=12)
        db.add(bm)
        db.flush()
        db.add(BudgetLine(budget_month_id=bm.id, account_id=ACCT, category_id=20,
                          kind="EXPENSE", plan_amount=Decimal("3100")))
        db.add(RegularCategory(account_id=ACCT, category_id=20))
        db.add(OperationTemplateModel(
            template_id=1, account_id=ACCT, title="Проездной", rule_id=1,
            active_from=date(2026, 1, 1), kind="EXPENSE", category_id=20, wallet_id=1,
        ))
        for day_, status, tx in ((5, "ACTIVE", None), (10, "DONE", 3), (15, "SKIPPED", None),
                                 (20, "DONE", None), (28, "ACTIVE", None)):
            db.add(OperationOccurrence(account_id=ACCT, template_id=1,
                                       scheduled_date=date(2026, 12, day_),
                                       status=status, transaction_id=tx))
        db.flush()

    def test_budget_line(self, client, planned):
        body = _money(client)
        cum = body["cumulative"]
        assert cum["budget"][0] == 100 and cum["budget"][-1] == 3_100
        assert (cum["budget_months"], cum["budget_months_total"]) == (1, 1)
        assert body["budget_plan_to_date"] == 2_300
        assert body["budget_fact"] == 1_500
        assert body["forecast"]["vs_budget_pct"] == round((1_500 * 31 / 23 - 3_100) / 3_100 * 100, 1)

    def test_no_budget_line_for_a_week(self, client, planned):
        assert _money(client, "week")["cumulative"]["budget"] is None

    def test_regular_payments(self, client, planned):
        r = _money(client)["regular"]
        assert r["configured"] is True
        assert (r["plan"], r["fact"], r["share"]) == (3_100, 500, 33.3)
        assert r["counts"] == {"done": 2, "done_without_op": 1, "pending": 1,
                               "overdue": 1, "skipped": 1}
        assert [c["title"] for c in r["categories"]] == ["Транспорт"]

    def test_regular_insight_and_budget_insight(self, client, planned):
        texts = [i["text"] for i in _money(client)["insights"]]
        assert "Просрочено регулярных платежей: 1" in texts
        assert any(t.startswith("При таком темпе расходы к концу месяца будут") for t in texts), texts

    def test_regular_breakdown(self, client, planned):
        done = client.get("/api/v2/stats/money/breakdown?metric=regular&key=done").json()
        assert done["count"] == 2
        assert sum(1 for r in done["rows"] if (r["subtitle"] or "").endswith("без операции")) == 1
        overdue = client.get("/api/v2/stats/money/breakdown?metric=regular&key=overdue").json()
        assert [r["date"] for r in overdue["rows"]] == ["2026-12-05"]
        fact = client.get("/api/v2/stats/money/breakdown?metric=regular&key=fact").json()
        assert fact["total"] == 500

    def test_not_configured(self, client, money):
        r = _money(client)["regular"]
        assert r["configured"] is False and r["share"] is None and r["plan"] is None


class TestMoneyTrendsAndRecords:
    @pytest.fixture()
    def months(self, db_session):
        db_session.add(WalletBalance(
            wallet_id=1, account_id=ACCT, title="Карта", currency="RUB", wallet_type="REGULAR",
            balance=Decimal("0"), is_archived=False, created_at=_at(date(2026, 1, 1)),
        ))
        _cat(db_session, 10, "Еда")
        # Июль–ноябрь: расходы растут каждый месяц.
        for month_, amount in ((7, 1_000), (8, 2_000), (9, 3_000), (10, 4_000), (11, 6_000)):
            _op(db_session, "EXPENSE", amount, date(2026, month_, 3), 10)
            _op(db_session, "INCOME", 10_000, date(2026, month_, 2), None)
        db_session.flush()

    def test_trend_over_completed_months(self, client, months):
        texts = [i["text"] for i in _money(client)["insights"]]
        assert "Расходы растут три месяца подряд" in texts

    def test_record_for_a_completed_month(self, client, months):
        texts = [i["text"] for i in _money(client, offset=-1)["insights"]]
        assert "Самые высокие расходы за 5 месяцев: 6\u00a0000\u00a0₽" in texts


def _breakdown(client, metric, **params):
    q = "&".join(f"{k}={v}" for k, v in {"metric": metric, **params}.items())
    return client.get(f"/api/v2/stats/money/breakdown?{q}")


class TestMoneyBreakdown:
    """Расшифровка: записи — тем же отбором, что и расчёт."""

    def test_expense_tile(self, client, money):
        body = _breakdown(client, "expense").json()
        assert body["total"] == 1_500 and body["count"] == 2
        assert {r["title"] for r in body["rows"]} == {"Ужин", "Транспорт"}
        assert body["link"] == {
            "operation_type": "EXPENSE", "category_id": None, "wallet_id": None,
            "date_from": "2026-12-01", "date_to": "2026-12-23", "budget_dates": True,
        }

    def test_income_follows_the_budget_month(self, client, money):
        body = _breakdown(client, "income").json()
        # Зарплата 30 ноября, отнесённая к декабрю, — в декабрьских доходах.
        assert body["total"] == 60_000 and body["count"] == 2

    def test_category_includes_subcategories(self, client, money):
        body = _breakdown(client, "category", key=10).json()
        assert body["title"] == "Еда" and body["total"] == 1_000
        assert body["rows"][0]["subtitle"].startswith("Кафе")
        own = _breakdown(client, "category", key=10, own="true").json()
        assert own["count"] == 0 and own["link"] is None

    def test_day_uses_the_real_date(self, client, money):
        body = _breakdown(client, "day", key="2026-12-05").json()
        assert body["total"] == 1_000
        assert body["link"]["budget_dates"] is False

    def test_bucket_shows_income_and_expense(self, client, money):
        body = _breakdown(client, "bucket", key="2026-12-01:2026-12-10").json()
        assert body["count"] == 4
        assert body["total"] == 60_000 - 1_500

    def test_no_spend_days(self, client, money):
        body = _breakdown(client, "no_spend").json()
        assert body["count"] == 20
        assert "2026-12-05" not in [r["date"] for r in body["rows"]]

    def test_capital_and_structure(self, client, money):
        cap = _breakdown(client, "capital").json()
        assert cap["total"] == 100_000
        reg = _breakdown(client, "structure", key="regular").json()
        assert [(r["title"], r["amount"]) for r in reg["rows"]] == [("Карта", 100_000)]

    def test_bucket_of_one_type_sums_it(self, client, money):
        body = _breakdown(client, "bucket", key="2026-12-01:2026-12-10", kind="EXPENSE").json()
        assert body["total"] == 1_500 and body["link"]["operation_type"] == "EXPENSE"

    def test_credit_card_operations_have_no_total(self, client, db_session, money):
        # У карты вперемешку покупки и погашения: их сумма ничего не значит.
        db_session.add(WalletBalance(
            wallet_id=5, account_id=ACCT, title="Кредитка", currency="RUB", wallet_type="CREDIT",
            balance=Decimal("-4000"), is_archived=False, created_at=_at(date(2026, 1, 1)),
        ))
        _op(db_session, "EXPENSE", 5_000, date(2026, 12, 3), 10, wallet_id=5)
        _op(db_session, "TRANSFER", 1_000, date(2026, 12, 8), wallet_id=None, from_wallet_id=1, to_wallet_id=5)
        db_session.flush()
        body = _breakdown(client, "credit", key=5).json()
        assert body["count"] == 2 and body["total"] is None
        cards = _breakdown(client, "credit").json()
        assert cards["total"] == 4_000

    def test_bad_requests_are_400(self, client, money):
        assert _breakdown(client, "nonsense").status_code == 400
        assert _breakdown(client, "day", key="вчера").status_code == 400
        assert _breakdown(client, "structure", key="яхта").status_code == 400
        assert _breakdown(client, "op", key=999_999).status_code == 400

    def test_other_accounts_are_invisible(self, client, money):
        body = _breakdown(client, "day", key="2026-12-06").json()
        assert body["count"] == 0


# ── Задачи ────────────────────────────────────────────────────────────────────

def _task(db, tid, status="ACTIVE", due=None, completed=None, created=date(2026, 12, 2), title=None):
    db.add(TaskModel(
        task_id=tid, account_id=ACCT, title=title or f"Задача {tid}", status=status,
        due_kind="DATE" if due else "NONE", due_date=due,
        completed_at=_at(completed) if completed else None,
        created_at=_at(created), board_status="backlog", requires_expense=False,
    ))


def _event(db, event_type, payload, d):
    db.add(EventLog(
        account_id=ACCT, event_type=event_type, payload_json=payload, occurred_at=_at(d),
    ))


@pytest.fixture()
def tasks(db_session):
    db = db_session
    _task(db, 1, "DONE", due=date(2026, 12, 12), completed=date(2026, 12, 10))
    _task(db, 2, "DONE", due=date(2026, 12, 14), completed=date(2026, 12, 15))
    _task(db, 3, "DONE", completed=date(2026, 11, 10), created=date(2026, 11, 1))
    _task(db, 4, "ACTIVE", due=date(2026, 12, 1), title="Позвонить в банк")
    _task(db, 5, "ARCHIVED", due=date(2026, 12, 20), completed=date(2026, 12, 11))
    db.add(TaskTemplateModel(
        template_id=1, account_id=ACCT, title="Полить цветы", rule_id=1,
        active_from=date(2026, 1, 1), is_archived=False,
    ))
    db.add(TaskOccurrence(account_id=ACCT, template_id=1, scheduled_date=date(2026, 12, 11),
                          status="DONE", completed_at=_at(date(2026, 12, 11), 20)))
    db.add(TaskOccurrence(account_id=ACCT, template_id=1, scheduled_date=date(2026, 12, 20),
                          status="ACTIVE"))
    db.add(TaskOccurrence(account_id=ACCT, template_id=1, scheduled_date=date(2026, 12, 21),
                          status="SKIPPED"))
    # Срок задачи 4: 25 ноября → 1 декабря (перенос), потом 28 ноября (не перенос)
    _event(db, "task_created", {"task_id": 4, "due_date": "2026-11-25"}, date(2026, 11, 20))
    _event(db, "task_updated", {"task_id": 4, "due_date": "2026-12-01"}, date(2026, 12, 3))
    _event(db, "task_updated", {"task_id": 4, "title": "Позвонить в банк"}, date(2026, 12, 4))
    _event(db, "task_updated", {"task_id": 4, "due_date": "2026-11-28"}, date(2026, 12, 5))
    _event(db, "task_updated", {"task_id": 4, "due_date": "2026-12-01"}, date(2026, 12, 6))
    db.flush()


class TestTasks:
    def test_done_counts_one_off_and_recurring(self, client, tasks):
        t = client.get("/api/v2/stats/tasks?period=month").json()["totals"]
        assert (t["done"], t["one_off"], t["recurring"]) == (4, 3, 1)
        assert t["prev_done"] == 1

    def test_on_time_rate(self, client, tasks):
        t = client.get("/api/v2/stats/tasks?period=month").json()["totals"]
        # Вовремя: 1 и 5; опоздала 2.
        assert t["with_due"] == 3
        assert t["on_time_rate"] == pytest.approx(66.7)

    def test_overdue_now(self, client, tasks):
        o = client.get("/api/v2/stats/tasks?period=month").json()["overdue"]
        assert o["count"] == 1
        assert o["items"][0]["title"] == "Позвонить в банк"
        assert o["items"][0]["days"] == 22

    def test_recurring_schedule_ignores_deliberate_skips(self, client, tasks):
        r = client.get("/api/v2/stats/tasks?period=month").json()["recurring_schedule"]
        assert (r["done"], r["missed"], r["skipped"]) == (1, 1, 1)
        assert r["rate"] == 50

    def test_reschedules_come_from_the_journal(self, client, tasks):
        t = client.get("/api/v2/stats/tasks?period=month").json()["totals"]
        # 25.11 → 01.12 и 28.11 → 01.12 — переносы; 01.12 → 28.11 — нет.
        assert t["reschedules"] == 2

    def test_streak(self, client, tasks):
        s = client.get("/api/v2/stats/tasks?period=month").json()["streak"]
        # 10, 11 декабря подряд, 15-го — отдельно; сегодня и вчера пусто.
        assert s == {"current": 0, "best": 2}

    def test_hours_are_moscow_hours(self, client, tasks):
        hours = client.get("/api/v2/stats/tasks?period=month").json()["hours"]
        assert hours[12]["count"] == 3
        assert hours[20]["count"] == 1


# ── События ───────────────────────────────────────────────────────────────────

@pytest.fixture()
def events(db_session):
    db = db_session
    db.add(WorkCategory(category_id=1, account_id=ACCT, title="Семья", emoji="👪",
                        is_system=False, is_archived=False, created_at=NOW))
    db.add(CalendarEventModel(event_id=1, account_id=ACCT, title="Ужин", category_id=1,
                              is_active=True, created_at=NOW, updated_at=NOW))
    db.add(CalendarEventModel(event_id=2, account_id=ACCT, title="Мама", category_id=1,
                              birth_year=1960, is_active=True, created_at=NOW, updated_at=NOW))
    db.add(CalendarEventModel(event_id=3, account_id=ACCT, title="Удалено", category_id=1,
                              is_active=False, created_at=NOW, updated_at=NOW))
    db.add(CalendarEventModel(event_id=4, account_id=ACCT, title="Встреча", category_id=1,
                              is_active=True, created_at=NOW, updated_at=NOW))

    def occ(eid, d, **kw):
        db.add(EventOccurrenceModel(account_id=ACCT, event_id=eid, start_date=d,
                                    start_time=kw.pop("t", None), created_at=NOW,
                                    updated_at=NOW, **kw))
    occ(1, date(2026, 12, 5), t=time(19, 0))
    occ(4, date(2026, 12, 5))
    occ(1, date(2026, 12, 12), is_cancelled=True)
    occ(1, date(2026, 12, 26), t=time(18, 30))
    occ(1, date(2026, 11, 3))
    occ(2, date(2027, 1, 10))
    occ(3, date(2026, 12, 6))
    db.flush()


class TestEvents:
    def test_counts_skip_cancelled_and_deleted(self, client, events):
        t = client.get("/api/v2/stats/events?period=month").json()["totals"]
        assert t["total"] == 3          # 5, 5, 26 декабря
        assert t["cancelled"] == 1
        assert t["upcoming"] == 1
        assert (t["compared"], t["prev_compared"]) == (2, 1)

    def test_upcoming_and_birthdays(self, client, events):
        body = client.get("/api/v2/stats/events?period=month").json()
        assert body["upcoming"][0]["title"] == "Ужин"
        assert body["upcoming"][0]["time"] == "18:30"
        assert body["upcoming"][0]["days_until"] == 3
        b = body["birthdays"][0]
        assert (b["title"], b["birthday_age"]) == ("Мама", 67)
        texts = [i["text"] for i in body["insights"]]
        assert "Скоро день рождения: Мама (67) — 10 января" in texts
        assert "Самый насыщенный день — 5 декабря: 2 события" in texts


# ── Привычки ──────────────────────────────────────────────────────────────────

@pytest.fixture()
def habits(db_session):
    db = db_session
    for hid, title in ((1, "Зарядка"), (2, "Чтение")):
        db.add(HabitModel(habit_id=hid, account_id=ACCT, title=title, rule_id=1,
                          active_from=date(2026, 1, 1), is_archived=False, level=1,
                          current_streak=hid * 2, best_streak=10, done_count_30d=0))
    plan = {
        1: ["DONE"] * 10,
        2: ["DONE", "ACTIVE", "SKIPPED", "ACTIVE", "DONE"],
    }
    for hid, statuses in plan.items():
        for k, status in enumerate(statuses):
            db.add(HabitOccurrence(account_id=ACCT, habit_id=hid,
                                   scheduled_date=date(2026, 12, 10) + timedelta(days=k),
                                   status=status))
    # Сегодняшняя ещё не отмечена — не пропуск
    db.add(HabitOccurrence(account_id=ACCT, habit_id=2, scheduled_date=TODAY, status="ACTIVE"))
    db.add(HabitOccurrence(account_id=ACCT, habit_id=1, scheduled_date=date(2026, 11, 10), status="ACTIVE"))
    db.flush()


class TestHabits:
    def test_rate_ignores_skips_and_today(self, client, habits):
        t = client.get("/api/v2/stats/habits?period=month").json()["totals"]
        assert (t["done"], t["missed"], t["skipped"]) == (12, 2, 1)
        assert t["rate"] == pytest.approx(85.7)
        assert t["prev_rate"] == 0

    def test_per_habit(self, client, habits):
        items = client.get("/api/v2/stats/habits?period=month").json()["habits"]
        assert [(i["title"], i["rate"]) for i in items] == [("Зарядка", 100.0), ("Чтение", 50.0)]

    def test_perfect_days(self, client, habits):
        t = client.get("/api/v2/stats/habits?period=month").json()["totals"]
        # 10, 12 (у «Чтения» осознанный пропуск), 14, 15–19 декабря
        assert t["perfect_days"] == 8


def test_no_category_growth_claims_without_a_previous_period(client, db_session):
    # В ноябре трат не было — «выросли траты на …» было бы про каждую статью.
    _cat(db_session, 10, "Еда")
    _op(db_session, "EXPENSE", 5_000, date(2026, 12, 5), 10)
    db_session.flush()
    texts = [i["text"] for i in client.get("/api/v2/stats/money?period=month").json()["insights"]]
    assert not any("выросли" in t for t in texts)
    # Пересказа виджета («Главная статья — …») среди наблюдений больше нет.
    assert not any(t.startswith("Главная статья") for t in texts)
