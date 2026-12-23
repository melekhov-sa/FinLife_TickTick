"""Разбор полей запроса: кривое значение — 400 с понятным текстом, не 500.

Формы присылают даты, время и суммы строками. Разбирать их здесь, а не
голым date.fromisoformat / Decimal(...): те бросают ValueError или
InvalidOperation, сервер отвечает 500, и человек видит «Не удалось»
вместо причины. Страж — tests/test_api/test_bad_input.py.
"""
from datetime import date, time
from decimal import Decimal, InvalidOperation

from fastapi import HTTPException


def bad_input(detail: str) -> HTTPException:
    """Отказ из-за ввода: raise bad_input("Понятная причина")."""
    return HTTPException(status_code=400, detail=detail)


def parse_date(value: str | None, what: str = "дата") -> date | None:
    """«ГГГГ-ММ-ДД» → date; пусто → None."""
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise bad_input(f"Неверная дата ({what}): нужен формат ГГГГ-ММ-ДД") from None


def parse_time(value: str | None, what: str = "время") -> time | None:
    """«ЧЧ:ММ» или «ЧЧ:ММ:СС» → time; пусто → None."""
    if not value:
        return None
    try:
        return time.fromisoformat(value)
    except (TypeError, ValueError):
        raise bad_input(f"Неверное время ({what}): нужен формат ЧЧ:ММ") from None


def parse_amount(value, what: str = "сумма") -> Decimal:
    """Сумма из строки или числа («1 234,50» тоже); не число → 400."""
    text = str(value).replace(" ", "").replace("\u00a0", "").replace(",", ".")
    try:
        amount = Decimal(text)
    except (InvalidOperation, ValueError):
        raise bad_input(f"Неверная сумма ({what})") from None
    if not amount.is_finite():
        raise bad_input(f"Неверная сумма ({what})")
    return amount


def parse_month(value: str | None, what: str = "месяц") -> date | None:
    """«ГГГГ-ММ» → первое число месяца; пусто → None."""
    if not value:
        return None
    try:
        year, month = value.split("-")
        if len(year) != 4 or len(month) != 2:
            raise ValueError(value)
        return date(int(year), int(month), 1)
    except (TypeError, ValueError):
        raise bad_input(f"Неверный месяц ({what}): нужен формат ГГГГ-ММ") from None
