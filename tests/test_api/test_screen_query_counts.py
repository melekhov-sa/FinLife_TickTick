"""
Экраны, где число запросов к базе росло вместе с данными (N+1).

- Аналитика → продуктивность: по 8 запросов на каждую привычку
  (4 недели × «всего» и «выполнено»).
- Коллекция → категории: по 2 запроса на категорию.
- Коллекция → «Актуализировать цены»: по запросу на каждую карточку.

Проверяем, что число SELECT не зависит от числа записей, и что цифры
остались прежними.
"""
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import event

from app.api.v2 import collection
from app.infrastructure.db.models import (
    CollectionCategory, CollectionItem, CollectionPriceHistory,
    HabitModel, HabitOccurrence,
)
from app.utils.clock import today_local

ACCT = 1
OTHER = 2
_NOW = datetime(2026, 1, 1)


def _selects(db, fn):
    """Сколько SELECT ушло в базу за вызов fn (INSERT/UPDATE не в счёт)."""
    n = 0

    def before(_conn, _cursor, statement, *_a, **_kw):
        nonlocal n
        if statement.lstrip().upper().startswith("SELECT"):
            n += 1

    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", before)
    try:
        result = fn()
    finally:
        event.remove(engine, "before_cursor_execute", before)
    return n, result


# ── Коллекция ─────────────────────────────────────────────────────────────

def _cat(db, cid, account_id=ACCT):
    db.add(CollectionCategory(
        id=cid, account_id=account_id, name=f"К{cid}", tracking_type="name",
        sort_order=cid, created_at=_NOW,
    ))
    db.flush()


def _item(db, iid, cat_id, value="100", account_id=ACCT):
    db.add(CollectionItem(
        id=iid, account_id=account_id, category_id=cat_id,
        acquisition_price=Decimal("50"), current_value=Decimal(value),
        created_at=_NOW, updated_at=_NOW, sort_order=iid,
    ))
    db.flush()


class TestCollectionCategories:
    def test_query_count_does_not_grow_with_categories(self, db_session):
        for cid in (1, 2):
            _cat(db_session, cid)
            _item(db_session, cid * 100, cid)
        with_2, _ = _selects(db_session, lambda: collection.list_categories(user_id=ACCT, db=db_session))
        for cid in range(3, 9):
            _cat(db_session, cid)
            _item(db_session, cid * 100, cid)
        with_8, _ = _selects(db_session, lambda: collection.list_categories(user_id=ACCT, db=db_session))
        assert with_8 == with_2, f"запросов стало {with_8} вместо {with_2}"

    def test_counts_and_totals(self, db_session):
        _cat(db_session, 1)
        _cat(db_session, 2)
        _item(db_session, 10, 1, value="100")
        _item(db_session, 11, 1, value="250")

        out = {c.id: c for c in collection.list_categories(user_id=ACCT, db=db_session)}

        assert (out[1].item_count, out[1].total_value) == (2, 350)
        assert (out[2].item_count, out[2].total_value) == (0, 0)


class TestActualizePrices:
    def _body(self, pairs):
        return collection.ActualizeRequest(
            items=[collection.ActualizeItem(item_id=i, new_value=v) for i, v in pairs],
        )

    def test_query_count_does_not_grow_with_items(self, db_session):
        _cat(db_session, 1)
        for iid in range(1, 31):
            _item(db_session, iid, 1)
        few, _ = _selects(db_session, lambda: collection.actualize_prices(
            self._body([(i, 200) for i in range(1, 4)]), user_id=ACCT, db=db_session))
        many, _ = _selects(db_session, lambda: collection.actualize_prices(
            self._body([(i, 300) for i in range(1, 31)]), user_id=ACCT, db=db_session))
        assert many == few, f"запросов стало {many} вместо {few}"

    def test_updates_only_own_and_changed(self, db_session):
        _cat(db_session, 1)
        _cat(db_session, 2, account_id=OTHER)
        _item(db_session, 1, 1, value="100")
        _item(db_session, 2, 1, value="100")
        _item(db_session, 3, 2, value="100", account_id=OTHER)

        res = collection.actualize_prices(
            self._body([(1, 150), (2, 100), (3, 999), (404, 1)]), user_id=ACCT, db=db_session)

        assert res == {"updated": 1}
        db_session.expire_all()
        values = {i.id: int(i.current_value) for i in db_session.query(CollectionItem).all()}
        assert values == {1: 150, 2: 100, 3: 100}
        hist = db_session.query(CollectionPriceHistory).all()
        assert [(h.item_id, int(h.value)) for h in hist] == [(1, 150)]


