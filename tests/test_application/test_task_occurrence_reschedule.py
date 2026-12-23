"""
Перенос одного экземпляра повторяющейся задачи.

Пример: «убрать комнату» каждое первое число. Перенос экземпляра с 1-го
на 2-е не должен ни менять расписание, ни плодить дубль, ни оставлять
задачу висеть на первом числе в других местах приложения.

Механика та же, что у плановых операций: новая дата пишется в
display_date, а scheduled_date остаётся ключом уникальности
(uq_task_occurrence) и якорем для генератора вхождений.
"""
from datetime import date, datetime, timedelta, timezone

from app.infrastructure.db.models import (
    TaskOccurrence, TaskTemplateModel, RecurrenceRuleModel,
)
from app.utils.clock import today_local

ACCT = 1
_NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _first_of_month(shift: int) -> date:
    """Первое число месяца через shift от текущего.

    Даты считаются от сегодня, а не берутся константами: генератор
    работает в окне [сегодня-30, сегодня+90], и зашитые даты
    проваливались бы мимо окна по мере старения тестов.
    """
    t = today_local()
    month = t.month - 1 + shift
    return date(t.year + month // 12, month % 12 + 1, 1)


def _template(db, title: str = "Убрать комнату",
              active_from: date | None = None) -> TaskTemplateModel:
    start = active_from or _first_of_month(1)
    rule = RecurrenceRuleModel(
        account_id=ACCT, freq="MONTHLY", interval=1,
        start_date=start, by_monthday=1,
    )
    db.add(rule)
    db.flush()
    t = TaskTemplateModel(
        account_id=ACCT, title=title, rule_id=rule.rule_id,
        active_from=start, is_archived=False,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


def _occurrence(db, tmpl, scheduled: date, display: date | None = None,
                status: str = "ACTIVE") -> TaskOccurrence:
    occ = TaskOccurrence(
        account_id=ACCT, template_id=tmpl.template_id,
        scheduled_date=scheduled, display_date=display, status=status,
    )
    db.add(occ)
    db.commit()
    db.refresh(occ)
    return occ


class TestTheScheduleItselfIsUntouched:
    def test_moving_one_instance_leaves_the_rule_alone(self, db_session):
        """Перенос экземпляра — не правка расписания."""
        tmpl = _template(db_session)
        first = _first_of_month(1)
        _occurrence(db_session, tmpl, scheduled=first, display=first + timedelta(days=1))

        rule = db_session.query(RecurrenceRuleModel).filter(
            RecurrenceRuleModel.rule_id == tmpl.rule_id,
        ).first()
        assert rule.by_monthday == 1
        assert rule.freq == "MONTHLY"

    def test_the_next_instance_still_lands_on_the_first(self, db_session):
        """Следующий месяц приходит по правилу, а не вслед за переносом."""
        tmpl = _template(db_session)
        first = _first_of_month(1)
        _occurrence(db_session, tmpl, scheduled=first, display=first + timedelta(days=1))

        from app.application.occurrence_generator import OccurrenceGenerator

        OccurrenceGenerator(db_session).generate_task_occurrences(ACCT)
        db_session.commit()

        month_after = _first_of_month(2)
        generated = db_session.query(TaskOccurrence).filter(
            TaskOccurrence.template_id == tmpl.template_id,
            TaskOccurrence.scheduled_date >= month_after,
            TaskOccurrence.scheduled_date < _first_of_month(3),
        ).all()
        assert [o.scheduled_date for o in generated] == [month_after]

    def test_the_freed_day_is_not_refilled(self, db_session):
        """Исходный день остаётся занятым — иначе перенос размножал бы задачу."""
        tmpl = _template(db_session)
        first = _first_of_month(1)
        occ = _occurrence(db_session, tmpl, scheduled=first, display=first + timedelta(days=1))

        from app.application.occurrence_generator import OccurrenceGenerator

        OccurrenceGenerator(db_session).generate_task_occurrences(ACCT)
        db_session.commit()

        on_first = db_session.query(TaskOccurrence).filter(
            TaskOccurrence.template_id == tmpl.template_id,
            TaskOccurrence.scheduled_date == first,
        ).all()
        assert len(on_first) == 1
        assert on_first[0].id == occ.id


class TestTheMoveIsVisibleEverywhere:
    def test_task_list_no_longer_holds_it_on_the_old_day(self, db_session):
        """Вкладка «Задачи» показывает вхождения со сроком не позже сегодня.

        Перенесённое на будущее вхождение из этой выборки обязано выпасть —
        иначе задача остаётся в сегодняшнем списке с ложной просрочкой.
        """
        from app.application.occurrence_dates import TASK_OCC_DATE

        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today, display=today + timedelta(days=7))

        rows = db_session.query(TaskOccurrence).filter(
            TaskOccurrence.account_id == ACCT,
            TaskOccurrence.status == "ACTIVE",
            TASK_OCC_DATE <= today,
        ).all()
        assert rows == []

    def test_task_list_picks_it_up_once_moved_into_the_past(self, db_session):
        from app.application.occurrence_dates import TASK_OCC_DATE

        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today + timedelta(days=7), display=today)

        rows = db_session.query(TaskOccurrence).filter(
            TaskOccurrence.account_id == ACCT,
            TaskOccurrence.status == "ACTIVE",
            TASK_OCC_DATE <= today,
        ).all()
        assert len(rows) == 1

    def test_dashboard_counts_it_on_the_new_day(self, db_session):
        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today + timedelta(days=5), display=today)

        from app.application.dashboard import DashboardService

        data = DashboardService(db_session).get_today_block(ACCT, today)
        titles = [i["title"] for i in data["active"]]
        assert "Убрать комнату" in titles

    def test_dashboard_drops_it_from_the_old_day(self, db_session):
        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today, display=today + timedelta(days=5))

        from app.application.dashboard import DashboardService

        data = DashboardService(db_session).get_today_block(ACCT, today)
        titles = [i["title"] for i in data["active"]] + [i["title"] for i in data["overdue"]]
        assert "Убрать комнату" not in titles

    def test_moving_a_late_instance_forward_clears_the_overdue_mark(self, db_session):
        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today - timedelta(days=3),
                    display=today + timedelta(days=3))

        from app.application.dashboard import DashboardService

        data = DashboardService(db_session).get_today_block(ACCT, today)
        assert "Убрать комнату" not in [i["title"] for i in data["overdue"]]

    def test_next_date_of_the_template_follows_the_move(self, db_session):
        """Страница «Повторяющиеся задачи» показывала старый ближайший срок."""
        from sqlalchemy import func
        from app.application.occurrence_dates import TASK_OCC_DATE

        today = today_local()
        tmpl = _template(db_session)
        _occurrence(db_session, tmpl, scheduled=today + timedelta(days=1),
                    display=today + timedelta(days=10))

        next_date = db_session.query(func.min(TASK_OCC_DATE)).filter(
            TaskOccurrence.template_id == tmpl.template_id,
            TaskOccurrence.status == "ACTIVE",
            TASK_OCC_DATE >= today,
        ).scalar()
        assert next_date == today + timedelta(days=10)


class TestChainedRecurrenceIsNotDerailed:
    def test_the_moved_day_stays_taken_for_the_next_link(self, db_session):
        """Цепочка ищет свободный день по scheduled_date.

        Если бы занятость считалась по перенесённой дате, следующее звено
        село бы на освободившийся день и упёрлось в уникальный индекс.
        """
        from app.application.chained_recurrence import _first_free_date

        tmpl = _template(db_session)
        first = _first_of_month(1)
        _occurrence(db_session, tmpl, scheduled=first, display=first + timedelta(days=1))

        free = _first_free_date(db_session, ACCT, tmpl.template_id, first)
        assert free == first + timedelta(days=1)
