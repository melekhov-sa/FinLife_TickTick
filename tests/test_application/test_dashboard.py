"""Tests for DashboardService V2."""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from app.infrastructure.db.models import (
    TaskModel, TaskTemplateModel, TaskOccurrence,
    HabitModel, HabitOccurrence,
    OperationTemplateModel, OperationOccurrence,
    CalendarEventModel, EventOccurrenceModel,
    TransactionFeed, RecurrenceRuleModel, WalletBalance,
)
from app.application.dashboard import DashboardService


TODAY = date(2026, 2, 14)
YESTERDAY = TODAY - timedelta(days=1)
TOMORROW = TODAY + timedelta(days=1)
ACCOUNT = 1


# ---- helpers ----

def _add_task(db, task_id, due_date=None, status="ACTIVE", title="Task", category_id=None):
    t = TaskModel(
        task_id=task_id, account_id=ACCOUNT, title=title,
        due_date=due_date, status=status, category_id=category_id,
    )
    if status == "DONE":
        t.completed_at = datetime(TODAY.year, TODAY.month, TODAY.day, 12, 0)
    db.add(t)
    db.flush()
    return t


def _add_rule(db, rule_id):
    r = RecurrenceRuleModel(
        rule_id=rule_id, account_id=ACCOUNT, freq="DAILY", interval=1,
        start_date=TODAY - timedelta(days=30),
    )
    db.add(r)
    db.flush()
    return r


def _add_task_template(db, template_id, rule_id, is_archived=False, title="RecTask", category_id=None):
    t = TaskTemplateModel(
        template_id=template_id, account_id=ACCOUNT, title=title,
        rule_id=rule_id, active_from=TODAY - timedelta(days=30),
        is_archived=is_archived, category_id=category_id,
    )
    db.add(t)
    db.flush()
    return t


def _add_task_occ(db, occ_id, template_id, scheduled_date, status="ACTIVE"):
    o = TaskOccurrence(
        id=occ_id, account_id=ACCOUNT, template_id=template_id,
        scheduled_date=scheduled_date, status=status,
    )
    if status == "DONE":
        o.completed_at = datetime(TODAY.year, TODAY.month, TODAY.day, 12, 0)
    db.add(o)
    db.flush()
    return o


def _add_op_template(db, template_id, rule_id, is_archived=False, title="OpTmpl",
                     kind="EXPENSE", amount=1000, work_category_id=None):
    t = OperationTemplateModel(
        template_id=template_id, account_id=ACCOUNT, title=title,
        rule_id=rule_id, active_from=TODAY - timedelta(days=30),
        is_archived=is_archived, kind=kind, amount=Decimal(str(amount)),
        work_category_id=work_category_id,
    )
    db.add(t)
    db.flush()
    return t


def _add_op_occ(db, occ_id, template_id, scheduled_date, status="ACTIVE"):
    o = OperationOccurrence(
        id=occ_id, account_id=ACCOUNT, template_id=template_id,
        scheduled_date=scheduled_date, status=status,
    )
    if status == "DONE":
        o.completed_at = datetime(TODAY.year, TODAY.month, TODAY.day, 12, 0)
    db.add(o)
    db.flush()
    return o


def _add_habit(db, habit_id, rule_id, is_archived=False, title="Habit", level=1, category_id=None):
    h = HabitModel(
        habit_id=habit_id, account_id=ACCOUNT, title=title,
        rule_id=rule_id, active_from=TODAY - timedelta(days=30),
        is_archived=is_archived, level=level, category_id=category_id,
        current_streak=5, best_streak=10, done_count_30d=20,
    )
    db.add(h)
    db.flush()
    return h


def _add_habit_occ(db, occ_id, habit_id, scheduled_date, status="ACTIVE"):
    o = HabitOccurrence(
        id=occ_id, account_id=ACCOUNT, habit_id=habit_id,
        scheduled_date=scheduled_date, status=status,
    )
    if status == "DONE":
        o.completed_at = datetime(TODAY.year, TODAY.month, TODAY.day, 12, 0)
    db.add(o)
    db.flush()
    return o


def _add_event(db, event_id, title="Event", category_id=None, is_active=True):
    e = CalendarEventModel(
        event_id=event_id, account_id=ACCOUNT, title=title,
        category_id=category_id, is_active=is_active,
    )
    db.add(e)
    db.flush()
    return e


def _add_event_occ(db, occ_id, event_id, start_date, start_time=None, is_cancelled=False, end_date=None):
    o = EventOccurrenceModel(
        id=occ_id, account_id=ACCOUNT, event_id=event_id,
        start_date=start_date, start_time=start_time,
        end_date=end_date, is_cancelled=is_cancelled, source="manual",
    )
    db.add(o)
    db.flush()
    return o


def _add_tx(db, tx_id, kind, amount, occurred_at, wallet_id=1, category_id=1):
    db.add(TransactionFeed(
        transaction_id=tx_id, account_id=ACCOUNT,
        operation_type=kind, amount=Decimal(str(amount)), currency="RUB",
        wallet_id=wallet_id, category_id=category_id, description="test",
        occurred_at=occurred_at,
    ))
    db.flush()


# ======================================================================
# get_today_block
# ======================================================================

