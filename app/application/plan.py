"""
Plan Timeline — aggregator view combining tasks, events, planned operations, habits.

Pure read-layer: no domain events, no projectors, no mutations.
"""
from datetime import date, time, timedelta
from decimal import Decimal
from collections import defaultdict
from typing import Any

from sqlalchemy import func, or_, and_
from sqlalchemy.orm import Session

from app.application.production_calendar import get_day_types
from app.application.holidays import get_holiday_ru
from app.infrastructure.db.models import (
    TaskModel, TaskTemplateModel, TaskOccurrence, RecurrenceRuleModel,
    HabitModel, HabitOccurrence,
    OperationTemplateModel, OperationOccurrence,
    CalendarEventModel, EventOccurrenceModel,
    WorkCategory, WishModel, ProjectModel,
    TaskReminderModel,
)
from app.application.occurrence_dates import OP_OCC_DATE, TASK_OCC_DATE
from app.application.prefetch import prefetch_into as _prefetch_into


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

from app.application.event_status import is_event_overdue as _event_is_overdue
from app.utils.clock import local_date_of, on_local_day

KIND_SORT = {"event": 1, "task": 2, "task_occ": 2, "planned_op": 3, "habit": 4, "wish": 5}
_TIME_MAX = time(23, 59, 59)

WEEKDAY_SHORT = {0: "Пн", 1: "Вт", 2: "Ср", 3: "Чт", 4: "Пт", 5: "Сб", 6: "Вс"}
MONTH_GEN = {
    1: "янв", 2: "фев", 3: "мар", 4: "апр", 5: "мая", 6: "июн",
    7: "июл", 8: "авг", 9: "сен", 10: "окт", 11: "ноя", 12: "дек",
}

OP_KIND_LABEL = {"INCOME": "Доход", "EXPENSE": "Расход"}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def build_plan_view(
    db: Session,
    account_id: int,
    today: date,
    tab: str = "active",
    range_days: int = 7,
    date_from: date | None = None,
) -> dict:
    """Build the complete Plan view model for template rendering."""

    date_from = date_from if date_from is not None else today
    date_to = date_from + timedelta(days=range_days - 1)

    # Pre-fetch work categories map
    wc_map = _load_wc_map(db, account_id)

    # IDs of projects the user wants to hide from plan/dashboard
    hidden_project_ids: set[int] = {
        p.id for p in db.query(ProjectModel.id).filter(
            ProjectModel.account_id == account_id,
            ProjectModel.hide_from_plan == True,  # noqa: E712
        ).all()
    }

    # Collect all items
    items: list[dict] = []

    items.extend(_query_oneoff_tasks(db, account_id, today, tab, date_from, date_to, wc_map, hidden_project_ids))
    items.extend(_query_task_occurrences(db, account_id, today, tab, date_from, date_to, wc_map))
    items.extend(_query_event_occurrences(db, account_id, today, tab, date_from, date_to, wc_map))
    items.extend(_query_operation_occurrences(db, account_id, today, tab, date_from, date_to, wc_map))
    items.extend(_query_habit_occurrences(db, account_id, today, tab, wc_map))
    items.extend(_query_wishes(db, account_id, today, tab, date_from, date_to))

    # Summary (always computed from "active" perspective)
    summary = _compute_summary(db, account_id, today, wc_map)

    # Today progress
    today_progress = _compute_today_progress(items, today)

    # Group by date
    day_types = get_day_types(date_from, date_to)
    day_groups = _group_by_date(items, today, day_types)

    # Completed today (shown on active tab as a motivation section)
    done_today = _query_done_today(db, account_id, today, wc_map)

    return {
        "tab": tab,
        "range_days": range_days,
        "today": today,
        "summary": summary,
        "today_progress": today_progress,
        "day_groups": day_groups,
        "done_today": done_today,
    }


# ---------------------------------------------------------------------------
# Work categories helper
# ---------------------------------------------------------------------------

def _load_wc_map(db: Session, account_id: int) -> dict[int, Any]:
    wcs = db.query(WorkCategory).filter(WorkCategory.account_id == account_id).all()
    return {wc.category_id: wc for wc in wcs}


def _wc_emoji(wc_map: dict, cat_id: int | None) -> str | None:
    if cat_id and cat_id in wc_map:
        return wc_map[cat_id].emoji
    return None


def _wc_title(wc_map: dict, cat_id: int | None) -> str | None:
    if cat_id and cat_id in wc_map:
        return wc_map[cat_id].title
    return None


# ---------------------------------------------------------------------------
# Query: One-off tasks
# ---------------------------------------------------------------------------

