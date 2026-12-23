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
    CalendarEventModel,
    CategoryInfo,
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
        assert "Расходы на 50 % меньше, чем за тот же срок месяцем раньше" in texts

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
    assert "Главная статья — «Еда»: 100 % расходов" in texts