# ── Статистика и цель по капиталу ─────────────────────────────────────────

def _fill_stats(db, start_id: int, n: int):
    """n дней активности: операции, задачи, повторы, события, привычки, долги."""
    from app.infrastructure.db.models import (
        CalendarEventModel, CategoryInfo, DebtModel, DebtPaymentModel, EventLog,
        EventOccurrenceModel, TaskModel, TaskOccurrence, TaskTemplateModel,
        TransactionFeed, WalletBalance, WorkCategory,
    )
    from app.utils.clock import local_midnight, now_utc

    today = today_local()
    now = now_utc()
    if not db.query(WalletBalance).filter(WalletBalance.wallet_id == 1).first():
        db.add(WalletBalance(wallet_id=1, account_id=ACCT, title="W", currency="RUB",
                             wallet_type="REGULAR", balance=Decimal("1000"),
                             is_archived=False, created_at=now))
        db.add(TaskTemplateModel(template_id=1, account_id=ACCT, title="T", rule_id=1,
                                 active_from=today, is_archived=False))
    for k in range(start_id, start_id + n):
        d = today - timedelta(days=k % 25)
        at = local_midnight(d) + timedelta(hours=12)
        db.add(CategoryInfo(category_id=k, account_id=ACCT, title=f"C{k}", category_type="EXPENSE",
                            parent_id=None, is_archived=False, is_system=False, sort_order=0,
                            created_at=now, updated_at=now))
        db.add(WorkCategory(category_id=k, account_id=ACCT, title=f"W{k}", is_system=False,
                            is_archived=False, created_at=now))
        db.add(TransactionFeed(transaction_id=k, account_id=ACCT, operation_type="EXPENSE",
                               amount=Decimal("10"), currency="RUB", wallet_id=1, category_id=k,
                               description="", occurred_at=at))
        db.add(TaskModel(task_id=k, account_id=ACCT, title=f"T{k}", status="DONE",
                         due_kind="DATE", due_date=d, completed_at=at, created_at=at,
                         category_id=k, board_status="backlog", requires_expense=False))
        db.add(EventLog(account_id=ACCT, event_type="task_created",
                        payload_json={"task_id": k, "due_date": str(d)}, occurred_at=at))
        db.add(TaskOccurrence(account_id=ACCT, template_id=1, scheduled_date=d - timedelta(days=100 + k),
                              status="DONE", completed_at=at))
        db.add(CalendarEventModel(event_id=k, account_id=ACCT, title=f"E{k}", category_id=k,
                                  birth_year=1990, is_active=True, created_at=now, updated_at=now))
        db.add(EventOccurrenceModel(account_id=ACCT, event_id=k, start_date=d,
                                    created_at=now, updated_at=now))
        db.add(HabitModel(habit_id=k, account_id=ACCT, title=f"H{k}", rule_id=1, category_id=k,
                          active_from=today, is_archived=False, level=1,
                          current_streak=0, best_streak=0, done_count_30d=0))
        db.add(HabitOccurrence(account_id=ACCT, habit_id=k, scheduled_date=d, status="DONE"))
        debt = DebtModel(account_id=ACCT, direction="LENT", counterparty=f"P{k}",
                         amount=Decimal("100"), currency="RUB", opened_date=d - timedelta(days=5))
        db.add(debt)
        db.flush()
        db.add(DebtPaymentModel(debt_id=debt.debt_id, account_id=ACCT,
                                amount=Decimal("10"), paid_date=d))
    db.flush()