def _query_oneoff_tasks(
    db: Session, account_id: int, today: date,
    tab: str, date_from: date, date_to: date,
    wc_map: dict,
    hidden_project_ids: set[int] | None = None,
) -> list[dict]:
    items: list[dict] = []

    def _exclude_hidden(q):
        if hidden_project_ids:
            q = q.filter(
                (TaskModel.project_id == None) |  # noqa: E711
                (~TaskModel.project_id.in_(hidden_project_ids))
            )
        return q

    if tab == "active":
        # In-range: due_date between date_from and date_to (tasks without due_date excluded)
        rows = _exclude_hidden(db.query(TaskModel).filter(
            TaskModel.account_id == account_id,
            TaskModel.status == "ACTIVE",
            TaskModel.due_date >= date_from,
            TaskModel.due_date <= date_to,
        )).all()

        # Overdue: due_date < today
        overdue = _exclude_hidden(db.query(TaskModel).filter(
            TaskModel.account_id == account_id,
            TaskModel.status == "ACTIVE",
            TaskModel.due_date != None,  # noqa: E711
            TaskModel.due_date < today,
        )).all()

        # Напоминания одним запросом (для локальных уведомлений в нативке)
        all_ids = [t.task_id for t in rows] + [t.task_id for t in overdue]
        rems_map: dict[int, list] = {}
        if all_ids:
            for r in db.query(TaskReminderModel).filter(TaskReminderModel.task_id.in_(all_ids)).all():
                rems_map.setdefault(r.task_id, []).append(r)

        for t in rows:
            items.append(_task_to_item(t, today, wc_map, rems_map.get(t.task_id)))
        for t in overdue:
            items.append(_task_to_item(t, today, wc_map, rems_map.get(t.task_id)))

    elif tab == "done":
        rows = _exclude_hidden(db.query(TaskModel).filter(
            TaskModel.account_id == account_id,
            TaskModel.status == "DONE",
        )).all()
        # Filter by completed_at date if available, else show all
        for t in rows:
            cdate = local_date_of(t.completed_at)
            if cdate and date_from <= cdate <= date_to:
                items.append(_task_to_item(t, today, wc_map))
            elif not cdate:
                items.append(_task_to_item(t, today, wc_map))

    elif tab == "archive":
        rows = _exclude_hidden(db.query(TaskModel).filter(
            TaskModel.account_id == account_id,
            TaskModel.status == "ARCHIVED",
        )).all()
        for t in rows:
            items.append(_task_to_item(t, today, wc_map))

    return items


def _task_reminder_times(t: TaskModel, reminders: list) -> list[str]:
    """Времена срабатывания напоминаний (HH:MM) — как в dashboard."""
    if not reminders or not t.due_date:
        return []
    from datetime import datetime, timedelta
    base_dt = datetime.combine(t.due_date, t.due_time) if t.due_time else None
    times: list[tuple] = []
    for r in reminders:
        kind = getattr(r, "reminder_kind", "OFFSET")
        if kind == "FIXED_TIME" and getattr(r, "fixed_time", None) is not None:
            dt = datetime.combine(t.due_date, r.fixed_time)
            times.append((dt, r.fixed_time.strftime("%H:%M")))
        elif kind == "OFFSET" and base_dt and r.offset_minutes is not None:
            dt = base_dt + timedelta(minutes=r.offset_minutes)
            times.append((dt, dt.strftime("%H:%M")))
    times.sort(key=lambda x: x[0])
    return [label for _, label in times]


def _task_to_item(t: TaskModel, today: date, wc_map: dict, reminders: list | None = None) -> dict:
    d = t.due_date or today
    is_overdue = t.status == "ACTIVE" and t.due_date is not None and t.due_date < today
    task_time = None
    if t.due_time:
        task_time = t.due_time.strftime("%H:%M") if hasattr(t.due_time, "strftime") else str(t.due_time)[:5]
    return {
        "kind": "task",
        "id": t.task_id,
        "title": t.title,
        "date": d,
        "time": task_time,
        "is_done": t.status == "DONE",
        "is_overdue": is_overdue,
        "status": t.status,
        "category_emoji": _wc_emoji(wc_map, t.category_id),
        "category_title": _wc_title(wc_map, t.category_id),
        "manual_order": t.manual_order,
        "meta": {"task_id": t.task_id, "category_id": t.category_id, "reminders": _task_reminder_times(t, reminders or [])},
    }


# ---------------------------------------------------------------------------
# Query: Task occurrences (recurring)
# ---------------------------------------------------------------------------

def _query_task_occurrences(
    db: Session, account_id: int, today: date,
    tab: str, date_from: date, date_to: date,
    wc_map: dict,
) -> list[dict]:
    items: list[dict] = []
    tmpl_cache: dict[int, TaskTemplateModel] = {}

    def _get_tmpl(template_id: int) -> TaskTemplateModel | None:
        if template_id not in tmpl_cache:
            tmpl_cache[template_id] = db.query(TaskTemplateModel).filter(
                TaskTemplateModel.template_id == template_id
            ).first()
        return tmpl_cache[template_id]

    anchor_cache: dict[int, str] = {}

    def _get_anchor(tmpl: TaskTemplateModel | None) -> str:
        """SCHEDULE или COMPLETION — фронту нужно, чтобы убрать «Пропустить»."""
        if tmpl is None:
            return "SCHEDULE"
        if tmpl.rule_id not in anchor_cache:
            row = db.query(RecurrenceRuleModel.anchor).filter(
                RecurrenceRuleModel.rule_id == tmpl.rule_id
            ).first()
            anchor_cache[tmpl.rule_id] = row.anchor if row else "SCHEDULE"
        return anchor_cache[tmpl.rule_id]

    def _prefetch(occs: list) -> None:
        """Шаблоны и якоря правил для всей пачки — запрос на тип, а не на дело."""
        _prefetch_into(db, tmpl_cache, TaskTemplateModel, TaskTemplateModel.template_id,
                       (o.template_id for o in occs))
        rule_ids = {
            t.rule_id for t in (tmpl_cache.get(o.template_id) for o in occs)
            if t is not None and t.rule_id not in anchor_cache
        }
        if rule_ids:
            for rid, anchor in db.query(RecurrenceRuleModel.rule_id, RecurrenceRuleModel.anchor).filter(
                RecurrenceRuleModel.rule_id.in_(rule_ids)
            ).all():
                anchor_cache[rid] = anchor
            for rid in rule_ids:
                anchor_cache.setdefault(rid, "SCHEDULE")

    _task_eff = TASK_OCC_DATE

    if tab == "active":
        # In-range (use effective display date)
        rows = db.query(TaskOccurrence).filter(
            TaskOccurrence.account_id == account_id,
            TaskOccurrence.status == "ACTIVE",
            _task_eff >= date_from,
            _task_eff <= date_to,
        ).all()
        _prefetch(rows)
        for occ in rows:
            tmpl = _get_tmpl(occ.template_id)
            if tmpl and not tmpl.is_archived:
                items.append(_task_occ_to_item(occ, tmpl, today, wc_map, _get_anchor(tmpl)))

        # Overdue (effective date is in the past)
        overdue = db.query(TaskOccurrence).filter(
            TaskOccurrence.account_id == account_id,
            TaskOccurrence.status == "ACTIVE",
            _task_eff < today,
        ).all()
        _prefetch(overdue)
        for occ in overdue:
            tmpl = _get_tmpl(occ.template_id)
            if tmpl and not tmpl.is_archived:
                items.append(_task_occ_to_item(occ, tmpl, today, wc_map, _get_anchor(tmpl)))

    elif tab == "done":
        rows = db.query(TaskOccurrence).filter(
            TaskOccurrence.account_id == account_id,
            TaskOccurrence.status == "DONE",
            _task_eff >= date_from,
            _task_eff <= date_to,
        ).all()
        _prefetch(rows)
        for occ in rows:
            tmpl = _get_tmpl(occ.template_id)
            if tmpl:
                items.append(_task_occ_to_item(occ, tmpl, today, wc_map, _get_anchor(tmpl)))

    elif tab == "archive":
        # All occurrences from archived templates
        rows = db.query(TaskOccurrence).filter(
            TaskOccurrence.account_id == account_id,
        ).all()
        _prefetch(rows)
        for occ in rows:
            tmpl = _get_tmpl(occ.template_id)
            if tmpl and tmpl.is_archived:
                items.append(_task_occ_to_item(occ, tmpl, today, wc_map, _get_anchor(tmpl)))

    return items