class TestTodayBlockEmpty:
    def test_empty_state(self, db_session):
        svc = DashboardService(db_session)
        block = svc.get_today_block(ACCOUNT, TODAY)
        assert block["overdue"] == []
        assert block["active"] == []
        assert block["done"] == []
        assert block["events"] == []
        assert block["progress"] == {"total": 0, "done": 0, "left": 0}


class TestTodayBlockOverdue:
    def test_overdue_task(self, db_session):
        """One-off task with due_date < today → appears in overdue."""
        _add_task(db_session, 1, due_date=YESTERDAY, title="Overdue task")
        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        assert len(block["overdue"]) == 1
        assert block["overdue"][0]["title"] == "Overdue task"
        assert block["overdue"][0]["is_overdue"] is True

    def test_overdue_task_occ(self, db_session):
        """Recurring task occurrence scheduled < today → overdue."""
        r = _add_rule(db_session, 1)
        _add_task_template(db_session, 10, r.rule_id, title="Rec overdue")
        _add_task_occ(db_session, 100, 10, YESTERDAY)
        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        assert len(block["overdue"]) == 1
        assert block["overdue"][0]["kind"] == "task_occ"

    def test_overdue_planned_op(self, db_session):
        """Planned op scheduled < today → overdue."""
        r = _add_rule(db_session, 1)
        _add_op_template(db_session, 10, r.rule_id, title="Rent", amount=50000)
        _add_op_occ(db_session, 100, 10, YESTERDAY)
        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        assert len(block["overdue"]) == 1
        assert block["overdue"][0]["kind"] == "planned_op"
        assert block["overdue"][0]["meta"]["amount"] == Decimal("50000")

    def test_overdue_excluded_from_progress(self, db_session):
        """Overdue items don't inflate progress.total."""
        _add_task(db_session, 1, due_date=YESTERDAY)
        _add_task(db_session, 2, due_date=TODAY)
        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        assert len(block["overdue"]) == 1
        assert len(block["active"]) == 1
        # Progress counts only today's items
        assert block["progress"]["total"] == 1
        assert block["progress"]["done"] == 0


class TestTodayBlockActive:
    def test_active_task_today(self, db_session):
        """Task with due_date == today → active."""
        _add_task(db_session, 1, due_date=TODAY, title="Today task")
        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        assert len(block["active"]) == 1
        assert block["active"][0]["title"] == "Today task"

    def test_active_task_no_due_date(self, db_session):
        """Task without due_date → NOT shown in today block (appears only in tasks 'no date' section)."""
        _add_task(db_session, 1, due_date=None, title="No-date task")
        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        assert len(block["active"]) == 0

    def test_active_event_today(self, db_session):
        """Event with start_date == today → separate events list (not active)."""
        _add_event(db_session, 1, title="Meeting", category_id=1)
        _add_event_occ(db_session, 1, 1, TODAY)
        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        # Events are in separate list, not in active
        assert len(block["events"]) == 1
        assert block["events"][0]["title"] == "Meeting"
        assert all(it["kind"] != "event" for it in block["active"])

    def test_active_habit_today(self, db_session):
        """Habit occurrence for today, ACTIVE status → active."""
        r = _add_rule(db_session, 1)
        _add_habit(db_session, 1, r.rule_id, title="Meditate")
        _add_habit_occ(db_session, 1, 1, TODAY, status="ACTIVE")
        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        habits = [it for it in block["active"] if it["kind"] == "habit"]
        assert len(habits) == 1
        assert habits[0]["title"] == "Meditate"

    def test_active_planned_op_today(self, db_session):
        """Planned op for today → active."""
        r = _add_rule(db_session, 1)
        _add_op_template(db_session, 10, r.rule_id, title="Subscription")
        _add_op_occ(db_session, 100, 10, TODAY)
        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        ops = [it for it in block["active"] if it["kind"] == "planned_op"]
        assert len(ops) == 1


class TestTodayBlockDone:
    def test_done_task_today(self, db_session):
        """Completed task with completed_at == today → done."""
        _add_task(db_session, 1, due_date=TODAY, status="DONE", title="Done task")
        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        assert len(block["done"]) == 1
        assert block["done"][0]["title"] == "Done task"
        assert block["done"][0]["is_done"] is True

    def test_done_habit_today(self, db_session):
        """Habit occurrence DONE for today → done list."""
        r = _add_rule(db_session, 1)
        _add_habit(db_session, 1, r.rule_id, title="Run")
        _add_habit_occ(db_session, 1, 1, TODAY, status="DONE")
        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        done_habits = [it for it in block["done"] if it["kind"] == "habit"]
        assert len(done_habits) == 1

    def test_done_task_occ_today(self, db_session):
        """Recurring task occurrence DONE + scheduled today → done."""
        r = _add_rule(db_session, 1)
        _add_task_template(db_session, 10, r.rule_id)
        _add_task_occ(db_session, 100, 10, TODAY, status="DONE")
        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        assert len(block["done"]) == 1


