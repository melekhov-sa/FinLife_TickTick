"""Период статистики: границы, честное сравнение, подписи."""
from datetime import date

from app.application.stats.period import resolve_period

WED = date(2026, 12, 23)  # среда


def test_week_runs_monday_to_sunday_and_counts_up_to_today():
    p = resolve_period("week", 0, WED)
    assert (p.start, p.end, p.to) == (date(2026, 12, 21), date(2026, 12, 27), WED)
    # Сравниваем пн–ср с пн–ср прошлой недели.
    assert (p.prev_start, p.prev_to) == (date(2026, 12, 14), date(2026, 12, 16))
    assert p.label == "21–27 декабря"


def test_current_month_compares_with_the_same_days_of_the_last_month():
    p = resolve_period("month", 0, WED)
    assert (p.start, p.end, p.to) == (date(2026, 12, 1), date(2026, 12, 31), WED)
    assert (p.prev_start, p.prev_to) == (date(2026, 11, 1), date(2026, 11, 23))
    assert p.label == "Декабрь 2026"
    assert p.days_elapsed == 23 and p.days_total == 31


def test_past_month_compares_whole_with_whole_clipped_to_shorter_month():
    p = resolve_period("month", -1, date(2027, 4, 15))  # март целиком
    assert (p.start, p.to) == (date(2027, 3, 1), date(2027, 3, 31))
    # Февраль короче — сравниваем с ним целиком, а не залезаем в март.
    assert (p.prev_start, p.prev_to) == (date(2027, 2, 1), date(2027, 2, 28))
    assert not p.is_current


def test_quarter_and_year():
    q = resolve_period("quarter", 0, WED)
    assert (q.start, q.end) == (date(2026, 10, 1), date(2026, 12, 31))
    assert q.label == "IV квартал 2026"
    assert (q.prev_start, q.prev_end) == (date(2026, 7, 1), date(2026, 9, 30))
    y = resolve_period("year", -1, WED)
    assert (y.start, y.end, y.to) == (date(2025, 1, 1), date(2025, 12, 31), date(2025, 12, 31))
    assert y.label == "2025"


def test_offset_crosses_the_year_boundary():
    p = resolve_period("month", -12, WED)
    assert p.start == date(2025, 12, 1)
    w = resolve_period("week", -52, WED)
    assert w.start.weekday() == 0


def test_buckets_by_kind():
    assert len(resolve_period("month", 0, WED).buckets()) == 31
    assert [b[2] for b in resolve_period("week", 0, WED).buckets()][:3] == ["Пн", "Вт", "Ср"]
    year = resolve_period("year", 0, WED).buckets()
    assert len(year) == 12 and year[0][2] == "янв"
    quarter = resolve_period("quarter", 0, WED).buckets()
    assert quarter[0][0] == date(2026, 10, 1)
    assert quarter[-1][1] == date(2026, 12, 31)
    # Недели квартала идут подряд, без дыр
    for (_, e1, _), (s2, _, _) in zip(quarter, quarter[1:], strict=False):
        assert (s2 - e1).days == 1
