"""Статистика привычек за период.

Выполнение = выполненные / (выполненные + пропущенные без отметки).
«Пропустить» (SKIPPED) — осознанный пропуск: он не портит процент и
считается отдельно. Сегодняшние ещё не отмеченные не считаются пропуском —
день не закончился.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from sqlalchemy.orm import Session

from app.application.stats.common import Insights, period_dict, plural, than_before
from app.application.stats.period import WEEKDAYS_SHORT, Period
from app.infrastructure.db.models import HabitModel, HabitOccurrence, WorkCategory

WEEKDAYS_ACC = ["понедельникам", "вторникам", "средам", "четвергам", "пятницам", "субботам", "воскресеньям"]


class _Tally:
    __slots__ = ("done", "missed", "skipped")

    def __init__(self):
        self.done = self.missed = self.skipped = 0

    @property
    def due(self) -> int:
        return self.done + self.missed

    @property
    def rate(self) -> float | None:
        return round(self.done / self.due * 100, 1) if self.due else None


def habit_stats(db: Session, account_id: int, period: Period) -> dict:
    today = period.today
    lo = min(period.prev_start, period.start)
    occ = (
        db.query(HabitOccurrence.habit_id, HabitOccurrence.scheduled_date, HabitOccurrence.status)
        .filter(
            HabitOccurrence.account_id == account_id,
            HabitOccurrence.scheduled_date >= lo,
            HabitOccurrence.scheduled_date <= period.to,
        )
        .all()
    )

    def bump(t: _Tally, d: date, status: str) -> None:
        if status == "DONE":
            t.done += 1
        elif status == "SKIPPED":
            t.skipped += 1
        elif d < today:
            t.missed += 1

    total, prev = _Tally(), _Tally()
    per_habit: dict[int, _Tally] = defaultdict(_Tally)
    per_habit_prev: dict[int, _Tally] = defaultdict(_Tally)
    per_day: dict[date, _Tally] = defaultdict(_Tally)
    per_wd: dict[int, _Tally] = defaultdict(_Tally)
    for habit_id, d, status in occ:
        if period.start <= d <= period.to:
            for t in (total, per_habit[habit_id], per_day[d], per_wd[d.weekday()]):
                bump(t, d, status)
        elif period.prev_start <= d <= period.prev_to:
            bump(prev, d, status)
            bump(per_habit_prev[habit_id], d, status)

    habit_ids = set(per_habit)
    habits = {}
    if habit_ids:
        habits = {
            h.habit_id: h for h in db.query(HabitModel).filter(
                HabitModel.account_id == account_id, HabitModel.habit_id.in_(habit_ids),
            ).all()
        }
    cat_ids = {h.category_id for h in habits.values() if h.category_id is not None}
    cats = {}
    if cat_ids:
        cats = {
            c.category_id: c for c in db.query(WorkCategory).filter(
                WorkCategory.account_id == account_id, WorkCategory.category_id.in_(cat_ids),
            ).all()
        }

    items = []
    for hid, t in per_habit.items():
        h = habits.get(hid)
        if h is None:
            continue
        cat = cats.get(h.category_id) if h.category_id is not None else None
        items.append({
            "habit_id": hid,
            "title": h.title,
            "emoji": cat.emoji if cat else None,
            "done": t.done,
            "due": t.due,
            "skipped": t.skipped,
            "rate": t.rate,
            "prev_rate": per_habit_prev[hid].rate if hid in per_habit_prev else None,
            "current_streak": h.current_streak or 0,
            "best_streak": h.best_streak or 0,
            "archived": bool(h.is_archived),
        })
    items.sort(key=lambda x: (x["archived"], -(x["rate"] or -1), x["title"]))

    days = period.days()
    calendar = [
        {"date": d, "value": per_day[d].done if d in per_day else 0,
         "due": per_day[d].due if d in per_day else 0,
         "rate": per_day[d].rate if d in per_day else None}
        for d in days
    ]
    perfect_days = sum(1 for d in days if d in per_day and per_day[d].due and not per_day[d].missed)

    series = []
    for a, b, label in period.buckets():
        t = _Tally()
        if a <= period.to:
            for d, dt in per_day.items():
                if a <= d <= b:
                    t.done += dt.done
                    t.missed += dt.missed
        series.append({
            "label": label, "start": a, "end": b,
            "rate": t.rate if a <= period.to else None,
            "done": t.done if a <= period.to else None,
        })
    weekdays = [
        {"day": WEEKDAYS_SHORT[i], "rate": per_wd[i].rate if i in per_wd else None}
        for i in range(7)
    ]

    # ── Наблюдения ────────────────────────────────────────────────────────────
    ins = Insights()
    if total.rate is not None and prev.rate is not None:
        diff = total.rate - prev.rate
        if abs(diff) >= 3:
            word = "лучше" if diff > 0 else "хуже"
            ins.add("good" if diff > 0 else "bad",
                    f"Выполнение {total.rate:.0f} % — на {abs(diff):.0f} п.п. {word}, {than_before(period)}", 90)
    elif total.rate is not None:
        ins.add("neutral", f"Выполнение привычек — {total.rate:.0f} %", 60)
    rated = [i for i in items if i["rate"] is not None and i["due"] >= 3 and not i["archived"]]
    if len(rated) >= 2:
        best = max(rated, key=lambda i: i["rate"])
        worst = min(rated, key=lambda i: i["rate"])
        if best["rate"] >= 70:
            ins.add("good", f"Лучше всего держится «{best['title']}»: {best['rate']:.0f} %", 70)
        if worst["rate"] < 60 and worst is not best:
            ins.add("bad", f"Чаще всего пропускается «{worst['title']}»: {worst['rate']:.0f} %", 75)
    streaky = [i for i in items if not i["archived"] and i["current_streak"] >= 3]
    if streaky:
        s = max(streaky, key=lambda i: i["current_streak"])
        n = s["current_streak"]
        ins.add("good", f"«{s['title']}» — {n} {plural(n, 'день', 'дня', 'дней')} подряд", 65)
    if perfect_days >= 2:
        ins.add("good", f"{perfect_days} {plural(perfect_days, 'идеальный день', 'идеальных дня', 'идеальных дней')} — "
                        "все привычки выполнены", 55)
    rated_wd = [i for i in range(7) if i in per_wd and per_wd[i].due >= 2]
    if len(rated_wd) >= 5:
        worst_wd = min(rated_wd, key=lambda i: per_wd[i].rate or 0)
        best_wd = max(rated_wd, key=lambda i: per_wd[i].rate or 0)
        if (per_wd[best_wd].rate or 0) - (per_wd[worst_wd].rate or 0) >= 20:
            ins.add("neutral", f"Хуже всего привычки идут по {WEEKDAYS_ACC[worst_wd]}", 40)

    return {
        "period": period_dict(period),
        "totals": {
            "rate": total.rate,
            "prev_rate": prev.rate,
            "done": total.done,
            "missed": total.missed,
            "skipped": total.skipped,
            "perfect_days": perfect_days,
            "habits": len([i for i in items if not i["archived"]]),
        },
        "habits": items,
        "series": series,
        "calendar": calendar,
        "weekdays": weekdays,
        "insights": ins.top(),
    }
