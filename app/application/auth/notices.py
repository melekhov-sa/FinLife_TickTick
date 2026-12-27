"""Сообщения безопасности (вход, блокировка, ссылка сброса) — в Telegram
владельца. Мимо настроек уведомлений: о входе в аккаунт сообщаем всегда."""
import logging
from typing import Callable

from sqlalchemy.orm import Session

from app.config import get_settings
from app.infrastructure.telegram import get_user_bot, tg_api

logger = logging.getLogger(__name__)


def security_notice(db: Session, user_id: int, text: str) -> Callable[[], None] | None:
    """Функция отправки (для фоновой задачи) или None — слать некуда.

    Данные бота читаем сразу, пока открыта сессия базы; сама отправка (до
    8 с, если Telegram тормозит) — потом, не задерживая ответ."""
    if get_settings().DISABLE_NOTIFICATIONS:
        return None
    creds = get_user_bot(db, user_id)
    if not creds:
        return None
    bot_token, chat_id = creds

    def send() -> None:
        resp = tg_api(bot_token, "sendMessage", {"chat_id": chat_id, "text": text})
        if resp is None or resp.status_code != 200:
            logger.warning("Сообщение безопасности не доставлено user_id=%s", user_id)

    return send