def _task_occ_to_item(occ: TaskOccurrence, tmpl: TaskTemplateModel, today: date,
                      wc_map: dict, anchor: str = "SCHEDULE") -> dict:
    effective_date = occ.display_date or occ.scheduled_date
    is_overdue = occ.status == "ACTIVE" and effective_date < today
    return {
        "kind": "task_occ",
        "id": occ.id,
        "title": tmpl.title,
        "date": effective_date,
        "time": None,
        "is_done": occ.status == "DONE",
        "is_overdue": is_overdue,
        "status": occ.status,
        "category_emoji": _wc_emoji(wc_map, tmpl.category_id),
        "category_title": _wc_title(wc_map, tmpl.category_id),
        "meta": {
            "occurrence_id": occ.id,
            "template_id": occ.template_id,
            # Цепочечную задачу нельзя пропускать: пропуск оборвал бы
            # цепочку молча, активных вхождений не осталось бы вовсе.
            "is_chained": anchor == "COMPLETION",
        },
    }


# ---------------------------------------------------------------------------
# Query: Event occurrences
# ---------------------------------------------------------------------------

def _query_event_occurrences(
    db: Session, account_id: int, today: date,
    tab: str, date_from: date, date_to: date,
    wc_map: dict,
) -> list[dict]:
    items: list[dict] = []
    ev_cache: dict[int, CalendarEventModel] = {}

    def _get_ev(event_id: int) -> CalendarEventModel | None:
        if event_id not in ev_cache:
            ev_cache[event_id] = db.query(CalendarEventModel).filter(
                CalendarEventModel.event_id == event_id
            ).first()
        return ev_cache[event_id]

    def _prefetch(occs: list) -> None:
        _prefetch_into(db, ev_cache, CalendarEventModel, CalendarEventModel.event_id,
                       (o.event_id for o in occs))

    if tab == "active":
        rows = db.query(EventOccurrenceModel).filter(
            EventOccurrenceModel.account_id == account_id,
            EventOccurrenceModel.is_cancelled == False,  # noqa: E712
            or_(
                and_(
                    EventOccurrenceModel.start_date >= date_from,
                    EventOccurrenceModel.start_date <= date_to,
                ),
                and_(
                    EventOccurrenceModel.start_date <= date_to,
                    EventOccurrenceModel.end_date != None,  # noqa: E711
                    EventOccurrenceModel.end_date >= date_from,
                ),
            ),
        ).all()
        _prefetch(rows)
        for occ in rows:
            ev = _get_ev(occ.event_id)
            if ev and ev.is_active:
                items.append(_event_occ_to_item(occ, ev, wc_map, today))

        # Непройденные события с ручным закрытием тянем из прошлого, как
        # задачи. Без этого событие просто исчезало, когда его дата уходила
        # за левую границу диапазона: выполненным оно не становилось, но и
        # напомнить о себе больше не могло.
        stale = db.query(EventOccurrenceModel).filter(
            EventOccurrenceModel.account_id == account_id,
            EventOccurrenceModel.is_cancelled == False,  # noqa: E712
            EventOccurrenceModel.is_completed == False,  # noqa: E712
            EventOccurrenceModel.start_date < date_from,
        ).all()
        _prefetch(stale)
        for occ in stale:
            ev = _get_ev(occ.event_id)
            if ev and ev.is_active and _event_is_overdue(occ, ev, today):
                items.append(_event_occ_to_item(occ, ev, wc_map, today))

    elif tab == "done":
        # Past events = "done"
        rows = db.query(EventOccurrenceModel).filter(
            EventOccurrenceModel.account_id == account_id,
            EventOccurrenceModel.is_cancelled == False,  # noqa: E712
            EventOccurrenceModel.start_date < today,
            or_(
                EventOccurrenceModel.end_date == None,  # noqa: E711
                EventOccurrenceModel.end_date < today,
            ),
        ).all()
        _prefetch(rows)
        for occ in rows:
            ev = _get_ev(occ.event_id)
            if not ev or not ev.is_active:
                continue
            # Прошедшее событие с ручным закрытием, которое не отметили,
            # выполненным не считается — его место в просрочке.
            if _event_is_overdue(occ, ev, today):
                continue
            items.append(_event_occ_to_item(occ, ev, wc_map, today))

    elif tab == "archive":
        rows = db.query(EventOccurrenceModel).filter(
            EventOccurrenceModel.account_id == account_id,
        ).all()
        _prefetch(rows)
        for occ in rows:
            ev = _get_ev(occ.event_id)
            if ev and not ev.is_active:
                items.append(_event_occ_to_item(occ, ev, wc_map, today))

    return items


