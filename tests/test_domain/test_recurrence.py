"""Расчёт дат повторений (app/domain/recurrence.py) — чистые функции.

На нём стоят привычки, события, шаблоны задач и плановые операции.
Раньше проверялся только косвенно, через них.
"""
from datetime import date

import pytest

from app.domain.recurrence import (
    RuleSpec, generate_occurrence_dates, parse_by_weekday, parse_dates_json,
    rule_spec_from_db, shift_by_freq,
)

MO, TU, WE, TH, FR, SA, SU = range(7)


def _rule(freq, start, **kw) -> RuleSpec:
    base = dict(
        freq=freq, interval=1, start_date=start, until_date=None, count=None,
        by_weekday=None, by_monthday=None, monthday_clip_to_last_day=False,
        by_month=None, by_monthday_for_year=None, dates=None,
    )
    base.update(kw)
    return RuleSpec(**base)


def _gen(rule, ws, we):
    return generate_occurrence_dates(rule, ws, we)


class TestDaily:
    def test_every_other_day_inside_window(self):
        r = _rule("DAILY", date(2026, 3, 1), interval=2)
        assert _gen(r, date(2026, 3, 4), date(2026, 3, 10)) == [
            date(2026, 3, 5), date(2026, 3, 7), date(2026, 3, 9),
        ]

    def test_interval_days_is_the_same(self):
        r = _rule("INTERVAL_DAYS", date(2026, 3, 1), interval=10)
        assert _gen(r, date(2026, 3, 1), date(2026, 3, 31)) == [
            date(2026, 3, 1), date(2026, 3, 11), date(2026, 3, 21), date(2026, 3, 31),
        ]

    def test_until_date_is_inclusive(self):
        r = _rule("DAILY", date(2026, 3, 1), until_date=date(2026, 3, 3))
        assert _gen(r, date(2026, 3, 1), date(2026, 3, 31)) == [
            date(2026, 3, 1), date(2026, 3, 2), date(2026, 3, 3),
        ]

    def test_nothing_before_start(self):
        r = _rule("DAILY", date(2026, 3, 10))
        assert _gen(r, date(2026, 3, 1), date(2026, 3, 9)) == []


class TestWeekly:
    def test_chosen_weekdays(self):
        # 2026-03-02 — понедельник
        r = _rule("WEEKLY", date(2026, 3, 2), by_weekday={MO, TH})
        assert _gen(r, date(2026, 3, 1), date(2026, 3, 15)) == [
            date(2026, 3, 2), date(2026, 3, 5), date(2026, 3, 9), date(2026, 3, 12),
        ]

    def test_every_other_week_counts_from_start_week(self):
        r = _rule("WEEKLY", date(2026, 3, 4), interval=2, by_weekday={MO, FR})  # старт в среду
        assert _gen(r, date(2026, 3, 1), date(2026, 3, 31)) == [
            # пн 2 марта раньше старта — не в счёт; через неделю — пропуск
            date(2026, 3, 6), date(2026, 3, 16), date(2026, 3, 20), date(2026, 3, 30),
        ]


class TestMonthly:
    def test_31st_clipped_to_last_day(self):
        r = _rule("MONTHLY", date(2026, 1, 31), by_monthday=31, monthday_clip_to_last_day=True)
        assert _gen(r, date(2026, 1, 1), date(2026, 4, 30)) == [
            date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30),
        ]

    def test_31st_without_clip_skips_short_months(self):
        r = _rule("MONTHLY", date(2026, 1, 31), by_monthday=31)
        assert _gen(r, date(2026, 1, 1), date(2026, 5, 31)) == [
            date(2026, 1, 31), date(2026, 3, 31), date(2026, 5, 31),
        ]

    def test_every_quarter(self):
        r = _rule("MONTHLY", date(2026, 1, 15), interval=3, by_monthday=15)
        assert _gen(r, date(2026, 1, 1), date(2026, 12, 31)) == [
            date(2026, 1, 15), date(2026, 4, 15), date(2026, 7, 15), date(2026, 10, 15),
        ]

    def test_day_before_start_in_first_month_is_skipped(self):
        r = _rule("MONTHLY", date(2026, 1, 20), by_monthday=10)
        assert _gen(r, date(2026, 1, 1), date(2026, 3, 31)) == [date(2026, 2, 10), date(2026, 3, 10)]


class TestYearly:
    def test_feb_29_falls_back_to_28_in_common_years(self):
        r = _rule("YEARLY", date(2024, 2, 29), by_month=2, by_monthday_for_year=29)
        assert _gen(r, date(2024, 1, 1), date(2028, 12, 31)) == [
            date(2024, 2, 29), date(2025, 2, 28), date(2026, 2, 28), date(2027, 2, 28), date(2028, 2, 29),
        ]

    def test_from_db_row_takes_month_and_day_from_start(self):
        class Row:
            freq, interval, start_date = "YEARLY", 1, date(2026, 6, 12)
            until_date = count = by_weekday = by_monthday = None
            monthday_clip_to_last_day = False
            by_month = by_monthday_for_year = dates_json = None

        spec = rule_spec_from_db(Row())
        assert (spec.by_month, spec.by_monthday_for_year) == (6, 12)
        assert _gen(spec, date(2026, 1, 1), date(2027, 12, 31)) == [date(2026, 6, 12), date(2027, 6, 12)]