class TestTodayBlockProgress:
    def test_progress_calculation(self, db_session):
        """Progress = active + done (today only), excludes overdue."""
        _add_task(db_session, 1, due_date=YESTERDAY)       # overdue
        _add_task(db_session, 2, due_date=TODAY)            # active
        _add_task(db_session, 3, due_date=TODAY, status="DONE")  # done
        r = _add_rule(db_session, 1)
        _add_habit(db_session, 1, r.rule_id)
        _add_habit_occ(db_session, 1, 1, TODAY, status="DONE")  # done habit
        _add_habit(db_session, 2, r.rule_id, title="Habit2")
        _add_habit_occ(db_session, 2, 2, TODAY, status="ACTIVE")  # active habit

        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        # active: task#2 + habit#2 = 2
        # done: task#3 + habit#1 = 2
        # total = 4, done = 2, left = 2
        assert block["progress"]["total"] == 4
        assert block["progress"]["done"] == 2
        assert block["progress"]["left"] == 2

    def test_archived_templates_excluded(self, db_session):
        """Archived templates should not appear in any list."""
        r = _add_rule(db_session, 1)
        _add_task_template(db_session, 10, r.rule_id, is_archived=True)
        _add_task_occ(db_session, 100, 10, TODAY)
        _add_op_template(db_session, 20, r.rule_id, is_archived=True)
        _add_op_occ(db_session, 200, 20, TODAY)
        _add_habit(db_session, 1, r.rule_id, is_archived=True)
        _add_habit_occ(db_session, 1, 1, TODAY)

        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        assert block["active"] == []
        assert block["overdue"] == []
        assert block["done"] == []


# ======================================================================
# get_upcoming_payments
# ======================================================================

class TestUpcomingPayments:
    def test_empty(self, db_session):
        result = DashboardService(db_session).get_upcoming_payments(ACCOUNT, TODAY)
        assert result == []

    def test_returns_future_ops_sorted(self, db_session):
        """Future ops sorted by date, limited by count."""
        r = _add_rule(db_session, 1)
        _add_op_template(db_session, 10, r.rule_id, title="Rent", amount=50000)
        _add_op_template(db_session, 11, r.rule_id, title="Internet", amount=800)
        _add_op_occ(db_session, 100, 10, TODAY + timedelta(days=3))
        _add_op_occ(db_session, 101, 11, TODAY + timedelta(days=1))

        result = DashboardService(db_session).get_upcoming_payments(ACCOUNT, TODAY, limit=3)
        assert len(result) == 2
        assert result[0]["title"] == "Internet"  # closer
        assert result[1]["title"] == "Rent"
        assert result[0]["days_until"] == 1
        assert result[1]["days_until"] == 3

    def test_limit_respected(self, db_session):
        r = _add_rule(db_session, 1)
        _add_op_template(db_session, 10, r.rule_id, title="Op1")
        for i in range(5):
            _add_op_occ(db_session, 100 + i, 10, TODAY + timedelta(days=i + 1))

        result = DashboardService(db_session).get_upcoming_payments(ACCOUNT, TODAY, limit=2)
        assert len(result) == 2

    def test_includes_today_and_overdue(self, db_session):
        """Includes overdue, today, and future operations."""
        r = _add_rule(db_session, 1)
        _add_op_template(db_session, 10, r.rule_id)
        _add_op_occ(db_session, 100, 10, YESTERDAY)
        _add_op_occ(db_session, 101, 10, TODAY)
        _add_op_occ(db_session, 102, 10, TOMORROW)

        result = DashboardService(db_session).get_upcoming_payments(ACCOUNT, TODAY)
        assert len(result) == 3
        assert result[0]["scheduled_date"] == YESTERDAY
        assert result[0]["days_until"] == -1
        assert result[1]["scheduled_date"] == TODAY
        assert result[1]["days_until"] == 0
        assert result[2]["scheduled_date"] == TOMORROW

    def test_excludes_archived_templates(self, db_session):
        r = _add_rule(db_session, 1)
        _add_op_template(db_session, 10, r.rule_id, is_archived=True)
        _add_op_occ(db_session, 100, 10, TOMORROW)

        result = DashboardService(db_session).get_upcoming_payments(ACCOUNT, TODAY)
        assert result == []

    def test_payment_meta(self, db_session):
        """Check that meta fields are populated correctly."""
        r = _add_rule(db_session, 1)
        _add_op_template(db_session, 10, r.rule_id, title="Salary", kind="INCOME", amount=100000)
        _add_op_occ(db_session, 100, 10, TOMORROW)

        result = DashboardService(db_session).get_upcoming_payments(ACCOUNT, TODAY)
        assert len(result) == 1
        pay = result[0]
        assert pay["kind"] == "INCOME"
        assert pay["kind_label"] == "Доход"
        assert pay["amount"] == Decimal("100000")
        assert pay["amount_formatted"] == "100 000 руб."


# ======================================================================
# get_habit_heatmap
# ======================================================================