_JUBILEE_AGES = {30, 40, 50, 60, 70, 75, 80, 90, 100}


def _event_occ_to_item(
    occ: EventOccurrenceModel, ev: CalendarEventModel, wc_map: dict, today: date | None = None
) -> dict:
    person_age: int | None = None
    is_jubilee = False
    if ev.birth_year and occ.start_date:
        person_age = occ.start_date.year - ev.birth_year
        is_jubilee = person_age in _JUBILEE_AGES

    wc = wc_map.get(ev.category_id) if ev.category_id else None

    return {
        "kind": "event",
        "id": occ.id,
        "title": ev.title,
        "date": occ.start_date,
        "time": occ.start_time,
        "is_done": occ.is_completed,
        "is_overdue": _event_is_overdue(occ, ev, today) if today else False,
        "status": "CANCELLED" if occ.is_cancelled else "ACTIVE",
        "category_emoji": wc.emoji if wc else None,
        "category_title": wc.title if wc else None,
        "meta": {
            "occurrence_id": occ.id,
            "event_id": occ.event_id,
            "start_time": occ.start_time,
            "end_date": occ.end_date,
            "end_time": occ.end_time,
            "person_age": person_age,
            "is_jubilee": is_jubilee,
            "category_slug": wc.slug if wc else None,
            "completion_mode": ev.completion_mode,
            # Ниже — чтобы «План» открывал полную карточку события, а не
            # урезанную: без них пришлось бы догружать событие вторым
            # запросом или держать для этого отдельный раздел.
            "description": ev.description,
            "category_id": ev.category_id,
            "birth_year": ev.birth_year,
        },
    }


# ---------------------------------------------------------------------------
# Query: Operation occurrences (planned financial operations)
# ---------------------------------------------------------------------------

def _query_operation_occurrences(
    db: Session, account_id: int, today: date,
    tab: str, date_from: date, date_to: date,
    wc_map: dict,
) -> list[dict]:
    items: list[dict] = []
    tmpl_cache: dict[int, OperationTemplateModel] = {}

    def _get_tmpl(template_id: int) -> OperationTemplateModel | None:
        if template_id not in tmpl_cache:
            tmpl_cache[template_id] = db.query(OperationTemplateModel).filter(
                OperationTemplateModel.template_id == template_id
            ).first()
        return tmpl_cache[template_id]

    def _prefetch(occs: list) -> None:
        _prefetch_into(db, tmpl_cache, OperationTemplateModel, OperationTemplateModel.template_id,
                       (o.template_id for o in occs))

    _op_eff = OP_OCC_DATE

    if tab == "active":
        # In-range (use effective display date)
        rows = db.query(OperationOccurrence).filter(
            OperationOccurrence.account_id == account_id,
            OperationOccurrence.status == "ACTIVE",
            _op_eff >= date_from,
            _op_eff <= date_to,
        ).all()
        _prefetch(rows)
        for occ in rows:
            tmpl = _get_tmpl(occ.template_id)
            if tmpl and not tmpl.is_archived:
                items.append(_op_occ_to_item(occ, tmpl, today, wc_map))

        # Overdue (effective date is in the past)
        overdue = db.query(OperationOccurrence).filter(
            OperationOccurrence.account_id == account_id,
            OperationOccurrence.status == "ACTIVE",
            _op_eff < today,
        ).all()
        _prefetch(overdue)
        for occ in overdue:
            tmpl = _get_tmpl(occ.template_id)
            if tmpl and not tmpl.is_archived:
                items.append(_op_occ_to_item(occ, tmpl, today, wc_map))

    elif tab == "done":
        rows = db.query(OperationOccurrence).filter(
            OperationOccurrence.account_id == account_id,
            OperationOccurrence.status == "DONE",
            _op_eff >= date_from,
            _op_eff <= date_to,
        ).all()
        _prefetch(rows)
        for occ in rows:
            tmpl = _get_tmpl(occ.template_id)
            if tmpl:
                items.append(_op_occ_to_item(occ, tmpl, today, wc_map))

    elif tab == "archive":
        rows = db.query(OperationOccurrence).filter(
            OperationOccurrence.account_id == account_id,
        ).all()
        _prefetch(rows)
        for occ in rows:
            tmpl = _get_tmpl(occ.template_id)
            if tmpl and tmpl.is_archived:
                items.append(_op_occ_to_item(occ, tmpl, today, wc_map))

    return items


