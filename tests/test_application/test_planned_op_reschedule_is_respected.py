"""
Перенос плановой операции виден всему приложению, а не только календарю.

Перенести вхождение — значит сдвинуть один экземпляр: `scheduled_date`
остаётся ключом (по нему генератор понимает, что вхождение уже есть), а
новая дата пишется в `display_date`. Это соблюдал только календарь,
поэтому перенесённая операция продолжала висеть на старой дате в
дашборде, а Telegram слал «платёж завтра» по прежнему сроку.

Здесь проверяется, что эффективную дату уважают все потребители.
"""
import pytest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from app.infrastructure.db.models import (
    OperationOccurrence, OperationTemplateModel, CategoryInfo, WalletBalance,
    RecurrenceRuleModel,
)
from app.utils.clock import today_local

_NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)

ACCT = 1


@pytest.fixture()
def wallet(db_session):
    w = WalletBalance(
        account_id=ACCT, wallet_id=1, title="Карта",
        balance=Decimal("100000"), currency="RUB",
        wallet_type="REGULAR", is_archived=False,
        created_at=_NOW,
    )
    db_session.add(w)
    db_session.commit()
    return w


def _template(db, kind: str = "EXPENSE", title: str = "Ипотека",
              amount: str = "30000", category_id: int | None = None) -> OperationTemplateModel:
    rule = RecurrenceRuleModel(
        account_id=ACCT, freq="MONTHLY", interval=1, start_date=date(2026, 1, 1),
    )
    db.add(rule)
    db.flush()
    t = OperationTemplateModel(
        account_id=ACCT,
        title=title,
        kind=kind,
        amount=Decimal(amount),
        wallet_id=1,
        category_id=category_id,
        rule_id=rule.rule_id,
        active_from=date(2026, 1, 1),
        is_archived=False,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


def _occurrence(db, tmpl, scheduled: date, display: date | None = None) -> OperationOccurrence:
    occ = OperationOccurrence(
        account_id=ACCT,
        template_id=tmpl.template_id,
        scheduled_date=scheduled,
        display_date=display,
        status="ACTIVE",
    )
    db.add(occ)
    db.commit()
    db.refresh(occ)
    return occ


def _category(db, cat_id: int, title: str) -> CategoryInfo:
    c = CategoryInfo(
        account_id=ACCT, category_id=cat_id, title=title,
        category_type="EXPENSE", is_system=False, is_archived=False,
        created_at=_NOW,
    )
    db.add(c)
    db.commit()
    return c


class TestDashboardFollowsTheMove:
    """Жалоба пользователя: перенёс в календаре — на дашборде прежняя дата."""

    def test_moved_into_today_shows_up_today(self, db_session, wallet):
        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today + timedelta(days=5), display=today)

        from app.application.dashboard import DashboardService

        data = DashboardService(db_session).get_today_block(ACCT, today)
        titles = [i["title"] for i in data["active"]]
        assert "Ипотека" in titles

    def test_moved_out_of_today_disappears_from_today(self, db_session, wallet):
        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today, display=today + timedelta(days=5))

        from app.application.dashboard import DashboardService

        data = DashboardService(db_session).get_today_block(ACCT, today)
        titles = [i["title"] for i in data["active"]] + [i["title"] for i in data["overdue"]]
        assert "Ипотека" not in titles

    def test_moved_into_the_past_becomes_overdue(self, db_session, wallet):
        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today + timedelta(days=3),
                    display=today - timedelta(days=2))

        from app.application.dashboard import DashboardService

        data = DashboardService(db_session).get_today_block(ACCT, today)
        titles = [i["title"] for i in data["overdue"]]
        assert "Ипотека" in titles

    def test_moved_out_of_the_past_is_no_longer_overdue(self, db_session, wallet):
        """Просрочил, перенёс вперёд — красного долга быть не должно."""
        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today - timedelta(days=4),
                    display=today + timedelta(days=4))

        from app.application.dashboard import DashboardService

        data = DashboardService(db_session).get_today_block(ACCT, today)
        titles = [i["title"] for i in data["overdue"]]
        assert "Ипотека" not in titles

    def test_item_carries_the_new_date(self, db_session, wallet):
        today = today_local()
        moved_to = today + timedelta(days=2)
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today, display=moved_to)

        from app.application.dashboard import DashboardService

        payments = DashboardService(db_session).get_upcoming_payments(ACCT, today)
        ours = [p for p in payments if p["title"] == "Ипотека"]
        assert ours, "перенесённая операция пропала из ближайших платежей"
        assert ours[0]["scheduled_date"] == moved_to


