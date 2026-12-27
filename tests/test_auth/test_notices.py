"""Сообщения безопасности — в Telegram мимо настроек уведомлений."""
from unittest.mock import MagicMock, patch

from app.application.auth import notices
from app.config import get_settings
from app.infrastructure.db.models import UserNotificationSettings


def test_no_bot_no_notice(db_session):
    assert notices.security_notice(db_session, 1, "Новый вход") is None


def test_sent_even_when_notifications_are_off(db_session):
    db_session.add(UserNotificationSettings(
        user_id=1, enabled=False, channels_json={"telegram": False}, rule_prefs_json={},
    ))
    db_session.flush()
    with patch.object(notices, "get_user_bot", return_value=("tok", "42")), \
         patch.object(notices, "tg_api", return_value=MagicMock(status_code=200)) as api:
        send = notices.security_notice(db_session, 1, "Новый вход: iPhone")
        assert send is not None
        api.assert_not_called()  # отправка — только при вызове (фоновая задача)
        send()
    api.assert_called_once_with("tok", "sendMessage", {"chat_id": "42", "text": "Новый вход: iPhone"})


def test_disabled_notifications_setting_skips(db_session):
    off = get_settings().model_copy(update={"DISABLE_NOTIFICATIONS": True})
    with patch.object(notices, "get_settings", return_value=off), \
         patch.object(notices, "get_user_bot", return_value=("tok", "42")):
        assert notices.security_notice(db_session, 1, "x") is None


def test_delivery_failure_does_not_raise(db_session):
    with patch.object(notices, "get_user_bot", return_value=("tok", "42")), \
         patch.object(notices, "tg_api", return_value=None):
        notices.security_notice(db_session, 1, "x")()