@pytest.mark.parametrize("section", ["money", "tasks", "events", "habits"])
def test_stats_query_count_does_not_grow(db_session, section):
    from app.api.v2 import stats

    handler = getattr(stats, f"stats_{section}")

    def call():
        return handler(period="month", offset=0, account_id=ACCT, db=db_session)

    _fill_stats(db_session, 1000, 3)
    few, _ = _selects(db_session, call)
    _fill_stats(db_session, 2000, 20)
    many, _ = _selects(db_session, call)
    assert many == few, f"запросов стало {many} вместо {few}"


def test_capital_goal_query_count_does_not_grow(db_session):
    from app.api.v2 import capital_goal

    def call():
        return capital_goal.get_capital_goal(account_id=ACCT, db=db_session)

    _fill_stats(db_session, 1000, 3)
    few, _ = _selects(db_session, call)
    _fill_stats(db_session, 2000, 20)
    many, _ = _selects(db_session, call)
    assert many == few, f"запросов стало {many} вместо {few}"


def test_capital_history_query_count_does_not_grow_with_period(db_session):
    """График за 3 года считается тем же числом запросов, что и за 3 месяца."""
    from app.api.v2 import capital_goal

    _fill_stats(db_session, 1000, 20)
    short, _ = _selects(db_session, lambda: capital_goal.get_capital_history(
        period="3m", account_id=ACCT, db=db_session))
    long, points = _selects(db_session, lambda: capital_goal.get_capital_history(
        period="3y", account_id=ACCT, db=db_session))
    assert long == short, f"запросов стало {long} вместо {short}"
    # раз в неделю за 3 года — 157 точек, плюс дни пика и провала, если они между шагами
    assert 157 <= len(points) <= 159


# ── Списки: число позиций в каждом ────────────────────────────────────────

def test_lists_page_query_count_does_not_grow(db_session):
    """Раньше число позиций считалось отдельным запросом на каждый список."""
    from app.application.shared_lists import SharedListService

    svc = SharedListService(db_session)

    def add_lists(n):
        for i in range(n):
            lst = svc.create_list(ACCT, f"Список {i}", "personal")
            svc.create_item(ACCT, lst["id"], "позиция")

    add_lists(2)
    few, _ = _selects(db_session, lambda: svc.get_lists(ACCT))
    add_lists(20)
    many, cards = _selects(db_session, lambda: svc.get_lists(ACCT))
    assert many == few, f"запросов стало {many} вместо {few}"
    assert len(cards) == 22
    assert all(c["item_count"] == 1 for c in cards)


# ── Главная: события недели и истекающие подписки ─────────────────────────

def test_dashboard_query_count_does_not_grow(db_session):
    """Событие недели, контакт и подписка участника раньше грузились по одному."""
    from unittest.mock import patch

    from fastapi.testclient import TestClient

    from app.infrastructure.db.models import (
        CalendarEventModel, ContactModel, EventOccurrenceModel,
        SubscriptionMemberModel, SubscriptionModel, WorkCategory,
    )
    from app.infrastructure.db.session import get_db
    from app.main import app

    cat = WorkCategory(account_id=ACCT, title="Встречи", is_archived=False)
    db_session.add(cat)
    db_session.flush()
    today = today_local()

    def add(n):
        for i in range(n):
            ev = CalendarEventModel(account_id=ACCT, title=f"Событие {i}", category_id=cat.category_id)
            contact = ContactModel(account_id=ACCT, name=f"Друг {i}")
            sub = SubscriptionModel(account_id=ACCT, name=f"Подписка {i}",
                                    expense_category_id=1, income_category_id=2)
            db_session.add_all([ev, contact, sub])
            db_session.flush()
            db_session.add_all([
                EventOccurrenceModel(account_id=ACCT, event_id=ev.event_id,
                                     start_date=today + timedelta(days=i % 7)),
                SubscriptionMemberModel(account_id=ACCT, subscription_id=sub.id, contact_id=contact.id,
                                        paid_until=today + timedelta(days=3)),
            ])
        db_session.flush()

    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    try:
        with patch("app.api.v2.dashboard.get_user_id", return_value=ACCT):
            client = TestClient(app)

            def call():
                resp = client.get("/api/v2/dashboard")
                assert resp.status_code == 200, resp.text
                return resp.json()

            add(2)
            few, _ = _selects(db_session, call)
            add(8)
            many, data = _selects(db_session, call)
    finally:
        app.dependency_overrides.clear()
    assert many == few, f"запросов стало {many} вместо {few}"
    assert len(data["week_events"]) == 10
    assert len([s for s in data["expiring_subs"] if s["member_id"]]) == 10