def _op_occ_to_item(occ: OperationOccurrence, tmpl: OperationTemplateModel, today: date, wc_map: dict) -> dict:
    effective_date = occ.display_date or occ.scheduled_date
    is_overdue = occ.status == "ACTIVE" and effective_date < today
    return {
        "kind": "planned_op",
        "id": occ.id,
        "title": tmpl.title,
        "date": effective_date,
        "time": None,
        "is_done": occ.status == "DONE",
        "is_overdue": is_overdue,
        "status": occ.status,
        "category_emoji": _wc_emoji(wc_map, tmpl.work_category_id),
        "category_title": _wc_title(wc_map, tmpl.work_category_id),
        "meta": {
            "occurrence_id": occ.id,
            "template_id": occ.template_id,
            "op_kind": tmpl.kind,
            "op_kind_label": OP_KIND_LABEL.get(tmpl.kind, tmpl.kind),
            "amount": tmpl.amount,
            "amount_formatted": "{:,.2f}".format(tmpl.amount).replace(",", " ") if tmpl.amount is not None else None,
            "wallet_id": tmpl.wallet_id,
            "destination_wallet_id": tmpl.destination_wallet_id,
            "category_id": tmpl.category_id,
        },
    }


# ---------------------------------------------------------------------------
# Query: Habit occurrences (today only)
# ---------------------------------------------------------------------------

def _query_habit_occurrences(
    db: Session, account_id: int, today: date,
    tab: str, wc_map: dict,
) -> list[dict]:
    items: list[dict] = []
    habit_cache: dict[int, HabitModel] = {}

    def _get_habit(habit_id: int) -> HabitModel | None:
        if habit_id not in habit_cache:
            habit_cache[habit_id] = db.query(HabitModel).filter(
                HabitModel.habit_id == habit_id
            ).first()
        return habit_cache[habit_id]

    def _prefetch(occs: list) -> None:
        _prefetch_into(db, habit_cache, HabitModel, HabitModel.habit_id,
                       (o.habit_id for o in occs))

    if tab == "active":
        rows = db.query(HabitOccurrence).filter(
            HabitOccurrence.account_id == account_id,
            HabitOccurrence.scheduled_date == today,
            HabitOccurrence.status == "ACTIVE",
        ).all()
        _prefetch(rows)
        for occ in rows:
            habit = _get_habit(occ.habit_id)
            if habit and not habit.is_archived:
                items.append(_habit_occ_to_item(occ, habit, wc_map))

    elif tab == "done":
        rows = db.query(HabitOccurrence).filter(
            HabitOccurrence.account_id == account_id,
            HabitOccurrence.scheduled_date == today,
            HabitOccurrence.status == "DONE",
        ).all()
        _prefetch(rows)
        for occ in rows:
            habit = _get_habit(occ.habit_id)
            if habit and not habit.is_archived:
                items.append(_habit_occ_to_item(occ, habit, wc_map))

    elif tab == "archive":
        rows = db.query(HabitOccurrence).filter(
            HabitOccurrence.account_id == account_id,
            HabitOccurrence.scheduled_date == today,
        ).all()
        _prefetch(rows)
        for occ in rows:
            habit = _get_habit(occ.habit_id)
            if habit and habit.is_archived:
                items.append(_habit_occ_to_item(occ, habit, wc_map))

    return items


def _habit_occ_to_item(occ: HabitOccurrence, habit: HabitModel, wc_map: dict) -> dict:
    return {
        "kind": "habit",
        "id": occ.id,
        "title": habit.title,
        "date": occ.scheduled_date,
        "time": None,
        "is_done": occ.status == "DONE",
        "is_overdue": False,  # habits are never overdue
        "status": occ.status,
        "category_emoji": _wc_emoji(wc_map, habit.category_id),
        "category_title": _wc_title(wc_map, habit.category_id),
        "meta": {
            "occurrence_id": occ.id,
            "habit_id": occ.habit_id,
            "level": habit.level,
            "current_streak": habit.current_streak,
            "habit_type": habit.habit_type or "binary",
            "target_count": habit.target_count,
            "unit_label": habit.unit_label,
            "completion_count": occ.completion_count,
        },
    }


# ---------------------------------------------------------------------------
# Completed today — for motivation section on active tab
# ---------------------------------------------------------------------------