class TestUpcomingPaymentsFollowTheMove:
    def test_moved_beyond_the_window_drops_out(self, db_session, wallet):
        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today + timedelta(days=3),
                    display=today + timedelta(days=200))

        from app.application.dashboard import DashboardService

        payments = DashboardService(db_session).get_upcoming_payments(ACCT, today)
        assert [p for p in payments if p["title"] == "Ипотека"] == []

    def test_moved_into_the_window_appears(self, db_session, wallet):
        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today + timedelta(days=200),
                    display=today + timedelta(days=3))

        from app.application.dashboard import DashboardService

        payments = DashboardService(db_session).get_upcoming_payments(ACCT, today)
        assert [p for p in payments if p["title"] == "Ипотека"]


class TestNotificationsFollowTheMove:
    """Жалоба пользователя: Telegram шлёт напоминание по старой дате."""

    def _run(self, db, today: date) -> list:
        from app.application.notification_engine import _run_payment_due_tomorrow
        from app.infrastructure.db.models import NotificationModel

        _run_payment_due_tomorrow(db, ACCT, today, ["telegram"])
        db.commit()
        return db.query(NotificationModel).filter(
            NotificationModel.user_id == ACCT,
            NotificationModel.rule_code == "PAYMENT_DUE_TOMORROW",
        ).all()

    def test_no_reminder_for_the_date_it_was_moved_from(self, db_session, wallet):
        today = today_local()
        tomorrow = today + timedelta(days=1)
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=tomorrow, display=tomorrow + timedelta(days=7))

        assert self._run(db_session, today) == []

    def test_reminder_fires_for_the_date_it_was_moved_to(self, db_session, wallet):
        today = today_local()
        tomorrow = today + timedelta(days=1)
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today + timedelta(days=30), display=tomorrow)

        notes = self._run(db_session, today)
        assert len(notes) == 1

    def test_untouched_occurrence_still_gets_its_reminder(self, db_session, wallet):
        """Защита от перегиба: обычная операция напоминание не теряет."""
        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today + timedelta(days=1), display=None)

        notes = self._run(db_session, today)
        assert len(notes) == 1


class TestBudgetFollowsTheMove:
    def test_plan_moves_to_the_month_it_was_moved_into(self, db_session, wallet):
        """Перенос в соседний месяц должен переносить и план."""
        _category(db_session, 10, "Жильё")
        tmpl = _template(db_session, category_id=10)
        # запланировано на 15 марта, перенесено на 5 апреля
        _occurrence(db_session, tmpl, scheduled=date(2027, 3, 15), display=date(2027, 4, 5))

        from app.application.budget_matrix import BudgetMatrixService

        view = BudgetMatrixService(db_session).build(
            account_id=ACCT, grain="month", range_count=2, anchor_year=2027, anchor_month=3,
        )
        row = next(r for r in view["expense_rows"] if r["category_id"] == 10)
        march, april = row["cells"]

        assert march["plan_planned"] == Decimal("0")
        assert april["plan_planned"] == Decimal("30000")


class TestTheMoveDoesNotCreateADuplicate:
    def test_generator_does_not_refill_the_date_it_was_moved_from(self, db_session, wallet):
        """Генератор намеренно смотрит на scheduled_date.

        Если бы он сверялся с перенесённой датой, освободившийся исходный
        день выглядел бы «ещё не сгенерированным» — и перенос превращался
        бы в размножение: операция и на старой дате, и на новой.
        """
        tmpl = _template(db_session)
        occ = _occurrence(db_session, tmpl, scheduled=date(2026, 2, 1),
                          display=date(2026, 2, 20))

        from app.application.occurrence_generator import OccurrenceGenerator

        OccurrenceGenerator(db_session).generate_operation_occurrences(ACCT)
        db_session.commit()

        same_day = db_session.query(OperationOccurrence).filter(
            OperationOccurrence.template_id == tmpl.template_id,
            OperationOccurrence.scheduled_date == date(2026, 2, 1),
        ).all()
        assert len(same_day) == 1
        assert same_day[0].id == occ.id
        assert same_day[0].display_date == date(2026, 2, 20)
