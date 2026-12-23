"""Статистика задач за период.

Выполненное — разовые задачи (дата выполнения по Москве) и выполненные
повторы повторяющихся задач. Архив не мешает: у выполненной и потом
убранной в архив задачи дата выполнения сохраняется.

Переносы срока восстанавливаются из журнала событий: таблица
task_due_change_log сейчас никем не пишется, а в журнале каждое изменение
срока есть (task_updated с полем due_date). Переносом считаем сдвиг срока
на более позднюю дату.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.application.stats.common import Insights, period_dict, plural, than_before
from app.application.stats.period import WEEKDAYS_SHORT, Period, as_date, pct_change
from app.infrastructure.db.models import (
    EventLog,
    TaskModel,
    TaskOccurrence,
    TaskTemplateModel,
    WorkCategory,
)
from app.utils.clock import app_tz, as_utc, local_date, local_date_of, local_midnight

WEEKDAYS_FULL = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
# На сколько дней назад ищем серию дней с выполненными задачами.
STREAK_LOOKBACK = 400


def _in(d: date, a: date, b: date) -> bool:
    return a <= d <= b


def _reschedules(db: Session, account_id: int) -> list[tuple[int, date]]:
    """[(task_id, день переноса)] — сдвиги срока на более позднюю дату."""
    rows = (
        db.query(EventLog.event_type, EventLog.payload_json, EventLog.occurred_at)
        .filter(
            EventLog.account_id == account_id,
            EventLog.event_type.in_(("task_created", "task_updated")),
        )
        .order_by(EventLog.id)
        .all()
    )
    last_due: dict[int, date | None] = {}
    out: list[tuple[int, date]] = []
    for event_type, payload, occurred_at in rows:
        if not isinstance(payload, dict) or "task_id" not in payload:
            continue
        task_id = payload["task_id"]
        if event_type == "task_created":
            last_due[task_id] = _parse_date(payload.get("due_date"))
            continue
        if "due_date" not in payload:
            continue
        new = _parse_date(payload.get("due_date"))
        old = last_due.get(task_id)
        if old is not None and new is not None and new > old:
            out.append((task_id, local_date_of(occurred_at)))
        last_due[task_id] = new
    return out


def _parse_date(value) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def task_stats(db: Session, account_id: int, period: Period) -> dict:
    lo, hi = min(period.prev_start, period.start), period.to
    lo_dt, hi_dt = local_midnight(lo), local_midnight(hi + timedelta(days=1))

    # ── Разовые задачи: выполненные и созданные в окне ───────────────────────
    done_tasks = (
        db.query(TaskModel.task_id, TaskModel.completed_at, TaskModel.due_date, TaskModel.category_id)
        .filter(
            TaskModel.account_id == account_id,
            TaskModel.completed_at.isnot(None),
            TaskModel.status.in_(("DONE", "ARCHIVED")),
            TaskModel.completed_at >= lo_dt,
            TaskModel.completed_at < hi_dt,
        )
        .all()
    )
    created_day = local_date(TaskModel.created_at)
    created_rows = (
        db.query(created_day.label("day"), func.count().label("n"))
        .filter(
            TaskModel.account_id == account_id,
            TaskModel.created_at >= lo_dt,
            TaskModel.created_at < hi_dt,
        )
        .group_by(created_day)
        .all()
    )
    created_by_day = {as_date(r.day): r.n for r in created_rows}

    # ── Повторы повторяющихся задач ──────────────────────────────────────────
    done_occ = (
        db.query(TaskOccurrence.template_id, TaskOccurrence.completed_at)
        .filter(
            TaskOccurrence.account_id == account_id,
            TaskOccurrence.status == "DONE",
            TaskOccurrence.completed_at >= lo_dt,
            TaskOccurrence.completed_at < hi_dt,
        )
        .all()
    )
    sched_rows = (
        db.query(TaskOccurrence.status, func.count())
        .filter(
            TaskOccurrence.account_id == account_id,
            TaskOccurrence.scheduled_date >= period.start,
            TaskOccurrence.scheduled_date <= period.to,
        )
        .group_by(TaskOccurrence.status)
        .all()
    )
    missed_now = (
        db.query(func.count())
        .select_from(TaskOccurrence)
        .filter(
            TaskOccurrence.account_id == account_id,
            TaskOccurrence.status == "ACTIVE",
            TaskOccurrence.scheduled_date >= period.start,
            TaskOccurrence.scheduled_date <= period.to,
            TaskOccurrence.scheduled_date < period.today,
        )
        .scalar() or 0
    )

    # (день, час, категория) каждого выполнения
    tz = app_tz()
    completions: list[tuple[date, int, int | None]] = []
    on_time_cur = on_time_prev = due_cur = due_prev = 0
    for _tid, completed_at, due, cat in done_tasks:
        local = as_utc(completed_at).astimezone(tz)
        d = local.date()
        completions.append((d, local.hour, cat))
        if due is not None:
            if _in(d, period.start, period.to):
                due_cur += 1
                on_time_cur += d <= due
            elif _in(d, period.prev_start, period.prev_to):
                due_prev += 1
                on_time_prev += d <= due
    one_off_cur = sum(1 for d, _, _ in completions if _in(d, period.start, period.to))

    template_ids = {t for t, _ in done_occ}
    template_cat: dict[int, int | None] = {}
    if template_ids:
        template_cat = {
            t.template_id: t.category_id
            for t in db.query(TaskTemplateModel.template_id, TaskTemplateModel.category_id)
            .filter(TaskTemplateModel.template_id.in_(template_ids)).all()
        }
    recurring_cur = 0
    for template_id, completed_at in done_occ:
        local = as_utc(completed_at).astimezone(tz)
        completions.append((local.date(), local.hour, template_cat.get(template_id)))
        recurring_cur += _in(local.date(), period.start, period.to)

    cur = [c for c in completions if _in(c[0], period.start, period.to)]
    done = len(cur)
    prev_done = sum(1 for c in completions if _in(c[0], period.prev_start, period.prev_to))
    created = sum(n for d, n in created_by_day.items() if _in(d, period.start, period.to))
    prev_created = sum(n for d, n in created_by_day.items() if _in(d, period.prev_start, period.prev_to))

    done_by_day = Counter(c[0] for c in cur)

    series = []
    for a, b, label in period.buckets():
        future = a > period.to
        series.append({
            "label": label,
            "start": a,
            "end": b,
            "done": None if future else sum(n for d, n in done_by_day.items() if _in(d, a, b)),
            "created": None if future else sum(n for d, n in created_by_day.items() if _in(d, a, b)),
        })

    weekdays_count = Counter(c[0].weekday() for c in cur)
    weekdays = [{"day": WEEKDAYS_SHORT[i], "count": weekdays_count.get(i, 0)} for i in range(7)]
    hours_count = Counter(c[1] for c in cur)
    hours = [{"hour": h, "count": hours_count.get(h, 0)} for h in range(24)]

    # ── По категориям ─────────────────────────────────────────────────────────
    cat_count = Counter(c[2] for c in cur)
    cat_ids = [c for c in cat_count if c is not None]
    cats = {}
    if cat_ids:
        cats = {
            c.category_id: c for c in db.query(WorkCategory)
            .filter(WorkCategory.account_id == account_id, WorkCategory.category_id.in_(cat_ids)).all()
        }
    categories = []
    for cid, n in cat_count.most_common():
        c = cats.get(cid) if cid is not None else None
        categories.append({
            "id": c.category_id if c else None,
            "title": c.title if c else "Без категории",
            "emoji": c.emoji if c else None,
            "count": n,
            "share": round(n / done * 100, 1) if done else 0.0,
        })

    # ── Просроченные сейчас ───────────────────────────────────────────────────
    overdue_q = db.query(TaskModel).filter(
        TaskModel.account_id == account_id,
        TaskModel.status == "ACTIVE",
        TaskModel.due_date.isnot(None),
        TaskModel.due_date < period.today,
    )
    overdue_count = overdue_q.count()
    overdue_items = [
        {
            "task_id": t.task_id,
            "title": t.title,
            "due_date": t.due_date,
            "days": (period.today - t.due_date).days,
        }
        for t in overdue_q.order_by(TaskModel.due_date, TaskModel.task_id).limit(5).all()
    ]

    # ── Повторяющиеся: насколько держится расписание ─────────────────────────
    sched = {status: n for status, n in sched_rows}
    rec_done = sched.get("DONE", 0)
    rec_skipped = sched.get("SKIPPED", 0)
    # «Пропустить» — осознанный пропуск, процент он не портит (как у привычек).
    rec_due = rec_done + missed_now
    recurring = {
        "scheduled": sum(sched.values()),
        "done": rec_done,
        "skipped": rec_skipped,
        "missed": missed_now,
        "rate": round(rec_done / rec_due * 100, 1) if rec_due else None,
    }

    # ── Серия дней с выполненными задачами ───────────────────────────────────
    streak = _streak(db, account_id, period.today)

    # ── Переносы срока ────────────────────────────────────────────────────────
    resched = _reschedules(db, account_id)
    res_cur = [t for t, d in resched if _in(d, period.start, period.to)]
    res_prev = sum(1 for _, d in resched if _in(d, period.prev_start, period.prev_to))
    top_ids = Counter(res_cur).most_common(3)
    titles = {}
    if top_ids:
        titles = {
            t.task_id: t.title for t in db.query(TaskModel.task_id, TaskModel.title)
            .filter(TaskModel.account_id == account_id,
                    TaskModel.task_id.in_([t for t, _ in top_ids])).all()
        }
    reschedule_top = [
        {"task_id": t, "title": titles.get(t, f"Задача #{t}"), "count": n}
        for t, n in top_ids if n > 1
    ]

    on_time_rate = round(on_time_cur / due_cur * 100, 1) if due_cur else None
    prev_on_time_rate = round(on_time_prev / due_prev * 100, 1) if due_prev else None

    # ── Наблюдения ────────────────────────────────────────────────────────────
    ins = Insights()
    cmp = than_before(period)
    ch = pct_change(done, prev_done)
    if ch is not None and abs(ch) >= 10:
        word = "больше" if ch > 0 else "меньше"
        ins.add("good" if ch > 0 else "bad", f"Выполнено на {abs(ch):.0f} % {word}, {cmp}", 90)
    elif done and not prev_done:
        verb = "Выполнена" if done % 10 == 1 and done % 100 != 11 else "Выполнено"
        ins.add("good", f"{verb} {done} {plural(done, 'задача', 'задачи', 'задач')}", 60)
    if on_time_rate is not None and due_cur >= 3:
        if on_time_rate >= 80:
            ins.add("good", f"{on_time_rate:.0f} % задач со сроком закрыты вовремя", 70)
        elif on_time_rate < 60:
            ins.add("bad", f"Вовремя закрыто только {on_time_rate:.0f} % задач со сроком", 80)
    if overdue_count:
        oldest = overdue_items[0]
        ins.add(
            "bad",
            f"Просрочено {overdue_count} {plural(overdue_count, 'задача', 'задачи', 'задач')}; "
            f"дольше всех ждёт «{oldest['title']}» — {oldest['days']} "
            f"{plural(oldest['days'], 'день', 'дня', 'дней')}",
            85,
        )
    if created or done:
        diff = done - created
        if diff >= 3:
            ins.add("good", f"Список тает: закрыто на {diff} больше, чем появилось", 65)
        elif diff <= -3:
            ins.add("bad", f"Список растёт: появилось на {-diff} больше, чем закрыто", 65)
    if done >= 7:
        best_wd = max(range(7), key=lambda i: weekdays_count.get(i, 0))
        ins.add("neutral", f"Самый продуктивный день — {WEEKDAYS_FULL[best_wd]}", 40)
        peak = _peak_hours(hours_count)
        if peak:
            ins.add("neutral", f"Чаще всего задачи закрываются с {peak[0]}:00 до {peak[1]}:00", 35)
    if streak["current"] >= 3:
        n = streak["current"]
        ins.add("good", f"{n} {plural(n, 'день', 'дня', 'дней')} подряд с выполненными задачами", 75)
    if len(res_cur) >= 3:
        n = len(res_cur)
        ins.add("bad", f"Сроки переносились {n} {plural(n, 'раз', 'раза', 'раз')}", 55)
    if recurring["rate"] is not None and rec_due >= 5:
        tone = "good" if recurring["rate"] >= 80 else "bad" if recurring["rate"] < 50 else "neutral"
        ins.add(tone, f"Повторяющиеся задачи: выполнено {recurring['rate']:.0f} % по расписанию", 50)

    return {
        "period": period_dict(period),
        "totals": {
            "done": done,
            "prev_done": prev_done,
            "one_off": one_off_cur,
            "recurring": recurring_cur,
            "created": created,
            "prev_created": prev_created,
            "on_time_rate": on_time_rate,
            "prev_on_time_rate": prev_on_time_rate,
            "with_due": due_cur,
            "avg_per_day": round(done / period.days_elapsed, 1),
            "reschedules": len(res_cur),
            "prev_reschedules": res_prev,
        },
        "overdue": {"count": overdue_count, "items": overdue_items},
        "recurring_schedule": recurring,
        "series": series,
        "calendar": [{"date": d, "value": done_by_day.get(d, 0)} for d in period.days()],
        "weekdays": weekdays,
        "hours": hours,
        "categories": categories,
        "streak": streak,
        "reschedule_top": reschedule_top,
        "insights": ins.top(),
    }


def _peak_hours(hours: Counter) -> tuple[int, int] | None:
    """Самое плотное двухчасовое окно, если оно заметно выделяется."""
    total = sum(hours.values())
    if total < 7:
        return None
    best = max(range(24), key=lambda h: hours.get(h, 0) + hours.get((h + 1) % 24, 0))
    share = (hours.get(best, 0) + hours.get((best + 1) % 24, 0)) / total
    if share < 0.2:
        return None
    return best, (best + 2) % 24


def _streak(db: Session, account_id: int, today: date) -> dict:
    """Текущая и лучшая серия дней, когда выполнена хотя бы одна задача."""
    since = local_midnight(today - timedelta(days=STREAK_LOOKBACK))
    t_day = local_date(TaskModel.completed_at)
    o_day = local_date(TaskOccurrence.completed_at)
    days: set[date] = set()
    for (d,) in (
        db.query(t_day).filter(
            TaskModel.account_id == account_id,
            TaskModel.completed_at >= since,
            or_(TaskModel.status == "DONE", TaskModel.status == "ARCHIVED"),
        ).group_by(t_day).all()
    ):
        days.add(as_date(d))
    for (d,) in (
        db.query(o_day).filter(
            TaskOccurrence.account_id == account_id,
            TaskOccurrence.status == "DONE",
            TaskOccurrence.completed_at >= since,
        ).group_by(o_day).all()
    ):
        days.add(as_date(d))

    # Текущая: от сегодня (или вчера, если сегодня ещё ничего) назад.
    current = 0
    d = today if today in days else today - timedelta(days=1)
    while d in days:
        current += 1
        d -= timedelta(days=1)

    best = run = 0
    prev: date | None = None
    for d in sorted(days):
        run = run + 1 if prev is not None and d - prev == timedelta(days=1) else 1
        best = max(best, run)
        prev = d
    return {"current": current, "best": best}