def _query_done_today(db: Session, account_id: int, today: date, wc_map: dict) -> list[dict]:
    """Fetch all items completed today with is_early flag."""
    items: list[dict] = []

    # One-off tasks completed today
    for t in db.query(TaskModel).filter(
        TaskModel.account_id == account_id,
        TaskModel.status == "DONE",
        on_local_day(TaskModel.completed_at, today),
    ).all():
        item = _task_to_item(t, today, wc_map)
        item["is_early"] = bool(
            t.completed_at and t.due_date and local_date_of(t.completed_at) < t.due_date
        )
        items.append(item)

    # Recurring task occurrences completed today
    tmpl_cache: dict[int, TaskTemplateModel] = {}
    task_occs = db.query(TaskOccurrence).filter(
        TaskOccurrence.account_id == account_id,
        TaskOccurrence.status == "DONE",
        on_local_day(TaskOccurrence.completed_at, today),
    ).all()
    _prefetch_into(db, tmpl_cache, TaskTemplateModel, TaskTemplateModel.template_id,
                   (o.template_id for o in task_occs))
    for occ in task_occs:
        if occ.template_id not in tmpl_cache:
            tmpl_cache[occ.template_id] = db.query(TaskTemplateModel).filter(
                TaskTemplateModel.template_id == occ.template_id
            ).first()
        tmpl = tmpl_cache[occ.template_id]
        if tmpl and not tmpl.is_archived:
            item = _task_occ_to_item(occ, tmpl, today, wc_map)
            item["is_early"] = bool(
                occ.completed_at and local_date_of(occ.completed_at) < occ.scheduled_date
            )
            items.append(item)

    # Habit occurrences completed today
    habit_cache: dict[int, HabitModel] = {}
    habit_occs = db.query(HabitOccurrence).filter(
        HabitOccurrence.account_id == account_id,
        HabitOccurrence.scheduled_date == today,
        HabitOccurrence.status == "DONE",
    ).all()
    _prefetch_into(db, habit_cache, HabitModel, HabitModel.habit_id,
                   (o.habit_id for o in habit_occs))
    for occ in habit_occs:
        if occ.habit_id not in habit_cache:
            habit_cache[occ.habit_id] = db.query(HabitModel).filter(
                HabitModel.habit_id == occ.habit_id
            ).first()
        habit = habit_cache[occ.habit_id]
        if habit and not habit.is_archived:
            item = _habit_occ_to_item(occ, habit, wc_map)
            item["is_early"] = False
            items.append(item)

    # Planned operations completed today
    op_tmpl_cache: dict[int, OperationTemplateModel] = {}
    op_occs = db.query(OperationOccurrence).filter(
        OperationOccurrence.account_id == account_id,
        OperationOccurrence.status == "DONE",
        on_local_day(OperationOccurrence.completed_at, today),
    ).all()
    _prefetch_into(db, op_tmpl_cache, OperationTemplateModel, OperationTemplateModel.template_id,
                   (o.template_id for o in op_occs))
    for occ in op_occs:
        if occ.template_id not in op_tmpl_cache:
            op_tmpl_cache[occ.template_id] = db.query(OperationTemplateModel).filter(
                OperationTemplateModel.template_id == occ.template_id
            ).first()
        tmpl = op_tmpl_cache[occ.template_id]
        if tmpl:
            item = _op_occ_to_item(occ, tmpl, today, wc_map)
            item["is_early"] = False
            items.append(item)

    # Sort: early items first, then by title
    items.sort(key=lambda x: (not x["is_early"], x["title"]))
    return items


# ---------------------------------------------------------------------------
# Summary (KPI cards) — always from "active" perspective
# ---------------------------------------------------------------------------

def _not_archived(db: Session, id_col, archived_col, ids) -> set:
    """Какие из ids (шаблонов или привычек) не в архиве — одним запросом.

    Раньше счётчики Плана спрашивали базу про каждое дело отдельно, и
    стоимость открытия Плана росла с числом дел. Проверка та же, что была
    («есть и не в архиве»), только пачкой.
    """
    ids = {i for i in ids if i is not None}
    if not ids:
        return set()
    rows = db.query(id_col, archived_col).filter(id_col.in_(ids)).all()
    return {rid for rid, archived in rows if not archived}


