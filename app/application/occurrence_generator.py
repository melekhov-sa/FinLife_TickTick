"""
Occurrence Generator - lazily generates occurrences for habits, task templates, operation templates.

Called when loading pages. Uses recurrence engine to compute dates,
then inserts missing occurrences into the DB (idempotent - checks before insert).

Генератор зовётся на каждой загрузке дашборда, поэтому правила и уже
существующие даты грузятся пачкой на весь тип (один IN-запрос), а не
по запросу на каждый шаблон: число запросов не растёт с числом дел.
"""
import logging
from collections import defaultdict
from datetime import date, timedelta
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.utils.clock import today_local

logger = logging.getLogger(__name__)

from app.domain.recurrence import rule_spec_from_db, generate_occurrence_dates
from app.infrastructure.db.models import (
    RecurrenceRuleModel,
    HabitModel, HabitOccurrence,
    TaskTemplateModel, TaskOccurrence,
    OperationTemplateModel, OperationOccurrence,
    CalendarEventModel, EventOccurrenceModel,
    EventDefaultReminderModel, EventReminderModel,
)


def _get_window() -> tuple[date, date]:
    """Generation window: [today-30, max(today+90, Dec 31 of current year)]."""
    today = today_local()
    window_start = today - timedelta(days=30)
    window_end = max(today + timedelta(days=90), date(today.year, 12, 31))
    return window_start, window_end


