"""Период статистики и честное сравнение с прошлым.

Период — неделя (пн–вс), месяц, квартал или год; offset = 0 — текущий,
−1 — прошлый и т. д. Текущий период считается по сегодняшний день, а
сравнивается с тем же числом дней прошлого периода: 1–23 декабря против
1–23 ноября, а не против всего ноября — иначе любой незаконченный месяц
выглядел бы провалом.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

PeriodKind = Literal["week", "month", "quarter", "year"]

MONTHS_NOM = [
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
]
MONTHS_GEN = [
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
]
MONTHS_SHORT = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
WEEKDAYS_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
_ROMAN = ["I", "II", "III", "IV"]


def _add_months(d: date, n: int) -> date:
    """Первое число месяца через n месяцев от месяца даты d."""
    k = d.year * 12 + (d.month - 1) + n
    return date(k // 12, k % 12 + 1, 1)


def _bounds(kind: PeriodKind, today: date, offset: int) -> tuple[date, date]:
    """[начало, конец] периода (оба дня включительно)."""
    if kind == "week":
        start = today - timedelta(days=today.weekday()) + timedelta(weeks=offset)
        return start, start + timedelta(days=6)
    if kind == "month":
        start = _add_months(today, offset)
        return start, _add_months(start, 1) - timedelta(days=1)
    if kind == "quarter":
        q_start = date(today.year, (today.month - 1) // 3 * 3 + 1, 1)
        start = _add_months(q_start, 3 * offset)
        return start, _add_months(start, 3) - timedelta(days=1)
    start = date(today.year + offset, 1, 1)
    return start, date(start.year, 12, 31)


def _label(kind: PeriodKind, start: date, end: date) -> str:
    if kind == "week":
        if start.month == end.month:
            return f"{start.day}–{end.day} {MONTHS_GEN[end.month - 1]}"
        return f"{start.day} {MONTHS_SHORT[start.month - 1]} – {end.day} {MONTHS_SHORT[end.month - 1]}"
    if kind == "month":
        return f"{MONTHS_NOM[start.month - 1]} {start.year}"
    if kind == "quarter":
        return f"{_ROMAN[(start.month - 1) // 3]} квартал {start.year}"
    return str(start.year)


@dataclass(frozen=True)
class Period:
    kind: PeriodKind
    offset: int
    start: date
    end: date            # последний день периода
    to: date             # последний учтённый день: конец периода или сегодня
    prev_start: date
    prev_end: date
    prev_to: date        # конец сопоставимого отрезка прошлого периода
    label: str
    prev_label: str
    today: date

    @property
    def is_current(self) -> bool:
        return self.start <= self.today <= self.end

    @property
    def days_total(self) -> int:
        return (self.end - self.start).days + 1

    @property
    def days_elapsed(self) -> int:
        return (self.to - self.start).days + 1

    def days(self) -> list[date]:
        """Все учтённые дни периода (по сегодня)."""
        return [self.start + timedelta(days=k) for k in range(self.days_elapsed)]

    def all_days(self) -> list[date]:
        """Все дни периода, включая будущие."""
        return [self.start + timedelta(days=k) for k in range(self.days_total)]

    def buckets(self, upto: date | None = None) -> list[tuple[date, date, str]]:
        """Столбики графика: дни (неделя, месяц), недели (квартал), месяцы (год).

        Каждый — (начало, конец, подпись). upto обрезает будущее.
        """
        last = upto or self.end
        out: list[tuple[date, date, str]] = []
        if self.kind in ("week", "month"):
            d = self.start
            while d <= last:
                label = WEEKDAYS_SHORT[d.weekday()] if self.kind == "week" else str(d.day)
                out.append((d, d, label))
                d += timedelta(days=1)
        elif self.kind == "quarter":
            d = self.start
            while d <= last:
                e = min(d + timedelta(days=6 - d.weekday()), self.end)
                out.append((d, e, f"{d.day} {MONTHS_SHORT[d.month - 1]}"))
                d = e + timedelta(days=1)
        else:
            d = self.start
            while d <= last:
                e = _add_months(d, 1) - timedelta(days=1)
                out.append((d, e, MONTHS_SHORT[d.month - 1]))
                d = e + timedelta(days=1)
        return out

    def previous_full(self, n: int) -> list[tuple[date, date]]:
        """Границы n прошлых полных периодов (для «в среднем»)."""
        return [_bounds(self.kind, self.start, -k) for k in range(1, n + 1)]


def resolve_period(kind: PeriodKind, offset: int, today: date) -> Period:
    start, end = _bounds(kind, today, offset)
    to = min(end, today) if start <= today else end
    prev_start, prev_end = _bounds(kind, start, -1)
    prev_to = min(prev_start + (to - start), prev_end)
    return Period(
        kind=kind, offset=offset, start=start, end=end, to=to,
        prev_start=prev_start, prev_end=prev_end, prev_to=prev_to,
        label=_label(kind, start, end), prev_label=_label(kind, prev_start, prev_end),
        today=today,
    )


def as_date(value) -> date:
    """Дата из результата SQL: Postgres отдаёт date, SQLite — строку."""
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def pct_change(cur: float, prev: float) -> float | None:
    """Изменение в процентах; None, если сравнивать не с чем."""
    if not prev:
        return None
    return round((cur - prev) / abs(prev) * 100, 1)


def fmt_rub(x: float) -> str:
    return f"{round(x):,}".replace(",", "\u00a0") + "\u00a0₽"


def fmt_day(d: date) -> str:
    return f"{d.day} {MONTHS_GEN[d.month - 1]}"