def _compute_summary(db: Session, account_id: int, today: date, wc_map: dict) -> dict:
    week_end = today + timedelta(days=6)

    # --- today_count: active items for today ---
    tc = 0
    # one-off tasks: active, due_date == today
    tc += db.query(func.count(TaskModel.task_id)).filter(
        TaskModel.account_id == account_id,
        TaskModel.status == "ACTIVE",
        TaskModel.due_date == today,
    ).scalar() or 0
    # Счётчики считают по эффективной дате — той же, по которой строится
    # список. Иначе перенесённое вхождение попадёт в одно, но не в другое.
    _occ_eff = TASK_OCC_DATE

    # task occurrences for today, active, non-archived template
    task_occ_today = db.query(TaskOccurrence).filter(
        TaskOccurrence.account_id == account_id,
        TaskOccurrence.status == "ACTIVE",
        _occ_eff == today,
    ).all()
    live = _not_archived(db, TaskTemplateModel.template_id, TaskTemplateModel.is_archived, (o.template_id for o in task_occ_today))
    tc += sum(1 for o in task_occ_today if o.template_id in live)
    # events for today
    tc += db.query(func.count(EventOccurrenceModel.id)).filter(
        EventOccurrenceModel.account_id == account_id,
        EventOccurrenceModel.is_cancelled == False,  # noqa: E712
        or_(
            EventOccurrenceModel.start_date == today,
            and_(
                EventOccurrenceModel.start_date <= today,
                EventOccurrenceModel.end_date != None,  # noqa: E711
                EventOccurrenceModel.end_date >= today,
            ),
        ),
    ).scalar() or 0
    # operations for today, active, non-archived
    op_occ_today = db.query(OperationOccurrence).filter(
        OperationOccurrence.account_id == account_id,
        OperationOccurrence.status == "ACTIVE",
        OP_OCC_DATE == today,
    ).all()
    live = _not_archived(db, OperationTemplateModel.template_id, OperationTemplateModel.is_archived, (o.template_id for o in op_occ_today))
    tc += sum(1 for o in op_occ_today if o.template_id in live)
    # habits for today
    habit_occ_today = db.query(HabitOccurrence).filter(
        HabitOccurrence.account_id == account_id,
        HabitOccurrence.scheduled_date == today,
        HabitOccurrence.status == "ACTIVE",
    ).all()
    live_habits = _not_archived(db, HabitModel.habit_id, HabitModel.is_archived, (o.habit_id for o in habit_occ_today))
    habits_today_live = sum(1 for o in habit_occ_today if o.habit_id in live_habits)
    tc += habits_today_live

    # --- week_count: active items in 7-day window ---
    wc = 0
    wc += db.query(func.count(TaskModel.task_id)).filter(
        TaskModel.account_id == account_id,
        TaskModel.status == "ACTIVE",
        TaskModel.due_date >= today,
        TaskModel.due_date <= week_end,
    ).scalar() or 0
    task_occ_week = db.query(TaskOccurrence).filter(
        TaskOccurrence.account_id == account_id,
        TaskOccurrence.status == "ACTIVE",
        _occ_eff >= today,
        _occ_eff <= week_end,
    ).all()
    live = _not_archived(db, TaskTemplateModel.template_id, TaskTemplateModel.is_archived, (o.template_id for o in task_occ_week))
    wc += sum(1 for o in task_occ_week if o.template_id in live)
    wc += db.query(func.count(EventOccurrenceModel.id)).filter(
        EventOccurrenceModel.account_id == account_id,
        EventOccurrenceModel.is_cancelled == False,  # noqa: E712
        or_(
            and_(EventOccurrenceModel.start_date >= today, EventOccurrenceModel.start_date <= week_end),
            and_(
                EventOccurrenceModel.start_date <= week_end,
                EventOccurrenceModel.end_date != None,  # noqa: E711
                EventOccurrenceModel.end_date >= today,
            ),
        ),
    ).scalar() or 0
    op_occ_week = db.query(OperationOccurrence).filter(
        OperationOccurrence.account_id == account_id,
        OperationOccurrence.status == "ACTIVE",
        OP_OCC_DATE >= today,
        OP_OCC_DATE <= week_end,
    ).all()
    live = _not_archived(db, OperationTemplateModel.template_id, OperationTemplateModel.is_archived, (o.template_id for o in op_occ_week))
    wc += sum(1 for o in op_occ_week if o.template_id in live)
    # Habits for today are part of week count
    wc += habits_today_live

    # --- overdue_count: tasks + planned_ops + ручные события ---
    oc = 0
    oc += db.query(func.count(TaskModel.task_id)).filter(
        TaskModel.account_id == account_id,
        TaskModel.status == "ACTIVE",
        TaskModel.due_date != None,  # noqa: E711
        TaskModel.due_date < today,
    ).scalar() or 0
    overdue_task_occs = db.query(TaskOccurrence).filter(
        TaskOccurrence.account_id == account_id,
        TaskOccurrence.status == "ACTIVE",
        _occ_eff < today,
    ).all()
    live = _not_archived(db, TaskTemplateModel.template_id, TaskTemplateModel.is_archived, (o.template_id for o in overdue_task_occs))
    oc += sum(1 for o in overdue_task_occs if o.template_id in live)
    overdue_op_occs = db.query(OperationOccurrence).filter(
        OperationOccurrence.account_id == account_id,
        OperationOccurrence.status == "ACTIVE",
        OP_OCC_DATE < today,
    ).all()
    live = _not_archived(db, OperationTemplateModel.template_id, OperationTemplateModel.is_archived, (o.template_id for o in overdue_op_occs))
    oc += sum(1 for o in overdue_op_occs if o.template_id in live)
    # События с ручным закрытием теперь тоже висят в просрочке, пока их не
    # отметят, — значит и считать их надо, иначе счётчик разойдётся со списком.
    stale_events = db.query(EventOccurrenceModel).filter(
        EventOccurrenceModel.account_id == account_id,
        EventOccurrenceModel.is_cancelled == False,  # noqa: E712
        EventOccurrenceModel.is_completed == False,  # noqa: E712
        EventOccurrenceModel.start_date < today,
    ).all()
    stale_ev_ids = {o.event_id for o in stale_events}
    stale_ev_map = {
        e.event_id: e
        for e in db.query(CalendarEventModel).filter(
            CalendarEventModel.event_id.in_(stale_ev_ids)
        ).all()
    } if stale_ev_ids else {}
    for occ in stale_events:
        ev = stale_ev_map.get(occ.event_id)
        if ev and ev.is_active and _event_is_overdue(occ, ev, today):
            oc += 1

    # --- done_today_count ---
    dc = 0
    dc += db.query(func.count(TaskModel.task_id)).filter(
        TaskModel.account_id == account_id,
        TaskModel.status == "DONE",
        on_local_day(TaskModel.completed_at, today),
    ).scalar() or 0
    dc += db.query(func.count(TaskOccurrence.id)).filter(
        TaskOccurrence.account_id == account_id,
        TaskOccurrence.status == "DONE",
        TASK_OCC_DATE == today,
    ).scalar() or 0
    dc += db.query(func.count(HabitOccurrence.id)).filter(
        HabitOccurrence.account_id == account_id,
        HabitOccurrence.status == "DONE",
        HabitOccurrence.scheduled_date == today,
    ).scalar() or 0
    dc += db.query(func.count(OperationOccurrence.id)).filter(
        OperationOccurrence.account_id == account_id,
        OperationOccurrence.status == "DONE",
        OP_OCC_DATE == today,
    ).scalar() or 0

    return {
        "today_count": tc,
        "week_count": wc,
        "overdue_count": oc,
        "done_today_count": dc,
    }


# ---------------------------------------------------------------------------
# Today progress
# ---------------------------------------------------------------------------

def _compute_today_progress(items: list[dict], today: date) -> dict:
    today_items = [it for it in items if it["date"] == today]
    total = len(today_items)
    done = sum(1 for it in today_items if it["is_done"])
    return {"total": total, "done": done, "left": total - done}


# ---------------------------------------------------------------------------
# Group by date
# ---------------------------------------------------------------------------

def _date_label(d: date, today: date) -> str:
    if d == today:
        return "Сегодня"
    if d == today + timedelta(days=1):
        return "Завтра"
    if d == today - timedelta(days=1):
        return "Вчера"
    return f"{WEEKDAY_SHORT[d.weekday()]}, {d.day:02d}.{d.month:02d}"