class OccurrenceGenerator:
    def __init__(self, db: Session):
        self.db = db

    # ── Пакетные выборки ──────────────────────────────────────────────────────

    def _rules_by_id(self, rule_ids) -> dict[int, RecurrenceRuleModel]:
        """Правила повторения для всех id одним запросом."""
        ids = {rid for rid in rule_ids if rid is not None}
        if not ids:
            return {}
        rows = self.db.query(RecurrenceRuleModel).filter(
            RecurrenceRuleModel.rule_id.in_(ids)
        ).all()
        return {r.rule_id: r for r in rows}

    def _existing_dates(self, owner_col, date_col, owner_ids, start: date, end: date,
                        *extra_filters) -> dict[int, set[date]]:
        """{owner_id: {даты}} уже созданных вхождений в окне — одним запросом.

        Окно берётся общее для типа. Даты конкретного шаблона лежат внутри
        него (у шаблона окно только уже: active_from/active_until), так что
        проверка «дата уже есть» даёт тот же ответ, что и поштучный запрос.
        """
        out: dict[int, set[date]] = defaultdict(set)
        if not owner_ids:
            return out
        rows = self.db.query(owner_col, date_col).filter(
            *extra_filters,
            owner_col.in_(owner_ids),
            date_col >= start,
            date_col <= end,
        ).all()
        for owner_id, d in rows:
            out[owner_id].add(d)
        return out

    # ── Генерация по типам ────────────────────────────────────────────────────

    def generate_habit_occurrences(self, account_id: int) -> int:
        """Generate missing habit occurrences. Returns count of new rows."""
        habits = self.db.query(HabitModel).filter(
            HabitModel.account_id == account_id,
            HabitModel.is_archived == False,
        ).all()
        if not habits:
            return 0

        window_start, window_end = _get_window()
        count = 0

        rules = self._rules_by_id(h.rule_id for h in habits)
        existing = self._existing_dates(
            HabitOccurrence.habit_id, HabitOccurrence.scheduled_date,
            [h.habit_id for h in habits], window_start, window_end,
            HabitOccurrence.account_id == account_id,
        )

        for habit in habits:
            rule = rules.get(habit.rule_id)
            if not rule:
                continue

            ws = max(window_start, habit.active_from)
            we = window_end
            if habit.active_until:
                we = min(we, habit.active_until)
            if ws > we:
                continue

            spec = rule_spec_from_db(rule)
            try:
                dates = generate_occurrence_dates(spec, ws, we)
            except ValueError:
                continue

            existing_dates = existing.get(habit.habit_id, set())

            for d in dates:
                if d in existing_dates:
                    continue
                occurrence = HabitOccurrence(
                    account_id=account_id,
                    habit_id=habit.habit_id,
                    scheduled_date=d,
                    status="ACTIVE",
                )
                try:
                    with self.db.begin_nested():  # SAVEPOINT
                        self.db.add(occurrence)
                        self.db.flush()
                    count += 1
                except IntegrityError:
                    pass  # race: another request already inserted this occurrence

        if count > 0:
            self.db.commit()
        return count

    def generate_task_occurrences(self, account_id: int) -> int:
        """Generate missing task template occurrences. Returns count of new rows."""
        templates = self.db.query(TaskTemplateModel).filter(
            TaskTemplateModel.account_id == account_id,
            TaskTemplateModel.is_archived == False,
        ).all()
        if not templates:
            return 0

        window_start, window_end = _get_window()
        count = 0

        rules = self._rules_by_id(t.rule_id for t in templates)
        existing = self._existing_dates(
            TaskOccurrence.template_id, TaskOccurrence.scheduled_date,
            [t.template_id for t in templates], window_start, window_end,
            TaskOccurrence.account_id == account_id,
        )

        for tmpl in templates:
            rule = rules.get(tmpl.rule_id)
            if not rule:
                continue
            # Цепочечные повторения вперёд не генерируются: следующее вхождение
            # создаётся при закрытии текущего — app/application/chained_recurrence.py
            if rule.anchor == "COMPLETION":
                continue

            ws = max(window_start, tmpl.active_from)
            we = window_end
            if tmpl.active_until:
                we = min(we, tmpl.active_until)
            if ws > we:
                continue

            spec = rule_spec_from_db(rule)
            try:
                dates = generate_occurrence_dates(spec, ws, we)
            except ValueError:
                continue

            existing_dates = existing.get(tmpl.template_id, set())

            for d in dates:
                if d in existing_dates:
                    continue
                occurrence = TaskOccurrence(
                    account_id=account_id,
                    template_id=tmpl.template_id,
                    scheduled_date=d,
                    status="ACTIVE",
                )
                try:
                    with self.db.begin_nested():  # SAVEPOINT
                        self.db.add(occurrence)
                        self.db.flush()
                    count += 1
                except IntegrityError:
                    pass  # race: another request already inserted this occurrence

        if count > 0:
            self.db.commit()
        return count

    def generate_operation_occurrences(self, account_id: int, until: date | None = None) -> int:
        """Generate missing operation template occurrences. Returns count of new rows.

        until — расширить окно генерации вперёд (напр. до конца просматриваемого
        диапазона бюджета), чтобы плановые операции будущих месяцев (годовые и т.п.)
        были видны в бюджете, а не только в пределах стандартного окна.
        """
        templates = self.db.query(OperationTemplateModel).filter(
            OperationTemplateModel.account_id == account_id,
            OperationTemplateModel.is_archived == False,
        ).all()
        if not templates:
            return 0

        window_start, window_end = _get_window()
        if until is not None and until > window_end:
            window_end = until
        count = 0

        rules = self._rules_by_id(t.rule_id for t in templates)
        # Намеренно по scheduled_date, а не по перенесённой дате:
        # это ключ «вхождение на такую-то дату правила уже есть».
        # Загляни генератор в display_date — и перенос операции из
        # марта в апрель заставил бы его создать новое мартовское
        # вхождение, то есть дубль вместо переноса.
        existing = self._existing_dates(
            OperationOccurrence.template_id, OperationOccurrence.scheduled_date,
            [t.template_id for t in templates], window_start, window_end,
            OperationOccurrence.account_id == account_id,
        )

        for tmpl in templates:
            rule = rules.get(tmpl.rule_id)
            if not rule:
                continue

            ws = max(window_start, tmpl.active_from)
            we = window_end
            if tmpl.active_until:
                we = min(we, tmpl.active_until)
            if ws > we:
                continue

            spec = rule_spec_from_db(rule)
            try:
                dates = generate_occurrence_dates(spec, ws, we)
            except ValueError:
                continue

            existing_dates = existing.get(tmpl.template_id, set())

            for d in dates:
                if d in existing_dates:
                    continue
                occurrence = OperationOccurrence(
                    account_id=account_id,
                    template_id=tmpl.template_id,
                    scheduled_date=d,
                    status="ACTIVE",
                )
                try:
                    with self.db.begin_nested():  # SAVEPOINT
                        self.db.add(occurrence)
                        self.db.flush()
                    count += 1
                except IntegrityError:
                    pass  # race: another request already inserted this occurrence

        if count > 0:
            self.db.commit()
        return count

    def generate_event_occurrences(self, account_id: int) -> int:
        """Generate missing event occurrences for repeating calendar events. Returns count of new rows."""
        events = self.db.query(CalendarEventModel).filter(
            CalendarEventModel.account_id == account_id,
            CalendarEventModel.is_active == True,
            CalendarEventModel.repeat_rule_id != None,
        ).all()
        if not events:
            return 0

        today = today_local()
        window_start = today
        window_end = today + timedelta(days=90)
        count = 0

        event_ids = [ev.event_id for ev in events]
        rules = self._rules_by_id(ev.repeat_rule_id for ev in events)
        # Existing dates with source='rule'
        existing = self._existing_dates(
            EventOccurrenceModel.event_id, EventOccurrenceModel.start_date,
            event_ids, window_start, window_end,
            EventOccurrenceModel.account_id == account_id,
            EventOccurrenceModel.source == "rule",
        )
        # Default reminders for all events at once
        default_reminders_by_event: dict[int, list[EventDefaultReminderModel]] = defaultdict(list)
        for dr in self.db.query(EventDefaultReminderModel).filter(
            EventDefaultReminderModel.event_id.in_(event_ids),
            EventDefaultReminderModel.is_enabled == True,
        ).all():
            default_reminders_by_event[dr.event_id].append(dr)

        for ev in events:
            rule = rules.get(ev.repeat_rule_id)
            if not rule:
                continue

            spec = rule_spec_from_db(rule)
            try:
                dates = generate_occurrence_dates(spec, window_start, window_end)
            except ValueError as e:
                logger.warning("Skipping event %s: invalid recurrence rule: %s", ev.event_id, e)
                continue

            existing_dates = existing.get(ev.event_id, set())
            default_reminders = default_reminders_by_event.get(ev.event_id, [])

            for d in dates:
                if d in existing_dates:
                    continue
                occ = EventOccurrenceModel(
                    account_id=account_id,
                    event_id=ev.event_id,
                    start_date=d,
                    start_time=ev.default_start_time,
                    end_time=ev.default_end_time,
                    is_cancelled=False,
                    source="rule",
                )
                try:
                    with self.db.begin_nested():  # SAVEPOINT
                        self.db.add(occ)
                        self.db.flush()  # get occ.id for reminders

                        # Copy default reminders
                        for dr in default_reminders:
                            self.db.add(EventReminderModel(
                                occurrence_id=occ.id,
                                channel=dr.channel,
                                mode=dr.mode,
                                offset_minutes=dr.offset_minutes,
                                fixed_time=dr.fixed_time,
                                is_enabled=dr.is_enabled,
                            ))
                    count += 1
                except IntegrityError:
                    pass  # race: another request already inserted this occurrence

        if count > 0:
            self.db.commit()
        return count

    def generate_all(self, account_id: int) -> dict[str, int]:
        """Generate all types of occurrences. Returns dict of counts."""
        return {
            "habits": self.generate_habit_occurrences(account_id),
            "tasks": self.generate_task_occurrences(account_id),
            "operations": self.generate_operation_occurrences(account_id),
            "events": self.generate_event_occurrences(account_id),
        }