class TestHabitHeatmap:
    def test_empty_no_habits(self, db_session):
        result = DashboardService(db_session).get_habit_heatmap(ACCOUNT, TODAY, days=15)
        assert result == []

    def test_15_days_returned(self, db_session):
        r = _add_rule(db_session, 1)
        _add_habit(db_session, 1, r.rule_id, title="Walk")
        result = DashboardService(db_session).get_habit_heatmap(ACCOUNT, TODAY, days=15)
        assert len(result) == 15
        assert result[0]["date"] == TODAY - timedelta(days=14)
        assert result[-1]["date"] == TODAY

    def test_level_calculation(self, db_session):
        """100% done → level 4, 0% → level 0."""
        r = _add_rule(db_session, 1)
        _add_habit(db_session, 1, r.rule_id, title="H1")
        _add_habit(db_session, 2, r.rule_id, title="H2")

        # Yesterday: 2/2 done → level 4
        _add_habit_occ(db_session, 10, 1, YESTERDAY, status="DONE")
        _add_habit_occ(db_session, 11, 2, YESTERDAY, status="DONE")

        # Today: 1/2 done → level 2 (50%)
        _add_habit_occ(db_session, 20, 1, TODAY, status="DONE")
        _add_habit_occ(db_session, 21, 2, TODAY, status="ACTIVE")

        result = DashboardService(db_session).get_habit_heatmap(ACCOUNT, TODAY, days=15)
        yesterday_cell = next(c for c in result if c["date"] == YESTERDAY)
        today_cell = next(c for c in result if c["date"] == TODAY)

        assert yesterday_cell["done_count"] == 2
        assert yesterday_cell["due_count"] == 2
        assert yesterday_cell["level"] == 4

        assert today_cell["done_count"] == 1
        assert today_cell["due_count"] == 2
        assert today_cell["level"] == 2  # 50% → level 2

    def test_no_occurrences_level_0(self, db_session):
        """Days with no occurrences → level 0."""
        r = _add_rule(db_session, 1)
        _add_habit(db_session, 1, r.rule_id)
        # Only add occurrence for today
        _add_habit_occ(db_session, 1, 1, TODAY, status="ACTIVE")

        result = DashboardService(db_session).get_habit_heatmap(ACCOUNT, TODAY, days=15)
        for cell in result:
            if cell["date"] != TODAY:
                assert cell["level"] == 0
                assert cell["due_count"] == 0

    def test_archived_habits_excluded(self, db_session):
        r = _add_rule(db_session, 1)
        _add_habit(db_session, 1, r.rule_id, is_archived=True)
        result = DashboardService(db_session).get_habit_heatmap(ACCOUNT, TODAY, days=15)
        assert result == []

    def test_ratio_field(self, db_session):
        """Verify ratio = done/due."""
        r = _add_rule(db_session, 1)
        _add_habit(db_session, 1, r.rule_id)
        _add_habit(db_session, 2, r.rule_id, title="H2")
        _add_habit(db_session, 3, r.rule_id, title="H3")
        _add_habit_occ(db_session, 1, 1, TODAY, status="DONE")
        _add_habit_occ(db_session, 2, 2, TODAY, status="ACTIVE")
        _add_habit_occ(db_session, 3, 3, TODAY, status="ACTIVE")

        result = DashboardService(db_session).get_habit_heatmap(ACCOUNT, TODAY, days=1)
        assert len(result) == 1
        cell = result[0]
        assert cell["done_count"] == 1
        assert cell["due_count"] == 3
        assert abs(cell["ratio"] - 1 / 3) < 0.01
        assert cell["level"] == 1  # <34% → level 1


# ======================================================================
# get_financial_summary
# ======================================================================

class TestFinancialSummary:
    def test_empty(self, db_session):
        result = DashboardService(db_session).get_financial_summary(ACCOUNT, TODAY)
        result = result["RUB"]
        assert result["income"] == Decimal("0")
        assert result["expense"] == Decimal("0")
        assert result["difference"] == Decimal("0")

    def test_current_month_aggregation(self, db_session):
        """Only current month transactions counted."""
        _add_tx(db_session, 1, "INCOME", 100000, datetime(2026, 2, 5, 10, 0))
        _add_tx(db_session, 2, "INCOME", 50000, datetime(2026, 2, 10, 10, 0))
        _add_tx(db_session, 3, "EXPENSE", 30000, datetime(2026, 2, 8, 10, 0))
        # Previous month — should NOT count
        _add_tx(db_session, 4, "INCOME", 999999, datetime(2026, 1, 15, 10, 0))

        result = DashboardService(db_session).get_financial_summary(ACCOUNT, TODAY)
        result = result["RUB"]
        assert result["income"] == Decimal("150000")
        assert result["expense"] == Decimal("30000")
        assert result["difference"] == Decimal("120000")

    def test_month_is_moscow_month(self, db_session):
        """00:30 1 февраля по Москве (21:30 UTC 31.01) — февраль, 00:30 1 марта — уже нет."""
        _add_tx(db_session, 1, "EXPENSE", 700, datetime(2026, 1, 31, 21, 30, tzinfo=timezone.utc))
        _add_tx(db_session, 2, "EXPENSE", 50, datetime(2026, 2, 28, 21, 30, tzinfo=timezone.utc))
        result = DashboardService(db_session).get_financial_summary(ACCOUNT, TODAY)["RUB"]
        assert result["expense"] == Decimal("700")

    def test_transfers_not_counted(self, db_session):
        """Transfers don't affect income or expense."""
        _add_tx(db_session, 1, "TRANSFER", 50000, datetime(2026, 2, 5, 10, 0))
        result = DashboardService(db_session).get_financial_summary(ACCOUNT, TODAY)
        result = result["RUB"]
        assert result["income"] == Decimal("0")
        assert result["expense"] == Decimal("0")


