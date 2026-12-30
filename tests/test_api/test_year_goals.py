"""Раздел «Год»: цели на год с KPI.

Главное, что проверяем: старт считается от 1 января (а не от дня, когда
цель завели), «где должен быть сегодня» сходится с арифметикой, прошедший
год даёт «достигнута/нет», а будущий — «начнётся 1 января». Цель-задачи —
вектор: её не закрывают, только считают задачи.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.api.v2.deps import get_user_id
from app.application import year_goals as yg
from app.application.capital_history import credit_debt_on_days
from app.infrastructure.db.models import (
    BodyMetricModel,
    CalendarEventModel,
    EventOccurrenceModel,
    RecurrenceRuleModel,
    TaskModel,
    TransactionFeed,
    WalletBalance,
    YearGoalModel,
)
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils.clock import today_local

ACCT = 1
OTHER = 2
TODAY = today_local()
YEAR = TODAY.year


@pytest.fixture()
def db(db_session):
    return db_session


@pytest.fixture()
def client(db):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_user_id] = lambda: ACCT
    # Ручки задач и плана зовут get_user_id внутри, а не через Depends.
    with patch("app.api.v2.tasks.get_user_id", return_value=ACCT), \
         patch("app.api.v2.plan.get_user_id", return_value=ACCT):
        yield TestClient(app)
    app.dependency_overrides.clear()


# ── Данные ────────────────────────────────────────────────────────────────────

def _wallet(db, wid, balance, wtype="REGULAR", account_id=ACCT, archived=False):
    db.add(WalletBalance(
        wallet_id=wid, account_id=account_id, title=f"W{wid}", currency="RUB",
        wallet_type=wtype, balance=Decimal(str(balance)), is_archived=archived,
        created_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
    ))
    db.flush()


def _op(db, tid, op_type, amount, day: date, wallet_id=1, account_id=ACCT, **kw):
    """Операция в полдень по UTC (15:00 по Москве) — внутри своего дня."""
    db.add(TransactionFeed(
        transaction_id=tid, account_id=account_id, operation_type=op_type,
        amount=Decimal(str(amount)), currency="RUB", wallet_id=wallet_id,
        description="", occurred_at=datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc),
        **kw,
    ))
    db.flush()


def _goal(db, kind, title="Цель", target=None, year=YEAR, account_id=ACCT, event_id=None) -> int:
    g = YearGoalModel(
        account_id=account_id, year=year, kind=kind, title=title,
        target_value=Decimal(str(target)) if target is not None else None, event_id=event_id,
    )
    db.add(g)
    db.flush()
    return g.id


def _task(db, tid, goal_id, status="ACTIVE", due=None, account_id=ACCT, title=None):
    db.add(TaskModel(
        task_id=tid, account_id=account_id, title=title or f"Задача {tid}", status=status,
        due_kind="DATE", due_date=due or TODAY + timedelta(days=3), board_status="backlog",
        requires_expense=False, year_goal_id=goal_id,
        completed_at=datetime.now(timezone.utc) if status == "DONE" else None,
    ))
    db.flush()


def _goals(client, year=YEAR):
    r = client.get(f"/api/v2/year-goals?year={year}")
    assert r.status_code == 200, r.text
    return r.json()


# ── Год и темп ────────────────────────────────────────────────────────────────

class TestYearMath:
    def test_phase(self):
        assert yg.year_phase(2026, date(2026, 6, 1)) == "current"
        assert yg.year_phase(2025, date(2026, 6, 1)) == "past"
        assert yg.year_phase(2027, date(2026, 6, 1)) == "future"

    def test_fraction_of_year(self):
        assert yg.year_fraction(2026, date(2026, 1, 1)) == pytest.approx(1 / 365)
        assert yg.year_fraction(2026, date(2026, 12, 31)) == 1.0
        assert yg.year_fraction(2025, date(2026, 6, 1)) == 1.0
        assert yg.year_fraction(2027, date(2026, 6, 1)) == 0.0
        # Високосный: 366 дней.
        assert yg.year_fraction(2028, date(2028, 7, 1)) == pytest.approx(183 / 366)


class TestPace:
    def test_ahead_on_track_behind(self):
        ahead = yg.metric_pace("capital", 100, 160, 200, 0.5, "current")
        assert ahead.expected == pytest.approx(150)
        assert ahead.gap == pytest.approx(10)
        assert ahead.progress == pytest.approx(0.6)
        assert ahead.status == "ahead"
        # Допуск — 2 % пути (здесь 2): отставание на 1 — ещё «в графике».
        assert yg.metric_pace("capital", 100, 149, 200, 0.5, "current").status == "on_track"
        behind = yg.metric_pace("capital", 100, 140, 200, 0.5, "current")
        assert behind.status == "behind"
        assert behind.gap == pytest.approx(-10)

    def test_credit_less_is_better(self):
        p = yg.metric_pace("credit", 300, 250, 100, 0.5, "current")
        assert p.expected == pytest.approx(200)
        assert p.gap == pytest.approx(-50)       # долг выше графика — отстаём
        assert p.status == "behind"
        assert p.progress == pytest.approx(0.25)

    def test_weight_direction_from_target(self):
        lose = yg.metric_pace("weight", 90, 84, 80, 0.5, "current")
        assert lose.status == "ahead"            # по графику 85, уже 84
        gain = yg.metric_pace("weight", 60, 62, 70, 0.5, "current")
        assert gain.status == "behind"           # по графику 65

    def test_past_year_reached_or_missed(self):
        assert yg.metric_pace("capital", 100, 210, 200, 1.0, "past").status == "reached"
        assert yg.metric_pace("capital", 100, 190, 200, 1.0, "past").status == "missed"
        assert yg.metric_pace("credit", 300, 90, 100, 1.0, "past").status == "reached"

    def test_future_and_no_data(self):
        assert yg.metric_pace("capital", 100, 100, 200, 0.0, "future").status == "not_started"
        assert yg.metric_pace("weight", None, None, 80, 0.5, "current").status == "no_data"


# ── Капитал ───────────────────────────────────────────────────────────────────

class TestCapitalGoal:
    def test_start_is_capital_on_jan_1_current_is_today(self, client, db):
        _wallet(db, 1, 200_000)
        _op(db, 1, "INCOME", 50_000, date(YEAR, 1, 1))
        r = client.post("/api/v2/year-goals", json={
            "year": YEAR, "kind": "capital", "title": "Капитал", "target_value": 300_000,
        })
        assert r.status_code == 201, r.text

        data = _goals(client)
        assert data["phase"] == "current"
        g = data["goals"][0]
        assert g["unit"] == "rub"
        assert g["start_value"] == pytest.approx(150_000)
        assert g["current_value"] == pytest.approx(200_000)
        assert g["target_value"] == pytest.approx(300_000)
        assert g["progress"] == pytest.approx(50_000 / 150_000)
        assert g["expected_value"] == pytest.approx(150_000 + 150_000 * yg.year_fraction(YEAR, TODAY))

    def test_past_year_counts_to_dec_31(self, client, db):
        _wallet(db, 1, 200_000)
        _op(db, 1, "INCOME", 30_000, date(YEAR, 1, 1))
        _op(db, 2, "INCOME", 50_000, date(YEAR - 1, 6, 15))
        _goal(db, "capital", target=150_000, year=YEAR - 1)
        data = _goals(client, YEAR - 1)
        assert data["phase"] == "past"
        g = data["goals"][0]
        assert g["start_value"] == pytest.approx(120_000)
        assert g["current_value"] == pytest.approx(170_000)
        assert g["status"] == "reached"

    def test_future_year_starts_from_today(self, client, db):
        _wallet(db, 1, 200_000)
        _goal(db, "capital", target=400_000, year=YEAR + 1)
        g = _goals(client, YEAR + 1)["goals"][0]
        assert g["start_value"] == pytest.approx(200_000)
        assert g["current_value"] == pytest.approx(200_000)
        assert g["status"] == "not_started"
        assert g["expected_value"] is None

    def test_detail_has_fact_and_straight_plan(self, client, db):
        _wallet(db, 1, 200_000)
        gid = _goal(db, "capital", target=300_000)
        r = client.get(f"/api/v2/year-goals/{gid}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["plan"][0]["date"] == f"{YEAR}-01-01"
        assert d["plan"][-1] == {"date": f"{YEAR}-12-31", "value": 300_000}
        assert d["points"][0]["date"] == f"{YEAR}-01-01"
        assert d["points"][-1]["date"] == TODAY.isoformat()
        assert d["points"][-1]["value"] == pytest.approx(200_000)


# ── Задачи ────────────────────────────────────────────────────────────────────

class TestTasksGoal:
    def test_counts_done_and_overdue(self, client, db):
        gid = _goal(db, "tasks", title="Ремонт")
        _task(db, 1, gid, status="DONE")
        _task(db, 2, gid, due=TODAY - timedelta(days=1))           # просрочена
        _task(db, 3, gid, due=TODAY + timedelta(days=5))
        _task(db, 4, gid, status="ARCHIVED")                         # не в счёт
        _task(db, 5, None)                                           # не в цели
        g = _goals(client)["goals"][0]
        assert g["unit"] == "tasks"
        assert (g["tasks_total"], g["tasks_done"], g["tasks_overdue"]) == (3, 1, 1)
        assert g["progress"] == pytest.approx(1 / 3)
        assert g["status"] == "vector"

    def test_empty_goal(self, client, db):
        _goal(db, "tasks")
        g = _goals(client)["goals"][0]
        assert (g["tasks_total"], g["tasks_done"], g["tasks_overdue"]) == (0, 0, 0)
        assert g["progress"] is None

    def test_detail_lists_open_by_date_then_done(self, client, db):
        gid = _goal(db, "tasks")
        _task(db, 1, gid, status="DONE", title="Сделано")
        _task(db, 2, gid, due=TODAY + timedelta(days=9), title="Позже")
        _task(db, 3, gid, due=TODAY - timedelta(days=1), title="Просрочено")
        _task(db, 4, gid, status="ARCHIVED", title="Архив")
        d = client.get(f"/api/v2/year-goals/{gid}").json()
        assert [t["title"] for t in d["tasks"]] == ["Просрочено", "Позже", "Сделано"]
        assert [t["is_overdue"] for t in d["tasks"]] == [True, False, False]
        assert d["tasks"][2]["is_done"] is True


# ── Ручки ─────────────────────────────────────────────────────────────────────

class TestCrud:
    @pytest.mark.parametrize("body, text", [
        ({"year": YEAR, "kind": "capital", "title": "К"}, "Укажите цель"),
        ({"year": YEAR, "kind": "capital", "title": "  ", "target_value": 1}, "Укажите название"),
        ({"year": YEAR, "kind": "money", "title": "К", "target_value": 1}, "Неизвестный тип"),
        ({"year": 1999, "kind": "tasks", "title": "К"}, "Год"),
    ])
    def test_bad_input_is_400(self, client, body, text):
        r = client.post("/api/v2/year-goals", json=body)
        assert r.status_code == 400
        assert text in r.json()["detail"]

    def test_tasks_goal_has_no_target(self, client, db):
        r = client.post("/api/v2/year-goals", json={"year": YEAR, "kind": "tasks", "title": "Ремонт", "target_value": 5})
        assert r.status_code == 201
        assert db.query(YearGoalModel).one().target_value is None

    def test_patch_title_and_target(self, client, db):
        gid = _goal(db, "capital", target=100)
        r = client.patch(f"/api/v2/year-goals/{gid}", json={"title": "Миллион", "target_value": 1_000_000})
        assert r.status_code == 200, r.text
        g = db.get(YearGoalModel, gid)
        assert (g.title, g.target_value) == ("Миллион", Decimal("1000000"))
        assert client.patch(f"/api/v2/year-goals/{gid}", json={"target_value": None}).status_code == 400

    def test_other_account_goal_is_404(self, client, db):
        gid = _goal(db, "capital", target=100, account_id=OTHER)
        assert client.get(f"/api/v2/year-goals/{gid}").status_code == 404
        assert client.patch(f"/api/v2/year-goals/{gid}", json={"title": "x"}).status_code == 404
        assert client.delete(f"/api/v2/year-goals/{gid}").status_code == 404
        assert _goals(client)["goals"] == []

    def test_delete_unlinks_tasks(self, client, db):
        gid = _goal(db, "tasks")
        _task(db, 1, gid)
        assert client.delete(f"/api/v2/year-goals/{gid}").status_code == 204
        db.expire_all()
        assert db.get(YearGoalModel, gid) is None
        assert db.get(TaskModel, 1).year_goal_id is None

    def test_task_goal_options_current_and_next_year(self, client, db):
        a = _goal(db, "tasks", title="Ремонт")
        b = _goal(db, "tasks", title="Переезд", year=YEAR + 1)
        _goal(db, "tasks", title="Старое", year=YEAR - 1)
        _goal(db, "capital", title="Капитал", target=1)
        _goal(db, "tasks", title="Чужое", account_id=OTHER)
        r = client.get("/api/v2/year-goals/task-goals")
        assert r.status_code == 200
        assert [(o["id"], o["year"], o["title"]) for o in r.json()] == [(a, YEAR, "Ремонт"), (b, YEAR + 1, "Переезд")]


# ── Задача знает свою цель ────────────────────────────────────────────────────

class TestTaskLink:
    def test_create_task_with_goal(self, client, db):
        gid = _goal(db, "tasks")
        r = client.post("/api/v2/tasks", json={
            "title": "Купить плитку", "due_kind": "DATE", "due_date": TODAY.isoformat(), "year_goal_id": gid,
        })
        assert r.status_code == 201, r.text
        assert db.get(TaskModel, r.json()["id"]).year_goal_id == gid

    def test_patch_sets_and_clears_goal(self, client, db):
        gid = _goal(db, "tasks")
        _task(db, 1, None)
        assert client.patch("/api/v2/tasks/1", json={"year_goal_id": gid}).status_code == 200
        db.expire_all()
        assert db.get(TaskModel, 1).year_goal_id == gid
        assert client.patch("/api/v2/tasks/1", json={"year_goal_id": None}).status_code == 200
        db.expire_all()
        assert db.get(TaskModel, 1).year_goal_id is None

    def test_only_own_tasks_goal(self, client, db):
        other = _goal(db, "tasks", account_id=OTHER)
        capital = _goal(db, "capital", target=1)
        _task(db, 1, None)
        for gid in (other, capital):
            r = client.patch("/api/v2/tasks/1", json={"year_goal_id": gid})
            assert r.status_code == 400
            assert "Цель" in r.json()["detail"]

    def test_plan_meta_has_goal_and_trip(self, client, db):
        gid = _goal(db, "tasks")
        _task(db, 1, gid, due=TODAY)
        db.get(TaskModel, 1).list_id = None
        r = client.get("/api/v2/plan?tab=active&range=7")
        assert r.status_code == 200, r.text
        entries = [e for g in r.json()["day_groups"] for e in g["entries"] if e["kind"] == "task"]
        assert entries[0]["meta"]["year_goal_id"] == gid
        assert "list_id" in entries[0]["meta"]

    def test_multi_date_tasks_all_join_goal(self, client, db):
        gid = _goal(db, "tasks")
        days = [(TODAY + timedelta(days=i)).isoformat() for i in (1, 2)]
        r = client.post("/api/v2/tasks", json={
            "title": "Тренировка", "due_kind": "DATE", "multi_dates": ",".join(days), "year_goal_id": gid,
        })
        assert r.status_code == 201, r.text
        ids = r.json()["ids"]
        db.expire_all()
        assert [db.get(TaskModel, i).year_goal_id for i in ids] == [gid, gid]


# ── Кредиты ───────────────────────────────────────────────────────────────────

def _pay(db, tid, amount, day, to_wallet, from_wallet=1):
    """Платёж по кредиту: перевод с обычного кошелька на кредитный."""
    _op(db, tid, "TRANSFER", amount, day, wallet_id=from_wallet,
        from_wallet_id=from_wallet, to_wallet_id=to_wallet)


class TestCreditGoal:
    def test_debt_on_jan_1_and_today(self, client, db):
        _wallet(db, 1, 50_000)
        _wallet(db, 5, -200_000, wtype="CREDIT")
        _pay(db, 1, 100_000, date(YEAR, 1, 1), to_wallet=5)
        _goal(db, "credit", target=0)
        g = _goals(client)["goals"][0]
        assert g["unit"] == "rub"
        assert g["start_value"] == pytest.approx(300_000)
        assert g["current_value"] == pytest.approx(200_000)
        # Меньше — лучше: путь 300 000 → 0, пройдена треть.
        assert g["progress"] == pytest.approx(1 / 3)
        assert g["expected_value"] == pytest.approx(300_000 * (1 - yg.year_fraction(YEAR, TODAY)))

    def test_new_credit_pushes_progress_back(self, client, db):
        _wallet(db, 5, -250_000, wtype="CREDIT")
        _op(db, 1, "EXPENSE", 150_000, date(YEAR, 1, 1), wallet_id=5)   # взял новый кредит
        _goal(db, "credit", target=0)
        g = _goals(client)["goals"][0]
        assert g["start_value"] == pytest.approx(100_000)
        assert g["current_value"] == pytest.approx(250_000)
        assert g["progress"] < 0

    def test_past_year_reached_when_debt_not_above_target(self, client, db):
        _wallet(db, 5, -40_000, wtype="CREDIT")
        _goal(db, "credit", target=50_000, year=YEAR - 1)
        assert _goals(client, YEAR - 1)["goals"][0]["status"] == "reached"

    def test_only_credit_wallets_archived_count_in_the_past(self, db):
        _wallet(db, 1, 500_000)                                          # обычный — не долг
        _wallet(db, 5, -100_000, wtype="CREDIT")
        _wallet(db, 6, 0, wtype="CREDIT", archived=True)                 # выплачен и в архиве
        _wallet(db, 7, -10_000, wtype="CREDIT", archived=True)           # в архиве с остатком
        _pay(db, 1, 80_000, date(YEAR, 1, 1), to_wallet=6)
        anchor = yg.year_anchor(YEAR)
        debt = credit_debt_on_days(db, ACCT, [anchor, TODAY], TODAY)
        # Сегодня архивных нет, как на главной; в прошлом они считаются до
        # дня архивации (здесь события архивации нет — всё прошлое).
        assert debt[TODAY] == Decimal("100000")
        assert debt[anchor] == Decimal("190000")

    def test_overpaid_card_does_not_reduce_debt(self, db):
        _wallet(db, 5, -100_000, wtype="CREDIT")
        _wallet(db, 6, 3_000, wtype="CREDIT")                            # переплата
        assert credit_debt_on_days(db, ACCT, [TODAY], TODAY)[TODAY] == Decimal("100000")

    def test_negative_target_is_400(self, client):
        r = client.post("/api/v2/year-goals", json={"year": YEAR, "kind": "credit", "title": "К", "target_value": -1})
        assert r.status_code == 400
        assert "меньше нуля" in r.json()["detail"]


# ── Вес ───────────────────────────────────────────────────────────────────────

def _weight(db, day: date, value, account_id=ACCT):
    db.add(BodyMetricModel(account_id=account_id, metric_type="weight", value=Decimal(str(value)), recorded_at=day))
    db.flush()


class TestWeightGoal:
    T = date(2026, 6, 30)

    def _calc(self, db, target, year=2026):
        g = YearGoalModel(account_id=ACCT, year=year, kind="weight", title="Вес", target_value=Decimal(str(target)))
        db.add(g)
        db.flush()
        return yg.compute_for(db, ACCT, [g], self.T)[0]

    def test_start_is_last_measure_on_or_before_jan_1(self, db):
        _weight(db, date(2025, 12, 20), 92)
        _weight(db, date(2026, 1, 1), 91)
        _weight(db, date(2026, 6, 1), 86)
        _weight(db, date(2026, 7, 5), 80)                                # после «сегодня» — не в счёт
        _weight(db, date(2026, 5, 1), 99, account_id=OTHER)             # чужой
        g = self._calc(db, 81)
        assert (g["start_value"], g["current_value"]) == (91, 86)
        assert g["unit"] == "kg"
        assert g["progress"] == pytest.approx(0.5)

    def test_no_measure_before_year_takes_first_of_year(self, db):
        _weight(db, date(2026, 2, 10), 70)
        _weight(db, date(2026, 6, 10), 73)
        g = self._calc(db, 76)                                            # набираем
        assert (g["start_value"], g["current_value"]) == (70, 73)
        assert g["progress"] == pytest.approx(0.5)
        assert g["status"] in ("ahead", "on_track", "behind")

    def test_no_measures_is_no_data(self, db):
        assert self._calc(db, 80)["status"] == "no_data"

    def test_detail_points_by_month(self, db):
        _weight(db, date(2025, 12, 1), 90)
        _weight(db, date(2026, 3, 15), 88)
        g = YearGoalModel(account_id=ACCT, year=2026, kind="weight", title="Вес", target_value=Decimal("80"))
        db.add(g)
        db.flush()
        d = yg.goal_detail(db, ACCT, g, self.T)
        assert d["points"][0] == {"date": date(2026, 1, 1), "value": 90.0}
        assert {"date": date(2026, 2, 28), "value": 90.0} in d["points"]
        assert {"date": date(2026, 3, 31), "value": 88.0} in d["points"]
        assert d["points"][-1] == {"date": self.T, "value": 88.0}
        assert d["plan"][-1] == {"date": date(2026, 12, 31), "value": 80.0}

    def test_weight_outside_range_is_400(self, client):
        r = client.post("/api/v2/year-goals", json={"year": YEAR, "kind": "weight", "title": "В", "target_value": 5})
        assert r.status_code == 400
        assert "кг" in r.json()["detail"]


# ── События ───────────────────────────────────────────────────────────────────

def _event(db, eid, title="Тренировка", mode="end_of_day", weekdays="MO,TH", start=date(2026, 1, 1),
           recurring=True, account_id=ACCT, birth_year=None):
    if recurring:
        db.add(RecurrenceRuleModel(rule_id=eid, account_id=account_id, freq="WEEKLY", interval=1,
                                   start_date=start, by_weekday=weekdays))
    db.add(CalendarEventModel(event_id=eid, account_id=account_id, title=title, category_id=1,
                              repeat_rule_id=eid if recurring else None, completion_mode=mode,
                              birth_year=birth_year))
    db.flush()


def _occ(db, eid, day, cancelled=False, completed=False, account_id=ACCT):
    db.add(EventOccurrenceModel(account_id=account_id, event_id=eid, start_date=day, source="rule",
                                is_cancelled=cancelled, is_completed=completed))
    db.flush()


def _mo_th(start: date, end: date) -> list[date]:
    days, d = [], start
    while d <= end:
        if d.weekday() in (0, 3):
            days.append(d)
        d += timedelta(days=1)
    return days


class TestEventGoal:
    T = date(2026, 6, 30)

    def _calc(self, db, target, event_id=1, year=2026):
        g = YearGoalModel(account_id=ACCT, year=year, kind="event", title="Тренировки",
                          target_value=Decimal(str(target)), event_id=event_id)
        db.add(g)
        db.flush()
        return yg.compute_for(db, ACCT, [g], self.T)[0]

    def test_passed_count_cancelled_skip_and_reduce_max(self, db):
        _event(db, 1)
        year = _mo_th(date(2026, 1, 1), date(2026, 12, 31))
        past = [d for d in year if d < self.T]
        skipped = {past[3], past[10]}
        for d in past:
            _occ(db, 1, d, cancelled=d in skipped)
        _occ(db, 1, date(2026, 7, 2), cancelled=True)                   # отпуск отменён заранее
        g = self._calc(db, 90)
        assert g["unit"] == "times"
        assert g["event_title"] == "Тренировка"
        assert g["event_done"] == len(past) - 2
        assert g["event_skipped"] == 3
        assert g["event_max"] == len(year) - 3
        # По графику — цель × прошедшие даты расписания / максимум.
        assert g["expected_value"] == pytest.approx(90 * (len(past) - 2) / (len(year) - 3))
        assert g["progress"] == pytest.approx((len(past) - 2) / 90)

    def test_full_schedule_is_on_track_with_max_target(self, db):
        _event(db, 1)
        year = _mo_th(date(2026, 1, 1), date(2026, 12, 31))
        for d in (d for d in year if d < self.T):
            _occ(db, 1, d)
        assert self._calc(db, len(year))["status"] == "on_track"

    def test_manual_mode_counts_only_marked(self, db):
        _event(db, 1, mode="manual")
        past = [d for d in _mo_th(date(2026, 1, 1), date(2026, 12, 31)) if d < self.T]
        for i, d in enumerate(past):
            _occ(db, 1, d, completed=i < 3)
        g = self._calc(db, 50)
        assert g["event_done"] == 3
        assert g["status"] == "behind"

    def test_deleted_event_is_no_data(self, db):
        g = self._calc(db, 10, event_id=999)
        assert g["status"] == "no_data"
        assert g["event_title"] is None

    def test_past_year_reached_or_missed(self, db):
        _event(db, 1, start=date(2025, 1, 1))
        for d in _mo_th(date(2025, 1, 1), date(2025, 3, 31)):
            _occ(db, 1, d)
        n = len(_mo_th(date(2025, 1, 1), date(2025, 3, 31)))
        assert self._calc(db, n, year=2025)["status"] == "reached"
        assert self._calc(db, n + 1, year=2025)["status"] == "missed"
        # Прошедший год: максимум — только было, будущего по правилу нет.
        assert self._calc(db, n, year=2025)["event_max"] == n

    def test_pace_math(self):
        p = yg.event_pace(50, 90, 50, 104, "current")
        assert p.expected == pytest.approx(90 * 50 / 104)
        assert p.status == "ahead"
        assert yg.event_pace(90, 90, 80, 104, "current").status == "reached"
        assert yg.event_pace(0, 90, 0, 104, "future").status == "not_started"


class TestEventGoalApi:
    def test_default_target_is_max(self, client, db):
        nxt = YEAR + 1
        _event(db, 1, start=date(nxt, 1, 1))
        r = client.post("/api/v2/year-goals", json={"year": nxt, "kind": "event", "title": "Тренировки", "event_id": 1})
        assert r.status_code == 201, r.text
        g = r.json()
        expected = len(_mo_th(date(nxt, 1, 1), date(nxt, 12, 31)))
        assert g["target_value"] == expected
        assert g["event_max"] == expected
        assert g["status"] == "not_started"

    def test_own_number(self, client, db):
        _event(db, 1, start=date(YEAR + 1, 1, 1))
        r = client.post("/api/v2/year-goals", json={
            "year": YEAR + 1, "kind": "event", "title": "Т", "event_id": 1, "target_value": 60,
        })
        assert r.status_code == 201, r.text
        assert r.json()["target_value"] == 60

    @pytest.mark.parametrize("setup, body, text", [
        ("one_off", {"event_id": 2}, "повторяющемуся"),
        ("other", {"event_id": 3}, "не найдено"),
        ("none", {}, "Выберите событие"),
        ("ok", {"event_id": 1, "target_value": 2.5}, "целое"),
    ])
    def test_bad_event_is_400(self, client, db, setup, body, text):
        _event(db, 1, start=date(YEAR + 1, 1, 1))
        _event(db, 2, recurring=False)
        _event(db, 3, account_id=OTHER)
        r = client.post("/api/v2/year-goals", json={"year": YEAR + 1, "kind": "event", "title": "Т", **body})
        assert r.status_code == 400, r.text
        assert text in r.json()["detail"]

    def test_event_options(self, client, db):
        nxt = YEAR + 1
        _event(db, 1, title="Бег", start=date(nxt, 1, 1))
        _event(db, 2, title="Разовое", recurring=False)
        _event(db, 4, title="ДР мамы", birth_year=1960, start=date(nxt, 1, 1))
        _event(db, 3, title="Чужое", account_id=OTHER, start=date(nxt, 1, 1))
        r = client.get(f"/api/v2/year-goals/event-options?year={nxt}")
        assert r.status_code == 200, r.text
        assert r.json() == [{
            "event_id": 1, "title": "Бег", "max_count": len(_mo_th(date(nxt, 1, 1), date(nxt, 12, 31))),
        }]


# ── Итоги и перенос ───────────────────────────────────────────────────────────

class TestSummary:
    def test_past_year_reached_of_judged(self, client, db):
        _wallet(db, 1, 200_000)
        _wallet(db, 5, -40_000, wtype="CREDIT")
        _goal(db, "capital", target=150_000, year=YEAR - 1)              # достигнута
        _goal(db, "capital", target=900_000, year=YEAR - 1)              # нет
        _goal(db, "credit", target=50_000, year=YEAR - 1)                # достигнута
        _goal(db, "tasks", year=YEAR - 1)                                # итога нет — вектор
        data = _goals(client, YEAR - 1)
        assert (data["reached_count"], data["total_count"]) == (2, 3)

    def test_prev_year_offered_when_new_year_empty(self, client, db):
        _goal(db, "tasks", year=YEAR - 1)
        assert _goals(client)["prev_year"] == YEAR - 1
        _goal(db, "tasks", title="Новая", year=YEAR)
        assert _goals(client)["prev_year"] is None

    def test_no_prev_year_without_old_goals(self, client, db):
        _goal(db, "tasks", year=YEAR - 1, account_id=OTHER)
        assert _goals(client)["prev_year"] is None


class TestCarryOver:
    def _carry(self, client, year):
        r = client.post("/api/v2/year-goals/carry-over", json={"from_year": year})
        assert r.status_code == 200, r.text
        return r.json()

    def test_copies_kind_title_event_target_once(self, client, db):
        _event(db, 7, start=date(YEAR - 1, 1, 1))
        _goal(db, "capital", title="Капитал", target=1_000_000, year=YEAR - 1)
        _goal(db, "event", title="Тренировки", target=90, year=YEAR - 1, event_id=7)
        _goal(db, "capital", title="Чужая", target=1, year=YEAR - 1, account_id=OTHER)
        assert _goals(client, YEAR - 1)["can_carry_over"] is True

        assert self._carry(client, YEAR - 1) == {"created": 2, "to_year": YEAR}
        new = (
            db.query(YearGoalModel)
            .filter(YearGoalModel.account_id == ACCT, YearGoalModel.year == YEAR)
            .order_by(YearGoalModel.id)
            .all()
        )
        assert [(g.kind, g.title, g.target_value, g.event_id) for g in new] == [
            ("capital", "Капитал", Decimal("1000000"), None),
            ("event", "Тренировки", Decimal("90"), 7),
        ]
        # Повторный перенос ничего не дублирует.
        assert self._carry(client, YEAR - 1)["created"] == 0
        assert _goals(client, YEAR - 1)["can_carry_over"] is False

    def test_open_tasks_move_done_stay(self, client, db):
        old = _goal(db, "tasks", title="Ремонт", year=YEAR - 1)
        _task(db, 1, old, status="DONE")
        _task(db, 2, old)
        _task(db, 3, old, due=TODAY - timedelta(days=30))
        self._carry(client, YEAR - 1)
        new = db.query(YearGoalModel).filter(YearGoalModel.year == YEAR, YearGoalModel.kind == "tasks").one()
        rows = dict(db.query(TaskModel.task_id, TaskModel.year_goal_id).order_by(TaskModel.task_id).all())
        assert rows == {1: old, 2: new.id, 3: new.id}

    def test_empty_year_is_400(self, client):
        r = client.post("/api/v2/year-goals/carry-over", json={"from_year": YEAR - 1})
        assert r.status_code == 400
        assert "нет целей" in r.json()["detail"]