# ── Год: цели на год ─────────────────────────────────────────────────────

def test_year_goals_queries_do_not_grow_with_goals_and_tasks(db_session):
    """Цели года считаются пачкой: капитал и кредиты — одним проходом
    истории на все цели, вес — одним запросом замеров, задачи — одним
    GROUP BY, события — тремя запросами на все. Число запросов не растёт ни
    с числом целей, ни с числом задач и вхождений в них."""
    from datetime import date

    from app.application import year_goals as yg
    from app.infrastructure.db.models import (
        BodyMetricModel, CalendarEventModel, EventOccurrenceModel, RecurrenceRuleModel,
        TaskModel, WalletBalance, YearGoalModel,
    )

    today = today_local()
    for wid, wtype, bal in ((1, "REGULAR", "1000"), (2, "CREDIT", "-5000")):
        db_session.add(WalletBalance(
            wallet_id=wid, account_id=ACCT, title="W", currency="RUB", wallet_type=wtype,
            balance=Decimal(bal), is_archived=False, created_at=_NOW,
        ))
    db_session.add(BodyMetricModel(account_id=ACCT, metric_type="weight", value=Decimal("80"),
                                   recorded_at=date(today.year, 1, 1)))
    next_task = iter(range(1, 1000))
    next_event = iter(range(1, 1000))
    kinds = ("capital", "credit", "weight", "tasks", "event")
    targets = {"capital": "5000", "credit": "0", "weight": "75", "event": "50"}

    def add(goals, tasks_per_goal):
        for i in range(goals):
            for kind in kinds:
                event_id = None
                if kind == "event":
                    event_id = next(next_event)
                    db_session.add(RecurrenceRuleModel(
                        rule_id=event_id, account_id=ACCT, freq="WEEKLY", interval=1,
                        start_date=date(today.year, 1, 1), by_weekday="MO,TH",
                    ))
                    db_session.add(CalendarEventModel(
                        event_id=event_id, account_id=ACCT, title=f"Тренировка {i}", category_id=1,
                        repeat_rule_id=event_id,
                    ))
                    for d in range(tasks_per_goal):
                        db_session.add(EventOccurrenceModel(
                            account_id=ACCT, event_id=event_id, source="rule",
                            start_date=date(today.year, 1, 1) + timedelta(days=d),
                        ))
                g = YearGoalModel(account_id=ACCT, year=today.year, kind=kind, title=f"{kind} {i}",
                                  target_value=Decimal(targets[kind]) if kind in targets else None,
                                  event_id=event_id)
                db_session.add(g)
                db_session.flush()
                if kind == "tasks":
                    for _ in range(tasks_per_goal):
                        db_session.add(TaskModel(
                            task_id=next(next_task), account_id=ACCT, title="t", status="ACTIVE",
                            due_kind="DATE", due_date=today, board_status="backlog",
                            requires_expense=False, year_goal_id=g.id,
                        ))
        db_session.flush()

    add(1, 1)
    few, _ = _selects(db_session, lambda: yg.year_overview(db_session, ACCT, today.year)["goals"])
    add(4, 6)
    many, goals = _selects(db_session, lambda: yg.year_overview(db_session, ACCT, today.year)["goals"])
    assert many == few, f"запросов стало {many} вместо {few}"
    assert len(goals) == 25
    assert sum(g["tasks_total"] or 0 for g in goals) == 25
    assert all(g["status"] != "no_data" for g in goals), [g["kind"] for g in goals if g["status"] == "no_data"]