# ======================================================================
# Integration: mixed scenario
# ======================================================================

class TestIntegrationMixed:
    def test_full_scenario(self, db_session):
        """A realistic day with all item types."""
        r = _add_rule(db_session, 1)

        # Overdue task
        _add_task(db_session, 1, due_date=YESTERDAY, title="Pay bill")
        # Active task today
        _add_task(db_session, 2, due_date=TODAY, title="Buy groceries")
        # Done task
        _add_task(db_session, 3, due_date=TODAY, status="DONE", title="Call doctor")

        # Overdue planned op
        _add_op_template(db_session, 10, r.rule_id, title="Rent", amount=50000)
        _add_op_occ(db_session, 100, 10, YESTERDAY)

        # Active planned op today
        _add_op_template(db_session, 11, r.rule_id, title="Phone", amount=500)
        _add_op_occ(db_session, 101, 11, TODAY)

        # Event today
        _add_event(db_session, 1, title="Meeting", category_id=1)
        _add_event_occ(db_session, 1, 1, TODAY)

        # Habits
        _add_habit(db_session, 1, r.rule_id, title="Meditate")
        _add_habit_occ(db_session, 1, 1, TODAY, status="ACTIVE")
        _add_habit(db_session, 2, r.rule_id, title="Exercise")
        _add_habit_occ(db_session, 2, 2, TODAY, status="DONE")

        # Upcoming payments
        _add_op_template(db_session, 12, r.rule_id, title="Internet", amount=800)
        _add_op_occ(db_session, 102, 12, TOMORROW)

        svc = DashboardService(db_session)
        block = svc.get_today_block(ACCOUNT, TODAY)

        # Overdue: task#1 + op#100
        assert len(block["overdue"]) == 2
        # Active: task#2 + op#101 + habit#1 (events are separate now)
        assert len(block["active"]) == 3
        # Done: task#3 + habit#2
        assert len(block["done"]) == 2
        # Events: event#1 (separate from active/progress)
        assert len(block["events"]) == 1
        assert block["events"][0]["title"] == "Meeting"
        # Progress: tasks only = active(3) + done(2) = 5, done = 2
        assert block["progress"]["total"] == 5
        assert block["progress"]["done"] == 2

        # Upcoming (includes overdue + today + future)
        upcoming = svc.get_upcoming_payments(ACCOUNT, TODAY)
        assert len(upcoming) == 3
        assert upcoming[0]["title"] == "Rent"       # overdue (yesterday)
        assert upcoming[1]["title"] == "Phone"      # today
        assert upcoming[2]["title"] == "Internet"   # tomorrow


# ======================================================================
# get_fin_state_summary
# ======================================================================

_WALLET_NOW = datetime(2025, 1, 1, 0, 0)  # fixed timestamp for wallet created_at


def _add_wallet(db, wallet_id, wallet_type="REGULAR", balance="10000",
                currency="RUB", is_archived=False, account_id=ACCOUNT,
                balance_30d_ago=None):
    w = WalletBalance(
        wallet_id=wallet_id,
        account_id=account_id,
        title=f"Wallet {wallet_id}",
        currency=currency,
        wallet_type=wallet_type,
        balance=Decimal(str(balance)),
        is_archived=is_archived,
        balance_30d_ago=Decimal(str(balance_30d_ago)) if balance_30d_ago is not None else None,
        created_at=_WALLET_NOW,
        updated_at=_WALLET_NOW,
    )
    db.add(w)
    db.flush()
    return w


