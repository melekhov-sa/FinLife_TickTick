"""
Вечернее напоминание «серия привычки под угрозой».

Планировщик зовёт задачу каждый час с 18:00 до 23:00 по Москве. Напоминание
уходит один раз за вечер — в первый запуск, когда есть что сказать;
остальные запуски только догоняют пропущенное (перезапуск, деплой).

Под угрозой — привычка, у которой идёт серия (current_streak > 0), она не
в архиве, а сегодняшнее выполнение ещё не отмечено (ни «сделано», ни
«пропуск»). Доставка — как у остальных напоминаний: телеграм, а если он
не дошёл — push. Вид «habit_streak» выключается в настройках уведомлений.

Раньше задача падала с первого запуска: искала пользователей по
User.is_active, а такого поля нет.
"""
import logging
from datetime import date

from sqlalchemy.orm import Session

from app.application.notify import VIA_NONE, deliver
from app.infrastructure.db.models import (
    HabitModel, HabitOccurrence, ReminderDeliveryModel, UserNotificationSettings,
)
from app.infrastructure.telegram import get_pref
from app.utils.clock import local_midnight, today_local

logger = logging.getLogger(__name__)

KIND = "habit_streak"
_DAILY = 0  # entity_id отметки: одно напоминание на пользователя в день


def dispatch_habit_streak_reminders(db: Session) -> int:
    """Напомнить всем, у кого сегодня под угрозой серия. Возвращает число доставок."""
    today = today_local()
    at_risk = _at_risk_by_user(db, today)
    sent = 0
    for user_id, habits in at_risk.items():
        try:
            if _remind_user(db, user_id, today, habits):
                sent += 1
        except Exception:
            db.rollback()
            logger.exception("habit_streak_reminder failed for user_id=%s", user_id)
    return sent


def _at_risk_by_user(db: Session, today: date) -> dict[int, list[tuple[str, int]]]:
    """{account_id: [(название, серия)]} — одним запросом на всех."""
    rows = (
        db.query(HabitOccurrence.account_id, HabitModel.title, HabitModel.current_streak)
        .join(
            HabitModel,
            (HabitModel.habit_id == HabitOccurrence.habit_id)
            & (HabitModel.account_id == HabitOccurrence.account_id),
        )
        .filter(
            HabitOccurrence.scheduled_date == today,
            HabitOccurrence.status == "ACTIVE",
            HabitModel.is_archived == False,  # noqa: E712
            HabitModel.current_streak > 0,
        )
        .order_by(HabitOccurrence.account_id, HabitModel.current_streak.desc(), HabitModel.title)
        .all()
    )
    result: dict[int, list[tuple[str, int]]] = {}
    for account_id, title, streak in rows:
        result.setdefault(account_id, []).append((title, streak))
    return result


def _remind_user(db: Session, user_id: int, today: date, at_risk: list[tuple[str, int]]) -> bool:
    if _already_sent(db, user_id, today) or not _kind_enabled(db, user_id):
        return False

    title, body = _message(at_risk)
    if deliver(db, user_id, kind=KIND, title=title, body=body, url="/habits") == VIA_NONE:
        # Ни один канал не доставил — следующий запуск попробует снова.
        return False

    _mark_sent(db, user_id, today)
    logger.info("Habit streak reminder sent to user_id=%s (%d at-risk)", user_id, len(at_risk))
    return True


def _message(at_risk: list[tuple[str, int]]) -> tuple[str, str]:
    if len(at_risk) == 1:
        name, streak = at_risk[0]
        return f"Серия под угрозой: {name}", f"{streak} дн. подряд — отметь привычку до конца дня"
    names = ", ".join(t for t, _ in at_risk[:3])
    suffix = f" и ещё {len(at_risk) - 3}" if len(at_risk) > 3 else ""
    return f"{len(at_risk)} {_habits_word(len(at_risk))} под угрозой", f"{names}{suffix} — серии прервутся"


def _habits_word(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return "привычка"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return "привычки"
    return "привычек"


def _kind_enabled(db: Session, user_id: int) -> bool:
    """Выключил этот вид в настройках — не шлём ни телеграмом, ни push'ем."""
    s = db.query(UserNotificationSettings).filter_by(user_id=user_id).first()
    return get_pref(s.rule_prefs_json if s else None, KIND)[0]


def _already_sent(db: Session, user_id: int, today: date) -> bool:
    return db.query(ReminderDeliveryModel.id).filter(
        ReminderDeliveryModel.account_id == user_id,
        ReminderDeliveryModel.kind == KIND,
        ReminderDeliveryModel.entity_id == _DAILY,
        ReminderDeliveryModel.fire_at == local_midnight(today),
    ).first() is not None


def _mark_sent(db: Session, user_id: int, today: date) -> None:
    """Отметка «сегодня уже напомнили». Гонку ловит уникальный индекс."""
    try:
        db.add(ReminderDeliveryModel(
            account_id=user_id, kind=KIND, entity_id=_DAILY, fire_at=local_midnight(today),
        ))
        db.commit()
    except Exception:
        db.rollback()