def _sort_key(item: dict) -> tuple:
    kind_order = KIND_SORT.get(item["kind"], 9)
    # time бывает и datetime.time (события), и строкой "HH:MM" (задачи) —
    # нормализуем к строке, иначе смешанный день падает на сравнении типов
    tv = item["time"]
    if tv is None:
        t = "99:99"
    elif isinstance(tv, str):
        t = tv[:5]
    else:
        t = tv.strftime("%H:%M")
    # NULLS LAST for manual_order so drag-reordered tasks lead, others fall back to kind/time/title
    mo = item.get("manual_order")
    mo_key = mo if mo is not None else 10**9
    return (mo_key, kind_order, t, item["title"])


# ---------------------------------------------------------------------------
# Query: Wishes
# ---------------------------------------------------------------------------

def _query_wishes(
    db: Session, account_id: int, today: date,
    tab: str, date_from: date, date_to: date,
) -> list[dict]:
    """Load wishes matching the date range."""
    items: list[dict] = []

    if tab != "active":
        return items  # Wishes only shown in active tab

    # Active statuses
    active_statuses = ["IDEA", "CONSIDERING", "PLANNED"]

    # Query wishes with target_date in range
    wishes_by_date = db.query(WishModel).filter(
        WishModel.account_id == account_id,
        WishModel.status.in_(active_statuses),
        WishModel.target_date != None,  # noqa: E711
        WishModel.target_date >= date_from,
        WishModel.target_date <= date_to,
    ).all()

    for wish in wishes_by_date:
        items.append(_wish_to_item(wish, wish.target_date))

    # Query wishes with target_month matching any month in the range
    # Get unique months in the range
    months_in_range = set()
    current = date_from
    while current <= date_to:
        months_in_range.add(current.strftime("%Y-%m"))
        # Move to next month
        if current.month == 12:
            current = date(current.year + 1, 1, 1)
        else:
            current = date(current.year, current.month + 1, 1)

    wishes_by_month = db.query(WishModel).filter(
        WishModel.account_id == account_id,
        WishModel.status.in_(active_statuses),
        WishModel.target_month != None,  # noqa: E711
        WishModel.target_month.in_(list(months_in_range)),
    ).all()

    for wish in wishes_by_month:
        # Use first day of target month as display date
        year, month = map(int, wish.target_month.split("-"))
        display_date = date(year, month, 1)
        items.append(_wish_to_item(wish, display_date))

    return items


def _wish_to_item(wish: WishModel, display_date: date) -> dict:
    """Convert wish to plan item."""
    wish_type_emoji = {
        "PURCHASE": "💰",
        "EVENT": "🎉",
        "PLACE": "🌍",
        "OTHER": "📝",
    }

    wish_status_label = {
        "IDEA": "💡 Идея",
        "CONSIDERING": "🤔 Думаю",
        "PLANNED": "📅 Запланировано",
    }

    return {
        "kind": "wish",
        "id": wish.wish_id,
        "title": wish.title,
        "date": display_date,
        "time": None,
        "is_done": False,
        "is_overdue": False,
        "status": wish.status,
        "category_emoji": wish_type_emoji.get(wish.wish_type, "📝"),
        "category_title": None,
        "meta": {
            "wish_id": wish.wish_id,
            "wish_type": wish.wish_type,
            "status_label": wish_status_label.get(wish.status, wish.status),
            "estimated_amount": wish.estimated_amount,
            "amount_formatted": "{:,.2f}".format(wish.estimated_amount).replace(",", " ") if wish.estimated_amount else None,
            "is_recurring": wish.is_recurring,
            "target_date": wish.target_date,
            "target_month": wish.target_month,
        },
    }


def _group_by_date(items: list[dict], today: date, day_types: dict | None = None) -> list[dict]:
    # Separate overdue from the rest
    overdue_items = [it for it in items if it["is_overdue"]]
    normal_items = [it for it in items if not it["is_overdue"]]

    # Deduplicate (same kind+id can appear from both in-range and overdue queries)
    seen = set()
    deduped_overdue: list[dict] = []
    for it in overdue_items:
        key = (it["kind"], it["id"])
        if key not in seen:
            seen.add(key)
            deduped_overdue.append(it)

    deduped_normal: list[dict] = []
    for it in normal_items:
        key = (it["kind"], it["id"])
        if key not in seen:
            seen.add(key)
            deduped_normal.append(it)

    groups: list[dict] = []

    # Overdue group (if any)
    if deduped_overdue:
        deduped_overdue.sort(key=_sort_key)
        groups.append({
            "date": None,
            "date_label": "Просрочено",
            "is_today": False,
            "is_overdue_group": True,
            "day_type": "work",
            "entries": deduped_overdue,
        })

    # Group normal items by date
    by_date: dict[date, list[dict]] = defaultdict(list)
    for it in deduped_normal:
        by_date[it["date"]].append(it)

    # Vacation spans: events with category "Отпуск" covering a date range
    vacation_spans: list[tuple[date, date]] = [
        (it["date"], it["meta"].get("end_date") or it["date"])
        for it in deduped_normal
        if it.get("kind") == "event"
        and (it.get("category_title") or "").strip().lower() == "отпуск"
    ]

    def _is_vacation(d: date) -> bool:
        return any(start <= d <= end for start, end in vacation_spans)

    for d in sorted(by_date.keys()):
        by_date[d].sort(key=_sort_key)
        holiday = get_holiday_ru(d)
        groups.append({
            "date": d,
            "date_label": _date_label(d, today),
            "is_today": d == today,
            "is_overdue_group": False,
            "day_type": (day_types or {}).get(d, "work"),
            "holiday": (
                {"name": holiday.name, "icon": holiday.icon, "theme": holiday.theme}
                if holiday else None
            ),
            "vacation": _is_vacation(d),
            "entries": by_date[d],
        })

    return groups
