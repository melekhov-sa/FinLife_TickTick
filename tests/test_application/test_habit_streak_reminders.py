"""Вечернее напоминание «серия привычки под угрозой».

Задача падала с первого запуска: искала пользователей по User.is_active,
а такого поля нет. Здесь — что она вообще работает, кому шлёт и что
шлёт один раз за вечер, а не каждый час.
"""
from datetime import date
from unittest.mock import patch

import pytest

from app.application import habit_reminders
from app.infrastructure.db.models import HabitModel, HabitOccurrence, UserNotificationSettings
from app.infrastructure.telegram import NOTIF_KINDS

TODAY = date(2026, 12, 24)
ME, OTHER = 501, 502


@pytest.fixture
def sent(db_session):
    """Перехват доставки: список (user_id, kind, title, body, url)."""
    calls = []

    def fake_deliver(db, user_id, *, kind, title, body, url="/"):
        calls.append((user_id, kind, title, body, url))
        return "push"

    with patch.object(habit_reminders, "deliver", side_effect=fake_deliver), \
         patch.object(habit_reminders, "today_local", return_value=TODAY):
        yield calls


def _habit(db, hid, acc, title, streak, archived=False, status="ACTIVE", day=TODAY):
    db.add(HabitModel(
        habit_id=hid, account_id=acc, title=title, rule_id=1,
        active_from=date(2026, 1, 1), current_streak=streak, is_archived=archived,
    ))
    db.add(HabitOccurrence(account_id=acc, habit_id=hid, scheduled_date=day, status=status))
    db.commit()


def test_job_runs_and_reminds_about_streak_at_risk(db_session, sent):
    _habit(db_session, 9001, ME, "Зарядка", streak=5)
    habit_reminders.dispatch_habit_streak_reminders(db_session)
    assert len(sent) == 1
    user_id, kind, title, body, url = sent[0]
    assert (user_id, kind, url) == (ME, "habit_streak", "/habits")
    assert "Зарядка" in title and "5" in body


def test_done_or_skipped_today_is_not_at_risk(db_session, sent):
    _habit(db_session, 9002, ME, "Чтение", streak=3, status="DONE")
    _habit(db_session, 9003, ME, "Растяжка", streak=8, status="SKIPPED")
    habit_reminders.dispatch_habit_streak_reminders(db_session)
    assert sent == []


def test_no_streak_or_archived_habit_no_reminder(db_session, sent):
    _habit(db_session, 9004, ME, "Новая", streak=0)
    _habit(db_session, 9005, ME, "В архиве", streak=12, archived=True)
    habit_reminders.dispatch_habit_streak_reminders(db_session)
    assert sent == []


def test_yesterdays_occurrence_does_not_count(db_session, sent):
    _habit(db_session, 9006, ME, "Вчерашняя", streak=4, day=date(2026, 12, 23))
    habit_reminders.dispatch_habit_streak_reminders(db_session)
    assert sent == []


def test_several_habits_in_one_message(db_session, sent):
    _habit(db_session, 9007, ME, "Зарядка", streak=5)
    _habit(db_session, 9008, ME, "Вода", streak=2)
    habit_reminders.dispatch_habit_streak_reminders(db_session)
    assert len(sent) == 1
    assert "2 привычки" in sent[0][2]
    assert "Зарядка" in sent[0][3] and "Вода" in sent[0][3]


def test_once_per_evening_not_every_hour(db_session, sent):
    """Задача запускается несколько раз за вечер — напоминание одно."""
    _habit(db_session, 9009, ME, "Зарядка", streak=5)
    habit_reminders.dispatch_habit_streak_reminders(db_session)
    habit_reminders.dispatch_habit_streak_reminders(db_session)
    habit_reminders.dispatch_habit_streak_reminders(db_session)
    assert len(sent) == 1


def test_next_day_reminds_again(db_session, sent):
    _habit(db_session, 9010, ME, "Зарядка", streak=5)
    habit_reminders.dispatch_habit_streak_reminders(db_session)
    tomorrow = date(2026, 12, 25)
    db_session.add(HabitOccurrence(account_id=ME, habit_id=9010, scheduled_date=tomorrow, status="ACTIVE"))
    db_session.commit()
    with patch.object(habit_reminders, "today_local", return_value=tomorrow):
        habit_reminders.dispatch_habit_streak_reminders(db_session)
    assert len(sent) == 2


def test_each_user_gets_only_own_habits(db_session, sent):
    _habit(db_session, 9011, ME, "Моя", streak=5)
    _habit(db_session, 9012, OTHER, "Чужая", streak=7)
    habit_reminders.dispatch_habit_streak_reminders(db_session)
    by_user = {u: (t, b) for u, _, t, b, _ in sent}
    assert set(by_user) == {ME, OTHER}
    assert "Моя" in by_user[ME][0] and "Чужая" not in by_user[ME][0]
    assert "Чужая" in by_user[OTHER][0]


def test_failure_for_one_user_does_not_stop_others(db_session):
    _habit(db_session, 9013, ME, "Моя", streak=5)
    _habit(db_session, 9014, OTHER, "Чужая", streak=7)
    calls = []

    def flaky(db, user_id, **kw):
        calls.append(user_id)
        if user_id == ME:
            raise RuntimeError("telegram down")
        return "push"

    with patch.object(habit_reminders, "deliver", side_effect=flaky), \
         patch.object(habit_reminders, "today_local", return_value=TODAY):
        habit_reminders.dispatch_habit_streak_reminders(db_session)
    assert sorted(calls) == [ME, OTHER]


def test_not_delivered_is_retried_next_run(db_session):
    """Ни один канал не доставил — следующий запуск попробует снова."""
    _habit(db_session, 9015, ME, "Зарядка", streak=5)
    results = iter(["none", "push"])
    calls = []

    def deliver(db, user_id, **kw):
        calls.append(user_id)
        return next(results)

    with patch.object(habit_reminders, "deliver", side_effect=deliver), \
         patch.object(habit_reminders, "today_local", return_value=TODAY):
        habit_reminders.dispatch_habit_streak_reminders(db_session)
        habit_reminders.dispatch_habit_streak_reminders(db_session)
        habit_reminders.dispatch_habit_streak_reminders(db_session)
    assert calls == [ME, ME]


def test_kind_is_listed_in_settings():
    assert "habit_streak" in {code for code, _ in NOTIF_KINDS}


def test_turned_off_in_settings_not_sent_at_all(db_session, sent):
    """Выключил вид — ни телеграма, ни запасного push'а."""
    db_session.add(UserNotificationSettings(
        user_id=ME, enabled=True, channels_json={"inapp": True, "telegram": True},
        rule_prefs_json={"habit_streak": {"enabled": False, "silent": False}},
    ))
    _habit(db_session, 9016, ME, "Зарядка", streak=5)
    _habit(db_session, 9017, OTHER, "Чужая", streak=7)
    habit_reminders.dispatch_habit_streak_reminders(db_session)
    assert [u for u, *_ in sent] == [OTHER]
