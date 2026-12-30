"""Цели на год (раздел «Год»): факт, «где должен быть сегодня», статус.

Старт и факт не хранятся — считаются из истории, поэтому цель, заведённая
посреди года, всё равно отсчитывается от 1 января. Старт — значение на
конец 31 декабря прошлого года (то есть на начало 1 января).

Темп для капитала, кредитов и веса — ровная линия от старта на 1 января
к цели на 31 декабря:

    по графику = старт + (цель − старт) × доля прошедшего года
    отклонение = (факт − по графику) × направление   (плюс — опережаем)

Направление: капитал — больше лучше, кредиты — меньше лучше, вес — куда
показывает цель (ниже старта — худеем). «В графике» — отклонение в пределах
2 % пути.

Цель-задачи — вектор: её не закрывают, считаем привязанные задачи.

Цель-событие — сколько раз прошло повторяющееся событие. Засчитывается
вхождение, отмеченное выполненным, а у событий, которые закрываются сами,
— любое прошедшее неотменённое («Пропустить» его отменяет). Максимум —
даты года: прошедшие вхождения плюс будущие даты по правилу. По графику —
цель × (сколько вхождений уже было по расписанию) / максимум: отпуск без
тренировок в расписании не записывает в отстающие.

Всё считается пачкой на год: капитал и долг по кредитам на нужные дни —
одним проходом истории, замеры веса — одним запросом, задачи — одним
GROUP BY, события — тремя запросами на все цели. Число запросов не зависит
от числа целей и задач (страж — tests/test_api/test_screen_query_counts.py).
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.application.event_status import MANUAL_COMPLETION
from app.domain.recurrence import generate_occurrence_dates, rule_spec_from_db
from app.infrastructure.db.models import (
    BodyMetricModel,
    CalendarEventModel,
    EventOccurrenceModel,
    RecurrenceRuleModel,
    TaskModel,
    YearGoalModel,
)
from app.utils.clock import today_local

Phase = Literal["past", "current", "future"]

KINDS = ("capital", "credit", "weight", "tasks", "event")
# Типы, у которых есть число-цель и ровная линия плана.
METRIC_KINDS = ("capital", "credit", "weight")
UNITS = {"capital": "rub", "credit": "rub", "weight": "kg", "tasks": "tasks", "event": "times"}

# Допуск «в графике»: доля пути и минимум в единицах цели.
ON_TRACK_SHARE = 0.02
MIN_TOLERANCE = {"rub": 1.0, "kg": 0.1, "times": 0.5}

MIN_YEAR, MAX_YEAR = 2000, 2100


# ── Год ───────────────────────────────────────────────────────────────────────

def year_phase(year: int, today: date) -> Phase:
    if year < today.year:
        return "past"
    if year > today.year:
        return "future"
    return "current"


def year_anchor(year: int) -> date:
    """День, на конец которого берётся старт: 31 декабря прошлого года."""
    return date(year - 1, 12, 31)


def year_end(year: int) -> date:
    return date(year, 12, 31)


def year_fraction(year: int, today: date) -> float:
    """Доля прошедшего года: 1 января — 1/365, 31 декабря — 1."""
    phase = year_phase(year, today)
    if phase == "past":
        return 1.0
    if phase == "future":
        return 0.0
    anchor = year_anchor(year)
    return (today - anchor).days / (year_end(year) - anchor).days


def fact_day(year: int, today: date) -> date:
    """На какой день берём факт: сегодня, а у прошедшего года — 31 декабря."""
    return year_end(year) if year_phase(year, today) == "past" else today


# ── Темп ──────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Pace:
    expected: float | None
    gap: float | None
    progress: float | None
    status: str


def better_direction(kind: str, start: float, target: float) -> int:
    if kind == "credit":
        return -1
    if kind == "weight":
        return -1 if target < start else 1
    return 1


def metric_pace(
    kind: str,
    start: float | None,
    current: float | None,
    target: float | None,
    fraction: float,
    phase: Phase,
) -> Pace:
    """Прогресс и темп цели с числом (капитал, кредиты, вес)."""
    if phase == "future":
        return Pace(None, None, None, "not_started")
    if start is None or current is None or target is None:
        return Pace(None, None, None, "no_data")

    direction = better_direction(kind, start, target)
    span = target - start
    reached = (current - target) * direction >= 0
    if span:
        progress = (current - start) / span
    else:
        progress = 1.0 if reached else 0.0

    if phase == "past":
        return Pace(target, (current - target) * direction, progress, "reached" if reached else "missed")

    expected = start + span * fraction
    gap = (current - expected) * direction
    tolerance = max(abs(span) * ON_TRACK_SHARE, MIN_TOLERANCE.get(UNITS[kind], 0.0))
    if gap > tolerance:
        status = "ahead"
    elif gap < -tolerance:
        status = "behind"
    else:
        status = "on_track"
    return Pace(expected, gap, progress, status)


def event_pace(done: int, target: float | None, scheduled_past: int, max_count: int, phase: Phase) -> Pace:
    """Темп цели-события: по графику — цель × доля уже прошедших дат расписания."""
    if phase == "future":
        return Pace(None, None, None, "not_started")
    if not target:
        return Pace(None, None, None, "no_data")
    progress = done / target
    if phase == "past":
        return Pace(target, done - target, progress, "reached" if done >= target else "missed")
    if done >= target:
        # Сделанное не откатывается назад — цель уже взята.
        return Pace(target, done - target, progress, "reached")
    expected = target * scheduled_past / max_count if max_count else 0.0
    gap = done - expected
    tolerance = max(target * ON_TRACK_SHARE, MIN_TOLERANCE["times"])
    if gap > tolerance:
        status = "ahead"
    elif gap < -tolerance:
        status = "behind"
    else:
        status = "on_track"
    return Pace(expected, gap, progress, status)


# ── Расчёт целей ──────────────────────────────────────────────────────────────

def _num(v) -> float | None:
    return None if v is None else float(v)


def _base(goal: YearGoalModel) -> dict:
    return {
        "id": goal.id,
        "year": goal.year,
        "kind": goal.kind,
        "title": goal.title,
        "unit": UNITS.get(goal.kind, "tasks"),
        "target_value": _num(goal.target_value),
        "start_value": None,
        "current_value": None,
        "expected_value": None,
        "gap": None,
        "progress": None,
        "status": "no_data",
        "tasks_total": None,
        "tasks_done": None,
        "tasks_overdue": None,
        "event_id": goal.event_id,
        "event_title": None,
        "event_done": None,
        "event_skipped": None,
        "event_max": None,
    }


def _apply_metric(item: dict, goal: YearGoalModel, start, current, today: date) -> None:
    phase = year_phase(goal.year, today)
    start_f, current_f = _num(start), _num(current)
    pace = metric_pace(goal.kind, start_f, current_f, _num(goal.target_value),
                       year_fraction(goal.year, today), phase)
    item.update(
        start_value=start_f,
        current_value=current_f,
        expected_value=pace.expected if phase == "current" else None,
        gap=pace.gap,
        progress=pace.progress,
        status=pace.status,
    )


def _history(kind: str):
    """Функция «значение на конец дней» для капитала или долга по кредитам."""
    from app.application.capital_history import capital_on_days, credit_debt_on_days

    return capital_on_days if kind == "capital" else credit_debt_on_days


def _history_values(db: Session, account_id: int, kind: str, goals: list[YearGoalModel], today: date):
    """{goal.id: (старт, факт)} для капитала или кредитов — одним проходом истории."""
    if not goals:
        return {}
    days = {today}
    for g in goals:
        days.add(year_anchor(g.year))
        days.add(fact_day(g.year, today))
    values = _history(kind)(db, account_id, days, today)
    out = {}
    for g in goals:
        if year_phase(g.year, today) == "future":
            # Год не начался: старт — оценка по сегодняшнему значению.
            out[g.id] = (values[today], values[today])
        else:
            out[g.id] = (values.get(year_anchor(g.year)), values.get(fact_day(g.year, today)))
    return out


class _Weights:
    """Замеры веса: последний на любой день — без запроса на каждый день."""

    def __init__(self, db: Session, account_id: int):
        rows = (
            db.query(BodyMetricModel.recorded_at, BodyMetricModel.value)
            .filter(BodyMetricModel.account_id == account_id, BodyMetricModel.metric_type == "weight")
            .order_by(BodyMetricModel.recorded_at, BodyMetricModel.id)
            .all()
        )
        self.days = [d for d, _ in rows]
        self.values = [Decimal(str(v)) for _, v in rows]

    def last_on(self, day: date) -> Decimal | None:
        """Последний замер в этот день или раньше."""
        i = bisect_right(self.days, day)
        return self.values[i - 1] if i else None

    def first_between(self, start: date, end: date) -> Decimal | None:
        i = bisect_right(self.days, start - timedelta(days=1))
        if i < len(self.days) and self.days[i] <= end:
            return self.values[i]
        return None

    def start_of(self, year: int, today: date) -> Decimal | None:
        """Старт года: замер на 1 января или раньше; нет — первый замер года."""
        jan1 = date(year, 1, 1)
        before = self.last_on(jan1)
        return before if before is not None else self.first_between(jan1, fact_day(year, today))


def _weight_values(db: Session, account_id: int, goals: list[YearGoalModel], today: date):
    if not goals:
        return {}
    w = _Weights(db, account_id)
    out = {}
    for g in goals:
        if year_phase(g.year, today) == "future":
            now = w.last_on(today)
            out[g.id] = (now, now)
        else:
            start = w.start_of(g.year, today)
            out[g.id] = (start, w.last_on(fact_day(g.year, today)) if start is not None else None)
    return out


@dataclass(frozen=True)
class EventYear:
    """Событие за год: что сделано, что пропущено, сколько всего дат."""
    title: str | None
    done: int
    skipped: int
    max_count: int
    # Сколько дат расписания (неотменённых) уже прошло — для «по графику».
    scheduled_past: int


def event_years(
    db: Session, account_id: int, pairs: set[tuple[int, int]], today: date,
) -> dict[tuple[int, int], EventYear]:
    """{(event_id, year): EventYear} — три запроса на все пары.

    Удалённого события в ответе нет (у цели тогда «событие не найдено»).
    """
    if not pairs:
        return {}
    event_ids = {e for e, _ in pairs}
    events = {
        ev.event_id: ev for ev in db.query(CalendarEventModel).filter(
            CalendarEventModel.account_id == account_id,
            CalendarEventModel.event_id.in_(event_ids),
        ).all()
    }
    if not events:
        return {}
    rule_ids = {ev.repeat_rule_id for ev in events.values() if ev.repeat_rule_id}
    rules = {
        r.rule_id: r for r in db.query(RecurrenceRuleModel).filter(
            RecurrenceRuleModel.account_id == account_id,
            RecurrenceRuleModel.rule_id.in_(rule_ids),
        ).all()
    } if rule_ids else {}
    years = [y for _, y in pairs]
    occs: dict[tuple[int, int], list[EventOccurrenceModel]] = {}
    for o in db.query(EventOccurrenceModel).filter(
        EventOccurrenceModel.account_id == account_id,
        EventOccurrenceModel.event_id.in_(list(events)),
        EventOccurrenceModel.start_date >= date(min(years), 1, 1),
        EventOccurrenceModel.start_date <= year_end(max(years)),
    ).all():
        occs.setdefault((o.event_id, o.start_date.year), []).append(o)

    out = {}
    for event_id, year in pairs:
        ev = events.get(event_id)
        if ev is None:
            continue
        rows = occs.get((event_id, year), [])
        live = [o for o in rows if not o.is_cancelled]
        live_days = {o.start_date for o in live}
        cancelled = {o.start_date for o in rows if o.is_cancelled} - live_days
        # Граница «прошло / впереди»: сегодня, у прошедшего года — после 31.12.
        phase = year_phase(year, today)
        split = (year_end(year) + timedelta(days=1) if phase == "past"
                 else date(year, 1, 1) if phase == "future" else today)
        auto = ev.completion_mode != MANUAL_COMPLETION
        done_days = {o.start_date for o in live if o.is_completed or (auto and o.start_date < today)}

        future = {d for d in live_days if d >= split}
        rule = rules.get(ev.repeat_rule_id) if ev.is_active else None
        if rule is not None and split <= year_end(year):
            try:
                planned = generate_occurrence_dates(rule_spec_from_db(rule), split, year_end(year))
            except ValueError:
                planned = []
            future |= set(planned) - cancelled
        past = {d for d in live_days if d < split}
        out[(event_id, year)] = EventYear(
            title=ev.title,
            done=len(done_days),
            skipped=len(cancelled),
            max_count=len(past) + len(future),
            scheduled_past=len(past),
        )
    return out


def _task_counts(db: Session, account_id: int, goal_ids: list[int], today: date):
    """{goal_id: (всего, выполнено, просрочено)} — один GROUP BY."""
    if not goal_ids:
        return {}
    rows = (
        db.query(
            TaskModel.year_goal_id,
            func.count(TaskModel.task_id),
            func.sum(case((TaskModel.status == "DONE", 1), else_=0)),
            func.sum(case(((TaskModel.status == "ACTIVE") & (TaskModel.due_date < today), 1), else_=0)),
        )
        .filter(
            TaskModel.account_id == account_id,
            TaskModel.year_goal_id.in_(goal_ids),
            TaskModel.status != "ARCHIVED",
        )
        .group_by(TaskModel.year_goal_id)
        .all()
    )
    return {gid: (int(total), int(done or 0), int(overdue or 0)) for gid, total, done, overdue in rows}


def compute_for(db: Session, account_id: int, goals: list[YearGoalModel], today: date | None = None) -> list[dict]:
    """Посчитанные цели в том же порядке."""
    today = today or today_local()
    by_kind: dict[str, list[YearGoalModel]] = {}
    for g in goals:
        by_kind.setdefault(g.kind, []).append(g)

    metrics = {
        **_history_values(db, account_id, "capital", by_kind.get("capital", []), today),
        **_history_values(db, account_id, "credit", by_kind.get("credit", []), today),
        **_weight_values(db, account_id, by_kind.get("weight", []), today),
    }
    tasks = _task_counts(db, account_id, [g.id for g in by_kind.get("tasks", [])], today)
    events = event_years(
        db, account_id, {(g.event_id, g.year) for g in by_kind.get("event", []) if g.event_id}, today,
    )

    result = []
    for g in goals:
        item = _base(g)
        if g.kind in METRIC_KINDS:
            start, current = metrics.get(g.id, (None, None))
            _apply_metric(item, g, start, current, today)
        elif g.kind == "event":
            ey = events.get((g.event_id, g.year)) if g.event_id else None
            if ey is not None:
                pace = event_pace(ey.done, _num(g.target_value), ey.scheduled_past, ey.max_count,
                                  year_phase(g.year, today))
                item.update(
                    event_title=ey.title,
                    event_done=ey.done,
                    event_skipped=ey.skipped,
                    event_max=ey.max_count,
                    current_value=float(ey.done),
                    expected_value=pace.expected if year_phase(g.year, today) == "current" else None,
                    gap=pace.gap,
                    progress=pace.progress,
                    status=pace.status,
                )
        elif g.kind == "tasks":
            total, done, overdue = tasks.get(g.id, (0, 0, 0))
            item.update(
                tasks_total=total,
                tasks_done=done,
                tasks_overdue=overdue,
                progress=done / total if total else None,
                status="vector",
            )
        result.append(item)
    return result


def list_goals(db: Session, account_id: int, year: int) -> list[YearGoalModel]:
    return (
        db.query(YearGoalModel)
        .filter(YearGoalModel.account_id == account_id, YearGoalModel.year == year)
        .order_by(YearGoalModel.id)
        .all()
    )


def compute_goals(db: Session, account_id: int, year: int, today: date | None = None) -> list[dict]:
    return compute_for(db, account_id, list_goals(db, account_id, year), today)


# ── Итоги и перенос ───────────────────────────────────────────────────────────

def summary_counts(goals: list[dict]) -> tuple[int, int]:
    """(достигнуто, всего с итогом). У задач итога нет — это вектор."""
    judged = [g for g in goals if g["status"] in ("reached", "missed")]
    return sum(1 for g in judged if g["status"] == "reached"), len(judged)


def _carry_key(goal: YearGoalModel) -> tuple:
    """Та же цель в следующем году: тип, название, событие."""
    return (goal.kind, goal.title.strip().lower(), goal.event_id)


def year_overview(db: Session, account_id: int, year: int, today: date | None = None) -> dict:
    """Экран года: цели с расчётом, итог, можно ли перенести, прошлый год."""
    today = today or today_local()
    goals = list_goals(db, account_id, year)
    computed = compute_for(db, account_id, goals, today)
    reached, total = summary_counts(computed)

    can_carry = False
    if goals and year < MAX_YEAR:
        ahead = {_carry_key(g) for g in list_goals(db, account_id, year + 1)}
        can_carry = any(_carry_key(g) not in ahead for g in goals)

    # Новый год пуст, а у прошлого цели есть — экран предложит итоги и перенос.
    prev_year = None
    if not goals and year_phase(year, today) == "current" and year > MIN_YEAR:
        has_prev = db.query(YearGoalModel.id).filter(
            YearGoalModel.account_id == account_id, YearGoalModel.year == year - 1,
        ).first() is not None
        prev_year = year - 1 if has_prev else None

    return {
        "year": year,
        "phase": year_phase(year, today),
        "today": today,
        "goals": computed,
        "reached_count": reached,
        "total_count": total,
        "can_carry_over": can_carry,
        "prev_year": prev_year,
    }


def carry_over(db: Session, account_id: int, from_year: int) -> int:
    """Переносит цели года в следующий; возвращает, сколько целей создано.

    Копируются тип, название, событие и цель (её потом можно поправить).
    Цель, которая в следующем году уже есть, второй раз не создаётся. У
    целей-задач невыполненные задачи переходят в новую цель, выполненные
    остаются в старой — итог прошлого года не меняется.
    """
    to_year = from_year + 1
    existing = {_carry_key(g): g for g in list_goals(db, account_id, to_year)}
    created = 0
    for g in list_goals(db, account_id, from_year):
        key = _carry_key(g)
        new = existing.get(key)
        if new is None:
            new = YearGoalModel(
                account_id=account_id, year=to_year, kind=g.kind, title=g.title,
                target_value=g.target_value, event_id=g.event_id,
            )
            db.add(new)
            db.flush()
            existing[key] = new
            created += 1
        if g.kind == "tasks":
            db.query(TaskModel).filter(
                TaskModel.account_id == account_id,
                TaskModel.year_goal_id == g.id,
                TaskModel.status == "ACTIVE",
            ).update({TaskModel.year_goal_id: new.id}, synchronize_session=False)
    db.commit()
    return created


# ── Окно цели ─────────────────────────────────────────────────────────────────

def _month_ends(year: int, until: date) -> list[date]:
    """Последние дни месяцев года, которые уже прошли к `until`."""
    days = []
    for m in range(1, 13):
        nxt = date(year + 1, 1, 1) if m == 12 else date(year, m + 1, 1)
        last = date.fromordinal(nxt.toordinal() - 1)
        if last <= until:
            days.append(last)
    return days


def _metric_points(db: Session, account_id: int, goal: YearGoalModel, start, today: date) -> list[dict]:
    """Факт по месяцам: старт на 1 января, концы прошедших месяцев, сегодня."""
    if year_phase(goal.year, today) == "future" or start is None:
        return []
    until = fact_day(goal.year, today)
    ends = _month_ends(goal.year, until)
    if until not in ends:
        ends.append(until)
    if goal.kind == "weight":
        w = _Weights(db, account_id)
        values = {d: w.last_on(d) for d in ends}
    else:
        values = _history(goal.kind)(db, account_id, ends, today)
    # Старт подписан 1 января: это значение на начало года.
    points = [{"date": date(goal.year, 1, 1), "value": float(start)}]
    for d in ends:
        if values.get(d) is not None:
            points.append({"date": d, "value": float(values[d])})
    return points


def _goal_tasks(db: Session, account_id: int, goal: YearGoalModel, today: date) -> list[dict]:
    rows = (
        db.query(TaskModel)
        .filter(
            TaskModel.account_id == account_id,
            TaskModel.year_goal_id == goal.id,
            TaskModel.status != "ARCHIVED",
        )
        .order_by(TaskModel.task_id)
        .all()
    )
    open_ = sorted((t for t in rows if t.status != "DONE"), key=lambda t: (t.due_date or date.max, t.task_id))
    done = [t for t in rows if t.status == "DONE"]
    return [
        {
            "id": t.task_id,
            "title": t.title,
            "due_date": t.due_date,
            "is_done": t.status == "DONE",
            "is_overdue": t.status == "ACTIVE" and t.due_date is not None and t.due_date < today,
        }
        for t in [*open_, *done]
    ]


def goal_detail(db: Session, account_id: int, goal: YearGoalModel, today: date | None = None) -> dict:
    today = today or today_local()
    item = compute_for(db, account_id, [goal], today)[0]
    points: list[dict] = []
    plan: list[dict] = []
    tasks: list[dict] = []
    if goal.kind in METRIC_KINDS:
        points = _metric_points(db, account_id, goal, item["start_value"], today)
    if goal.kind in METRIC_KINDS and item["start_value"] is not None and item["target_value"] is not None:
        plan = [
            {"date": date(goal.year, 1, 1), "value": item["start_value"]},
            {"date": year_end(goal.year), "value": item["target_value"]},
        ]
    if goal.kind == "tasks":
        tasks = _goal_tasks(db, account_id, goal, today)
    return {"goal": item, "points": points, "plan": plan, "tasks": tasks}


def task_goal_options(db: Session, account_id: int, today: date | None = None) -> list[YearGoalModel]:
    """Цели-задачи текущего и следующего года — для поля «Цель года»."""
    today = today or today_local()
    return (
        db.query(YearGoalModel)
        .filter(
            YearGoalModel.account_id == account_id,
            YearGoalModel.kind == "tasks",
            YearGoalModel.year.in_((today.year, today.year + 1)),
        )
        .order_by(YearGoalModel.year, YearGoalModel.id)
        .all()
    )


def event_goal_options(db: Session, account_id: int, year: int, today: date | None = None) -> list[dict]:
    """Повторяющиеся события для цели и сколько раз они будут в году."""
    today = today or today_local()
    events = (
        db.query(CalendarEventModel)
        .filter(
            CalendarEventModel.account_id == account_id,
            CalendarEventModel.is_active == True,  # noqa: E712
            CalendarEventModel.repeat_rule_id.isnot(None),
            # Дни рождения — раз в год, цель по ним не ставят.
            CalendarEventModel.birth_year.is_(None),
        )
        .order_by(CalendarEventModel.title, CalendarEventModel.event_id)
        .all()
    )
    stats = event_years(db, account_id, {(ev.event_id, year) for ev in events}, today)
    return [
        {"event_id": ev.event_id, "title": ev.title, "max_count": stats[(ev.event_id, year)].max_count}
        for ev in events
        if (ev.event_id, year) in stats
    ]


def event_max(db: Session, account_id: int, event_id: int, year: int, today: date | None = None) -> int | None:
    """Максимум раз за год для одного события (цель по умолчанию)."""
    today = today or today_local()
    ey = event_years(db, account_id, {(event_id, year)}, today).get((event_id, year))
    return ey.max_count if ey else None