class TestOnetimeAndMultiDate:
    def test_onetime_only_its_day(self):
        r = _rule("ONETIME", date(2026, 3, 5))
        assert _gen(r, date(2026, 3, 1), date(2026, 3, 31)) == [date(2026, 3, 5)]
        assert _gen(r, date(2026, 3, 6), date(2026, 3, 31)) == []

    def test_multi_date_filters_sorts_and_dedups(self):
        r = _rule(
            "MULTI_DATE", date(2026, 3, 2), until_date=date(2026, 3, 20),
            dates=[date(2026, 3, 15), date(2026, 3, 1), date(2026, 3, 5), date(2026, 3, 5), date(2026, 3, 25)],
        )
        # 1 марта — раньше старта, 25-го — после until
        assert _gen(r, date(2026, 3, 1), date(2026, 3, 31)) == [date(2026, 3, 5), date(2026, 3, 15)]


class TestCountFromStart:
    """«N раз» считается от начала правила, а не от начала окна.

    Окно почти всегда начинается позже старта (сегодня, текущий месяц), и
    без этого правило «5 раз» в каждом новом окне давало бы новые 5 дат.
    """

    def test_daily(self):
        r = _rule("DAILY", date(2026, 1, 1), count=5)   # 1–5 января
        assert _gen(r, date(2026, 1, 4), date(2026, 1, 31)) == [date(2026, 1, 4), date(2026, 1, 5)]

    def test_weekly(self):
        r = _rule("WEEKLY", date(2026, 3, 2), count=3, by_weekday={MO, TH})  # 2, 5, 9 марта
        assert _gen(r, date(2026, 3, 4), date(2026, 3, 31)) == [date(2026, 3, 5), date(2026, 3, 9)]

    def test_monthly(self):
        r = _rule("MONTHLY", date(2026, 1, 10), count=3, by_monthday=10)  # янв–март
        assert _gen(r, date(2026, 3, 1), date(2026, 12, 31)) == [date(2026, 3, 10)]

    def test_yearly(self):
        r = _rule("YEARLY", date(2026, 5, 9), count=2, by_month=5, by_monthday_for_year=9)
        assert _gen(r, date(2027, 1, 1), date(2030, 12, 31)) == [date(2027, 5, 9)]

    def test_multi_date(self):
        ds = [date(2026, 3, d) for d in (1, 5, 10, 15)]
        r = _rule("MULTI_DATE", date(2026, 3, 1), count=2, dates=ds)   # 1 и 5 марта
        assert _gen(r, date(2026, 3, 3), date(2026, 3, 31)) == [date(2026, 3, 5)]

    def test_window_after_last_occurrence_is_empty(self):
        r = _rule("DAILY", date(2026, 1, 1), count=5)
        assert _gen(r, date(2026, 2, 1), date(2026, 2, 28)) == []

    def test_window_from_start_unchanged(self):
        r = _rule("DAILY", date(2026, 1, 1), count=3)
        assert _gen(r, date(2026, 1, 1), date(2026, 1, 31)) == [date(2026, 1, d) for d in (1, 2, 3)]


class TestValidation:
    @pytest.mark.parametrize("rule,ws,we", [
        (_rule("DAILY", date(2026, 1, 1), interval=0), date(2026, 1, 1), date(2026, 1, 2)),
        (_rule("DAILY", date(2026, 1, 1)), date(2026, 1, 2), date(2026, 1, 1)),
        (_rule("HOURLY", date(2026, 1, 1)), date(2026, 1, 1), date(2026, 1, 2)),
        (_rule("DAILY", date(2026, 1, 1), count=0), date(2026, 1, 1), date(2026, 1, 2)),
        (_rule("WEEKLY", date(2026, 1, 1)), date(2026, 1, 1), date(2026, 1, 2)),
        (_rule("MONTHLY", date(2026, 1, 1)), date(2026, 1, 1), date(2026, 1, 2)),
        (_rule("YEARLY", date(2026, 1, 1), by_month=1), date(2026, 1, 1), date(2026, 1, 2)),
        (_rule("MULTI_DATE", date(2026, 1, 1)), date(2026, 1, 1), date(2026, 1, 2)),
    ], ids=["interval0", "window-reversed", "bad-freq", "count0", "weekly-no-days",
            "monthly-no-day", "yearly-no-day", "multi-no-dates"])
    def test_bad_rule_raises(self, rule, ws, we):
        with pytest.raises(ValueError):
            _gen(rule, ws, we)


class TestShiftByFreq:
    @pytest.mark.parametrize("d,freq,n,expected", [
        (date(2026, 1, 31), "MONTHLY", 1, date(2026, 2, 28)),
        (date(2024, 2, 29), "YEARLY", 1, date(2025, 2, 28)),
        (date(2026, 1, 30), "DAILY", 3, date(2026, 2, 2)),
        (date(2026, 1, 1), "WEEKLY", 2, date(2026, 1, 15)),
        (date(2026, 11, 15), "MONTHLY", 3, date(2027, 2, 15)),
    ])
    def test_calendar_shift(self, d, freq, n, expected):
        assert shift_by_freq(d, freq, n) == expected

    @pytest.mark.parametrize("freq,n", [("ONETIME", 1), ("MULTI_DATE", 1), ("DAILY", 0)])
    def test_unmeasurable_raises(self, freq, n):
        with pytest.raises(ValueError):
            shift_by_freq(date(2026, 1, 1), freq, n)


class TestParsers:
    def test_weekdays(self):
        assert parse_by_weekday(" mo, Fr ,xx") == {MO, FR}
        assert parse_by_weekday("") is None
        assert parse_by_weekday("XX") is None

    def test_dates_json(self):
        assert parse_dates_json('["2026-03-05T10:00:00", "2026-03-01", "2026-03-05"]') == [
            date(2026, 3, 1), date(2026, 3, 5),
        ]
        assert parse_dates_json("  ") is None

    @pytest.mark.parametrize("raw", ["{не json", '{"a": 1}', "[20260301]"])
    def test_bad_dates_json_raises(self, raw):
        with pytest.raises(ValueError):
            parse_dates_json(raw)