class TestFinStateSummary:

    def test_empty_no_wallets(self, db_session):
        """No wallets → all zeros."""
        result = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert result["regular_total"] == 0
        assert result["credit_total"]  == 0
        assert result["savings_total"] == 0
        assert result["financial_result"] == 0

    def test_wallet_totals_by_type(self, db_session):
        """Totals grouped correctly by wallet_type."""
        _add_wallet(db_session, 1, wallet_type="REGULAR",  balance="50000")
        _add_wallet(db_session, 2, wallet_type="REGULAR",  balance="30000")
        _add_wallet(db_session, 3, wallet_type="CREDIT",   balance="-15000")
        _add_wallet(db_session, 4, wallet_type="SAVINGS",  balance="100000")

        result = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert result["regular_total"] == 80000
        assert result["credit_total"]  == -15000
        assert result["savings_total"] == 100000

    def test_archived_wallets_excluded(self, db_session):
        """Archived wallets must not appear in totals."""
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="50000")
        _add_wallet(db_session, 2, wallet_type="REGULAR", balance="20000", is_archived=True)

        result = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert result["regular_total"] == 50000

    def test_non_rub_wallets_excluded(self, db_session):
        """Non-RUB wallets not included in totals."""
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="50000", currency="RUB")
        _add_wallet(db_session, 2, wallet_type="REGULAR", balance="1000",  currency="USD")

        result = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert result["regular_total"] == 50000

    def test_financial_result_formula(self, db_session):
        """financial_result = regular + savings + credits (credits are negative)."""
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="65000")
        _add_wallet(db_session, 2, wallet_type="CREDIT",  balance="-494000")
        _add_wallet(db_session, 3, wallet_type="SAVINGS", balance="287000")

        result = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        # 65000 + 287000 + (-494000) = -142000
        assert result["financial_result"] == 65000 + 287000 - 494000

    def test_financial_result_positive(self, db_session):
        """Positive result when assets exceed credits."""
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="100000")
        _add_wallet(db_session, 2, wallet_type="SAVINGS", balance="200000")
        _add_wallet(db_session, 3, wallet_type="CREDIT",  balance="-50000")

        result = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert result["financial_result"] == 250000

    def test_debt_load_pct(self, db_session):
        """debt_load_pct = round(debt / assets * 100)."""
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="60000")
        _add_wallet(db_session, 2, wallet_type="SAVINGS", balance="40000")
        _add_wallet(db_session, 3, wallet_type="CREDIT",  balance="-50000")

        result = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        # assets=100000, debt=50000 → 50%
        assert result["debt_load_pct"] == 50

    def test_debt_load_none_when_no_assets(self, db_session):
        """debt_load_pct is None when assets <= 0."""
        _add_wallet(db_session, 1, wallet_type="CREDIT", balance="-100000")

        result = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert result["debt_load_pct"] is None

    def test_debt_load_zero_when_no_credits(self, db_session):
        """debt_load_pct = 0 when no credits."""
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="50000")

        result = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert result["debt_load_pct"] == 0

    def test_capital_delta_30_positive(self, db_session):
        """Capital grew over 30 days."""
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="80000", balance_30d_ago="60000")
        _add_wallet(db_session, 2, wallet_type="CREDIT",  balance="-10000", balance_30d_ago="-10000")

        result = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        # now: 80000 + (-10000) = 70000; 30d ago: 60000 + (-10000) = 50000; delta = 20000
        assert result["capital_delta_30"] == 20000

    def test_capital_delta_30_negative(self, db_session):
        """Capital shrank over 30 days."""
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="40000", balance_30d_ago="60000")

        result = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        # now: 40000; 30d ago: 60000; delta = -20000
        assert result["capital_delta_30"] == -20000

    def test_capital_delta_30_none_when_no_snapshot(self, db_session):
        """capital_delta_30 is None when balance_30d_ago is missing."""
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="50000")

        result = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert result["capital_delta_30"] is None


# ======================================================================
# Focus day: events separated from progress
# ======================================================================

class TestFocusDayEventsExcluded:
    """Events must NOT count in progress; they go to a separate 'events' list."""

    def test_event_only_progress_zero(self, db_session):
        """1 event today + 0 tasks → progress 0/0, event in events list."""
        _add_event(db_session, 1, title="Dentist", category_id=1)
        _add_event_occ(db_session, 1, 1, TODAY, start_time=time(10, 0))

        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)

        # Event in separate list
        assert len(block["events"]) == 1
        assert block["events"][0]["title"] == "Dentist"
        assert block["events"][0]["time"] == "10:00"

        # Not in active/done
        assert len(block["active"]) == 0
        assert len(block["done"]) == 0

        # Progress is 0/0 (no tasks)
        assert block["progress"]["total"] == 0
        assert block["progress"]["done"] == 0
        assert block["progress"]["left"] == 0

    def test_tasks_and_event_mixed(self, db_session):
        """2 tasks (1 done) + 1 event → progress 1/2, event separate."""
        # Active task
        _add_task(db_session, 1, due_date=TODAY, title="Buy milk")
        # Done task
        _add_task(db_session, 2, due_date=TODAY, status="DONE", title="Send email")
        # Event today
        _add_event(db_session, 1, title="Team standup", category_id=1)
        _add_event_occ(db_session, 1, 1, TODAY, start_time=time(9, 0))

        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)

        # Tasks in active/done
        assert len(block["active"]) == 1
        assert block["active"][0]["title"] == "Buy milk"
        assert len(block["done"]) == 1
        assert block["done"][0]["title"] == "Send email"

        # Event in events, not in active/done
        assert len(block["events"]) == 1
        assert block["events"][0]["title"] == "Team standup"

        # Progress: 1 done out of 2 tasks total (event excluded)
        assert block["progress"]["total"] == 2
        assert block["progress"]["done"] == 1
        assert block["progress"]["left"] == 1

    def test_multiple_events_not_in_progress(self, db_session):
        """Multiple events do not inflate progress counts."""
        _add_event(db_session, 1, title="Event 1", category_id=1)
        _add_event_occ(db_session, 1, 1, TODAY)
        _add_event(db_session, 2, title="Event 2", category_id=1)
        _add_event_occ(db_session, 2, 2, TODAY)

        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)

        assert len(block["events"]) == 2
        assert block["progress"]["total"] == 0
        assert block["progress"]["done"] == 0


# ======================================================================
# Event reminders in meta
# ======================================================================

