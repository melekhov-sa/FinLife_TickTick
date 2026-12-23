"""Статистика событий календаря за период.

События планируются заранее, поэтому период показывается целиком —
вместе с ещё не наступившими днями. Сравнение с прошлым — по тому же
отрезку, что и в остальных разделах. Отменённые повторы и удалённые
события не считаются.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.application.stats.common import Insights, period_dict, plural, than_before
from app.application.stats.period import WEEKDAYS_SHORT, Period, fmt_day, pct_change
from app.infrastructure.db.models import CalendarEventModel, EventOccurrenceModel, WorkCategory

UPCOMING_DAYS = 30
BIRTHDAY_DAYS = 60


def _occurrences(db: Session, account_id: int, a: date, b: date):
    return (
        db.query(EventOccurrenceModel, CalendarEventModel)
        .join(
            CalendarEventModel,
            (CalendarEventModel.event_id == EventOccurrenceModel.event_id)
            & (CalendarEventModel.account_id == EventOccurrenceModel.account_id),
        )
        .filter(
            EventOccurrenceModel.account_id == account_id,
            CalendarEventModel.is_active == True,  # noqa: E712
            EventOccurrenceModel.start_date >= a,
            EventOccurrenceModel.start_date <= b,
        )
        .order_by(EventOccurrenceModel.start_date, EventOccurrenceModel.start_time, EventOccurrenceModel.id)
        .all()
    )


def event_stats(db: Session, account_id: int, period: Period) -> dict:
    today = period.today
    lo = min(period.prev_start, period.start)
    hi = max(period.end, today + timedelta(days=BIRTHDAY_DAYS))
    rows = _occurrences(db, account_id, lo, hi)

    cur = [(o, e) for o, e in rows if period.start <= o.start_date <= period.end and not o.is_cancelled]
    cancelled = sum(
        1 for o, _ in rows if period.start <= o.start_date <= period.end and o.is_cancelled
    )
    # Сравнение — только наступившая часть периода с тем же отрезком прошлого.
    cur_cmp = sum(1 for o, _ in cur if o.start_date <= period.to)
    prev_cmp = sum(
        1 for o, _ in rows
        if period.prev_start <= o.start_date <= period.prev_to and not o.is_cancelled
    )
    past = [(o, e) for o, e in cur if o.start_date <= today]
    upcoming_in_period = len(cur) - len(past)
    completed = sum(1 for o, _ in cur if o.is_completed)

    by_day = Counter(o.start_date for o, _ in cur)
    series = [
        {
            "label": label,
            "start": a,
            "end": b,
            "count": sum(n for d, n in by_day.items() if a <= d <= b),
            "future": a > today,
        }
        for a, b, label in period.buckets()
    ]
    wd = Counter(d.weekday() for d in by_day.elements())
    weekdays = [{"day": WEEKDAYS_SHORT[i], "count": wd.get(i, 0)} for i in range(7)]
    elapsed_days = period.days()
    free_days = sum(1 for d in elapsed_days if not by_day.get(d))

    # ── По категориям ─────────────────────────────────────────────────────────
    cat_count = Counter(e.category_id for _, e in cur)
    cat_ids = {e.category_id for _, e in rows if e.category_id is not None}
    cats: dict[int, WorkCategory] = {}
    if cat_ids:
        cats = {
            c.category_id: c for c in db.query(WorkCategory).filter(
                WorkCategory.account_id == account_id,
                WorkCategory.category_id.in_(cat_ids),
            ).all()
        }
    total = len(cur)
    categories = []
    for cid, n in cat_count.most_common():
        c = cats.get(cid)
        categories.append({
            "id": cid,
            "title": c.title if c else "Без категории",
            "emoji": c.emoji if c else None,
            "count": n,
            "share": round(n / total * 100, 1) if total else 0.0,
        })

    # ── Ближайшие события и дни рождения ─────────────────────────────────────
    def item(o: EventOccurrenceModel, e: CalendarEventModel) -> dict:
        c = cats.get(e.category_id)
        age = o.start_date.year - e.birth_year if e.birth_year else None
        return {
            "event_id": e.event_id,
            "title": e.title,
            "date": o.start_date,
            "time": o.start_time.strftime("%H:%M") if o.start_time else None,
            "days_until": (o.start_date - today).days,
            "emoji": c.emoji if c else None,
            "birthday_age": age,
        }

    live = [(o, e) for o, e in rows if not o.is_cancelled and o.start_date >= today]
    upcoming = [
        item(o, e) for o, e in live
        if o.start_date <= today + timedelta(days=UPCOMING_DAYS) and not o.is_completed
    ][:8]
    birthdays = [
        item(o, e) for o, e in live
        if e.birth_year and o.start_date <= today + timedelta(days=BIRTHDAY_DAYS)
    ][:6]

    # ── Наблюдения ────────────────────────────────────────────────────────────
    ins = Insights()
    ch = pct_change(cur_cmp, prev_cmp)
    if ch is not None and abs(ch) >= 15 and abs(cur_cmp - prev_cmp) >= 2:
        word = "больше" if ch > 0 else "меньше"
        ins.add("neutral", f"Событий на {abs(ch):.0f} % {word}, {than_before(period)}", 70)
    if by_day:
        busiest = max(by_day, key=lambda d: (by_day[d], -d.toordinal()))
        if by_day[busiest] >= 2:
            n = by_day[busiest]
            ins.add("neutral", f"Самый насыщенный день — {fmt_day(busiest)}: "
                               f"{n} {plural(n, 'событие', 'события', 'событий')}", 60)
    if upcoming:
        u = upcoming[0]
        when = "сегодня" if u["days_until"] == 0 else "завтра" if u["days_until"] == 1 else \
            f"через {u['days_until']} {plural(u['days_until'], 'день', 'дня', 'дней')}"
        ins.add("neutral", f"Ближайшее — «{u['title']}» {when}", 80)
    if birthdays:
        b = birthdays[0]
        age = f" ({b['birthday_age']})" if b["birthday_age"] else ""
        ins.add("good", f"Скоро день рождения: {b['title']}{age} — {fmt_day(b['date'])}", 85)
    if categories and total >= 3:
        c = categories[0]
        ins.add("neutral", f"Больше всего событий — «{c['title']}»: {c['share']:.0f} %", 45)
    if cancelled:
        ins.add("neutral", f"Отменено {cancelled} {plural(cancelled, 'событие', 'события', 'событий')}", 30)
    if elapsed_days and free_days >= len(elapsed_days) * 0.6 and len(elapsed_days) >= 5:
        ins.add("neutral", f"{free_days} {plural(free_days, 'день', 'дня', 'дней')} без событий", 25)

    return {
        "period": period_dict(period),
        "totals": {
            "total": total,
            "past": len(past),
            "upcoming": upcoming_in_period,
            "completed": completed,
            "cancelled": cancelled,
            "compared": cur_cmp,
            "prev_compared": prev_cmp,
            "free_days": free_days,
        },
        "series": series,
        "calendar": [{"date": d, "value": by_day.get(d, 0)} for d in period.all_days()],
        "weekdays": weekdays,
        "categories": categories,
        "upcoming": upcoming,
        "birthdays": birthdays,
        "insights": ins.top(),
    }
