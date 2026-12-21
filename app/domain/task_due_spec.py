"""
Task DueSpec and ReminderSpec domain validation.

DueSpec modes:
  NONE     - no deadline
  DATE     - date-only deadline
  DATETIME - date + time deadline
  WINDOW   - date + start_time..end_time window

ReminderSpec rules:
  - Only allowed when due_kind in (DATETIME, WINDOW)
  - offset_minutes must be <= 0 (at or before due time)
  - Max 5 reminders per task
"""
from typing import Any

VALID_DUE_KINDS = {"NONE", "DATE", "DATETIME", "WINDOW"}
MAX_REMINDERS_PER_TASK = 5


class DueSpecValidationError(ValueError):
    pass


def default_due_to_today(
    due_kind: str,
    due_date: str | None,
    today: str,
) -> tuple[str, str | None]:
    """Задача без даты становится задачей на сегодня.

    Бездатная задача выпадает из всего планирования разом: её нет ни в
    «Сегодня», ни в неделе, ни в просрочке, ей нельзя поставить
    напоминание — она просто копится в списке. Поэтому NONE на входе
    больше не создаётся: дату подставляем сами.

    Режим NONE сохранён в VALID_DUE_KINDS намеренно — задачи, заведённые
    до этого правила, остаются как есть и должны проходить валидацию.
    """
    if due_kind == "NONE":
        return "DATE", today
    if not due_date:
        # Тип срока дату требует, а её нет. Подставляем сегодня, а не
        # падаем 400-й: время (DATETIME/WINDOW) при этом сохраняется.
        return due_kind, today
    return due_kind, due_date


class ReminderSpecValidationError(ValueError):
    pass


def normalize_due_spec(
    due_kind: str,
    due_date: str | None,
    due_time: str | None,
    due_start_time: str | None,
    due_end_time: str | None,
) -> tuple[str, str | None, str | None, str | None, str | None]:
    """Normalize DueSpec: when kind is NONE, clear all other fields."""
    if due_kind == "NONE":
        return due_kind, None, None, None, None
    return due_kind, due_date, due_time, due_start_time, due_end_time


def validate_due_spec(
    due_kind: str,
    due_date: str | None,
    due_time: str | None,
    due_start_time: str | None,
    due_end_time: str | None,
) -> None:
    """Validate DueSpec invariants. Raises DueSpecValidationError on failure."""
    if due_kind not in VALID_DUE_KINDS:
        raise DueSpecValidationError(f"Неверный тип срока: {due_kind}")

    if due_kind == "NONE":
        if any([due_date, due_time, due_start_time, due_end_time]):
            raise DueSpecValidationError("Для типа NONE все поля срока должны быть пустыми")

    elif due_kind == "DATE":
        if not due_date:
            raise DueSpecValidationError("Для типа DATE обязательна дата")
        if any([due_time, due_start_time, due_end_time]):
            raise DueSpecValidationError("Для типа DATE время должно быть пустым")

    elif due_kind == "DATETIME":
        if not due_date:
            raise DueSpecValidationError("Для типа DATETIME обязательна дата")
        if not due_time:
            raise DueSpecValidationError("Для типа DATETIME обязательно время")
        if any([due_start_time, due_end_time]):
            raise DueSpecValidationError("Для типа DATETIME окно времени должно быть пустым")

    elif due_kind == "WINDOW":
        if not due_date:
            raise DueSpecValidationError("Для типа WINDOW обязательна дата")
        if not due_start_time:
            raise DueSpecValidationError("Для типа WINDOW обязательно время начала")
        if not due_end_time:
            raise DueSpecValidationError("Для типа WINDOW обязательно время конца")
        if due_time:
            raise DueSpecValidationError("Для типа WINDOW поле due_time должно быть пустым")
        if due_start_time >= due_end_time:
            raise DueSpecValidationError("Время начала окна должно быть раньше времени конца")


def validate_reminders(
    due_kind: str,
    reminders: list[dict[str, Any]],
) -> None:
    """Validate ReminderSpec invariants.

    - OFFSET kind: offset_minutes <= 0, for DATETIME/WINDOW tasks.
    - FIXED_TIME kind: fixed_time HH:MM, for DATE-only tasks.
    """
    if reminders and due_kind == "NONE":
        raise ReminderSpecValidationError("Напоминания недоступны для задач без даты")

    if len(reminders) > MAX_REMINDERS_PER_TASK:
        raise ReminderSpecValidationError(
            f"Максимум {MAX_REMINDERS_PER_TASK} напоминаний на задачу"
        )

    seen_keys: set[tuple[str, Any]] = set()
    for rem in reminders:
        kind = rem.get("reminder_kind", "OFFSET")
        if kind == "FIXED_TIME":
            if due_kind != "DATE":
                raise ReminderSpecValidationError(
                    "Напоминания с фиксированным временем — только для задач с датой без времени"
                )
            ft = rem.get("fixed_time")
            if not ft or not isinstance(ft, str):
                raise ReminderSpecValidationError("fixed_time обязателен (HH:MM)")
            key: tuple[str, Any] = ("FIXED_TIME", ft)
        else:
            if due_kind not in ("DATETIME", "WINDOW"):
                raise ReminderSpecValidationError(
                    "Offset-напоминания доступны только для DATETIME и WINDOW"
                )
            offset = rem.get("offset_minutes")
            if offset is None:
                raise ReminderSpecValidationError("offset_minutes обязателен")
            if not isinstance(offset, int):
                raise ReminderSpecValidationError("offset_minutes должен быть целым числом")
            if offset > 0:
                raise ReminderSpecValidationError(
                    "offset_minutes должен быть <= 0 (в момент срока или до него)"
                )
            key = ("OFFSET", offset)

        if key in seen_keys:
            raise ReminderSpecValidationError(f"Дублирующее напоминание: {key}")
        seen_keys.add(key)