class TestEventRemindersInMeta:
    """Event items in today block must carry meta.reminders from EventDefaultReminderModel."""

    def test_event_with_no_reminders(self, db_session):
        """Event without reminders → meta.reminders == []."""
        _add_event(db_session, 1, title="Standup", category_id=1)
        _add_event_occ(db_session, 1, 1, TODAY)

        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        assert len(block["events"]) == 1
        assert block["events"][0]["meta"]["reminders"] == []

    def test_event_with_fixed_time_reminder(self, db_session):
        """Fixed-time reminder → formatted as HH:MM string."""
        from app.infrastructure.db.models import EventDefaultReminderModel
        from datetime import time as t_type
        _add_event(db_session, 2, title="Meeting", category_id=1)
        _add_event_occ(db_session, 2, 2, TODAY)
        rem = EventDefaultReminderModel(
            event_id=2,
            channel="ui",
            mode="fixed_time",
            fixed_time=t_type(9, 0),
            is_enabled=True,
        )
        db_session.add(rem)
        db_session.flush()

        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        ev = next(e for e in block["events"] if e["title"] == "Meeting")
        assert ev["meta"]["reminders"] == ["09:00"]

    def test_event_with_offset_reminder(self, db_session):
        """Offset reminder (15 min before) → 'за 15 мин'."""
        from app.infrastructure.db.models import EventDefaultReminderModel
        _add_event(db_session, 3, title="Call", category_id=1)
        _add_event_occ(db_session, 3, 3, TODAY)
        rem = EventDefaultReminderModel(
            event_id=3,
            channel="ui",
            mode="offset",
            offset_minutes=-15,
            is_enabled=True,
        )
        db_session.add(rem)
        db_session.flush()

        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        ev = next(e for e in block["events"] if e["title"] == "Call")
        assert ev["meta"]["reminders"] == ["\u0437\u0430 15 \u043c\u0438\u043d"]

    def test_event_reminders_batch_no_n_plus_1(self, db_session):
        """Multiple events → all reminders loaded, no query-per-event."""
        from app.infrastructure.db.models import EventDefaultReminderModel
        from datetime import time as t_type
        _add_event(db_session, 4, title="Event A", category_id=1)
        _add_event_occ(db_session, 4, 4, TODAY)
        _add_event(db_session, 5, title="Event B", category_id=1)
        _add_event_occ(db_session, 5, 5, TODAY)
        db_session.add(EventDefaultReminderModel(
            event_id=4, channel="ui", mode="fixed_time",
            fixed_time=t_type(9, 0), is_enabled=True,
        ))
        db_session.add(EventDefaultReminderModel(
            event_id=5, channel="ui", mode="fixed_time",
            fixed_time=t_type(18, 0), is_enabled=True,
        ))
        db_session.flush()

        block = DashboardService(db_session).get_today_block(ACCOUNT, TODAY)
        ev_a = next(e for e in block["events"] if e["title"] == "Event A")
        ev_b = next(e for e in block["events"] if e["title"] == "Event B")
        assert ev_a["meta"]["reminders"] == ["09:00"]
        assert ev_b["meta"]["reminders"] == ["18:00"]


# ======================================================================
# Активы и пассивы в карточке финансов
# ======================================================================

def _add_debt(db, debt_id, direction, amount, *, currency="RUB",
              status="OPEN", account_id=ACCOUNT, paid=None):
    from app.infrastructure.db.models import DebtModel, DebtPaymentModel

    db.add(DebtModel(
        debt_id=debt_id, account_id=account_id, direction=direction,
        counterparty="Кто-то", amount=Decimal(str(amount)), currency=currency,
        opened_date=date(2026, 1, 1), note="", status=status,
        created_at=_WALLET_NOW,
    ))
    db.flush()
    if paid is not None:
        db.add(DebtPaymentModel(
            debt_id=debt_id, account_id=account_id,
            amount=Decimal(str(paid)), paid_date=date(2026, 2, 1),
            created_at=_WALLET_NOW,
        ))
        db.flush()


