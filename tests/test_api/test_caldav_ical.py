"""Разбор срока задачи из CalDAV (DUE в VTODO).

«…Z» в конце — время UTC (RFC 5545). Срок задачи хранится в часах
пользователя, и раньше «Z» просто отрезали: 16:00Z ложилось как 16:00
вместо 19:00 по Москве.
"""
from datetime import date, time

from app.api.caldav.ical import parse_vtodo


def _vtodo(due_line: str) -> str:
    return (
        "BEGIN:VCALENDAR\r\nBEGIN:VTODO\r\nUID:x\r\nSUMMARY:Позвонить\r\n"
        f"{due_line}\r\nEND:VTODO\r\nEND:VCALENDAR\r\n"
    )


def _due(due_line: str):
    r = parse_vtodo(_vtodo(due_line))
    return r["due_date"], r.get("due_time"), r["due_kind"]


def test_utc_due_becomes_moscow_time():
    assert _due("DUE:20261223T160000Z") == (date(2026, 12, 23), time(19, 0), "DATETIME")


def test_late_utc_due_moves_to_next_moscow_day():
    assert _due("DUE:20261223T220000Z") == (date(2026, 12, 24), time(1, 0), "DATETIME")


def test_wall_time_due_is_taken_as_is():
    assert _due("DUE;TZID=Europe/Moscow:20261223T190000") == (date(2026, 12, 23), time(19, 0), "DATETIME")
    assert _due("DUE:20261223T190000") == (date(2026, 12, 23), time(19, 0), "DATETIME")


def test_date_only_due():
    assert _due("DUE;VALUE=DATE:20261223") == (date(2026, 12, 23), None, "DATE")