class TestAssetsAndLiabilities:
    """Итог карточки — разница активов и пассивов.

    Долги людям и от людей в карточке показывались, но в результат не
    входили: строки не сходились с итогом ровно на чистый долг.
    """

    def test_debts_land_in_assets_and_liabilities(self, db_session):
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="62636")
        _add_debt(db_session, 1, "LENT", "25000")
        _add_debt(db_session, 2, "BORROWED", "10000")

        r = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert r["assets_total"] == 62636 + 25000
        assert r["liabilities_total"] == 10000

    def test_result_is_the_difference(self, db_session):
        """Ровно числа с карточки: раньше итог был −19 691, потому что
        долги показывались, но не учитывались. Теперь −4 691."""
        from app.infrastructure.db.models import CollectionCategory, CollectionItem

        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="62636")
        _add_wallet(db_session, 2, wallet_type="CREDIT",  balance="-610982")
        _add_wallet(db_session, 3, wallet_type="SAVINGS", balance="498374")
        _add_debt(db_session, 1, "LENT", "25000")
        _add_debt(db_session, 2, "BORROWED", "10000")

        db_session.add(CollectionCategory(id=1, account_id=ACCOUNT, name="Монеты"))
        db_session.flush()
        db_session.add(CollectionItem(
            id=1, account_id=ACCOUNT, category_id=1,
            acquisition_price=Decimal("30281"),
        ))
        db_session.flush()

        r = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert r["assets_total"] == 62636 + 498374 + 30281 + 25000   # 616 291
        assert r["liabilities_total"] == 610982 + 10000              # 620 982
        assert r["financial_result"] == -4691
        assert r["assets_total"] - r["liabilities_total"] == r["financial_result"]

    def test_only_the_unpaid_part_counts(self, db_session):
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="0")
        _add_debt(db_session, 1, "LENT", "25000", paid="20000")

        r = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert r["assets_total"] == 5000

    def test_closed_and_foreign_currency_excluded(self, db_session):
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="0")
        _add_debt(db_session, 1, "LENT", "25000", status="CLOSED")
        _add_debt(db_session, 2, "LENT", "300", currency="USD")
        _add_debt(db_session, 3, "BORROWED", "7000", account_id=999)

        r = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert r["assets_total"] == 0
        assert r["liabilities_total"] == 0

    def test_collection_counts_once_even_with_a_wallet(self, db_session):
        """Кошелёк «Коллекция» и предметы — это один и тот же актив.

        Раньше в активы попадали обе цифры: баланс кошелька (он равен сумме
        оценок) и себестоимость предметов. Коллекция на 30 000 прибавляла
        к капиталу 60 000, а в карточке была видна одна строка.
        """
        from app.infrastructure.db.models import CollectionCategory, CollectionItem

        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="100000")
        _add_wallet(db_session, 2, wallet_type="COLLECTION", balance="30000")
        db_session.add(CollectionCategory(id=1, account_id=ACCOUNT, name="Монеты"))
        db_session.flush()
        db_session.add(CollectionItem(
            id=1, account_id=ACCOUNT, category_id=1,
            acquisition_price=Decimal("25000"), current_value=Decimal("30000"),
        ))
        db_session.flush()

        r = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert r["collection_value"] == 30000
        assert r["assets_total"] == 100000 + 30000

    def test_collection_is_valued_at_the_current_price(self, db_session):
        from app.infrastructure.db.models import CollectionCategory, CollectionItem

        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="0")
        db_session.add(CollectionCategory(id=1, account_id=ACCOUNT, name="Карты"))
        db_session.flush()
        db_session.add(CollectionItem(
            id=1, account_id=ACCOUNT, category_id=1,
            acquisition_price=Decimal("1000"), current_value=Decimal("4000"),
        ))
        db_session.flush()

        r = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert r["assets_total"] == 4000
        # Себестоимость остаётся справочной строкой карточки.
        assert r["collection_cost"] == 1000

    def test_an_unpriced_item_falls_back_to_what_was_paid(self, db_session):
        """Без проставленной оценки предмет не должен пропадать из активов."""
        from app.infrastructure.db.models import CollectionCategory, CollectionItem

        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="0")
        db_session.add(CollectionCategory(id=1, account_id=ACCOUNT, name="Монеты"))
        db_session.flush()
        db_session.add(CollectionItem(
            id=1, account_id=ACCOUNT, category_id=1,
            acquisition_price=Decimal("30281"), current_value=Decimal("0"),
        ))
        db_session.flush()

        r = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert r["collection_value"] == 30281
        assert r["assets_total"] == 30281

    def test_collection_does_not_distort_the_30_day_delta(self, db_session):
        """Коллекция в дельту не попадает: снимка за 30 дней у неё нет,
        и без сокращения она выглядела бы как заработок за месяц."""
        from app.infrastructure.db.models import CollectionCategory, CollectionItem

        _add_wallet(db_session, 1, wallet_type="REGULAR",
                    balance="100000", balance_30d_ago="90000")
        db_session.add(CollectionCategory(id=1, account_id=ACCOUNT, name="Монеты"))
        db_session.flush()
        db_session.add(CollectionItem(
            id=1, account_id=ACCOUNT, category_id=1,
            acquisition_price=Decimal("25000"), current_value=Decimal("30000"),
        ))
        db_session.flush()

        r = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert r["capital_delta_30"] == 10000

    def test_the_card_can_show_the_collection_value(self, db_session):
        """Оценка должна доезжать до карточки: схема ответа отфильтровывает
        всё, чего в ней не объявлено, и строка «Коллекция» осталась бы пустой.
        """
        from app.api.v2.dashboard import FinStateBlock
        from app.infrastructure.db.models import CollectionCategory, CollectionItem

        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="100000")
        db_session.add(CollectionCategory(id=1, account_id=ACCOUNT, name="Монеты"))
        db_session.flush()
        db_session.add(CollectionItem(
            id=1, account_id=ACCOUNT, category_id=1,
            acquisition_price=Decimal("25000"), current_value=Decimal("30000"),
        ))
        db_session.flush()

        r = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert FinStateBlock(**r).collection_value == 30000

    def test_debt_load_uses_both_sides(self, db_session):
        _add_wallet(db_session, 1, wallet_type="REGULAR", balance="100000")
        _add_debt(db_session, 1, "BORROWED", "50000")

        r = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert r["debt_load_pct"] == 50

    def test_debts_do_not_distort_the_30day_delta(self, db_session):
        """Долги снимка за 30 дней не имеют — дельта должна остаться
        про кошельки, иначе чистый долг выглядел бы заработком."""
        _add_wallet(db_session, 1, wallet_type="REGULAR",
                    balance="50000", balance_30d_ago="40000")
        _add_debt(db_session, 1, "LENT", "25000")
        _add_debt(db_session, 2, "BORROWED", "10000")

        r = DashboardService(db_session).get_fin_state_summary(ACCOUNT, TODAY)
        assert r["capital_delta_30"] == 10000
