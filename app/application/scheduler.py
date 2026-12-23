"""
Background scheduler — runs periodic jobs inside the FastAPI process.

Jobs:
  - Morning digest (08:00 MSK / 05:00 UTC)
  - Evening digest (21:00 MSK / 18:00 UTC)
  - Reminder dispatcher (every 2 minutes)
  - Purchase tasks from the shopping list (05:00 MSK / 02:00 UTC)
  - Subscription notifications (09:00 MSK / 06:00 UTC)
  - Notification engine (09:30 MSK / 06:30 UTC)
"""
import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from app.utils.clock import today_local

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler(daemon=True)


def _run_morning_digest():
    from app.infrastructure.db.session import get_session_factory
    from app.application.digest_service import send_morning_digest

    Session = get_session_factory()
    db = Session()
    try:
        send_morning_digest(db)
    except Exception:
        logger.exception("Morning digest job failed")
    finally:
        db.close()


def _run_evening_digest():
    from app.infrastructure.db.session import get_session_factory
    from app.application.digest_service import send_evening_digest

    Session = get_session_factory()
    db = Session()
    try:
        send_evening_digest(db)
    except Exception:
        logger.exception("Evening digest job failed")
    finally:
        db.close()


def _run_reminders():
    from app.infrastructure.db.session import get_session_factory
    from app.application.reminder_dispatcher import dispatch_due_reminders

    Session = get_session_factory()
    db = Session()
    try:
        dispatch_due_reminders(db)
    except Exception:
        logger.exception("Reminder dispatch job failed")
    finally:
        db.close()


def _run_purchase_tasks():
    """Завести задачи «Купить …» для позиций, у которых наступила дата."""
    from app.infrastructure.db.session import get_session_factory
    from app.application.shopping_tasks import create_due_purchase_tasks

    Session = get_session_factory()
    db = Session()
    try:
        n = create_due_purchase_tasks(db)
        if n:
            logger.info("purchase tasks created: %s", n)
    except Exception:
        logger.exception("purchase task job failed")
    finally:
        db.close()


def _run_subscription_notifications():
    from app.infrastructure.db.session import get_session_factory
    from app.application.subscription_notifications import check_subscription_notifications

    Session = get_session_factory()
    db = Session()
    try:
        check_subscription_notifications(db)
    except Exception:
        logger.exception("Subscription notifications job failed")
    finally:
        db.close()


def _run_notification_engine():
    from app.infrastructure.db.session import get_session_factory
    from app.application.notification_engine import NotificationEngine, dispatch_pending_deliveries

    Session = get_session_factory()
    db = Session()
    try:
        try:
            NotificationEngine(db).run()
        except Exception:
            logger.exception("Notification engine run() failed")
        try:
            dispatch_pending_deliveries(db)
        except Exception:
            logger.exception("dispatch_pending_deliveries failed")
    finally:
        db.close()


def _run_weekly_digest_job():
    """Sunday 18:00 MSK (15:00 UTC) — generate weekly digests for all users."""
    from app.infrastructure.db.session import get_session_factory
    from app.application.digests import generate_and_save_weekly_digest, iso_week_key
    from datetime import timedelta

    Session = get_session_factory()
    db = Session()
    try:
        from app.infrastructure.db.models import User
        users = db.query(User).all()
        # The week that just ended is the previous Monday-Sunday.
        # Snap to last Sunday regardless of which weekday the job actually fires
        # (guards against container restart drift into Monday).
        today = today_local()
        days_since_last_sunday = (today.weekday() + 1) % 7  # 0 if Sun, 1 if Mon, ...
        last_sunday = today - timedelta(days=days_since_last_sunday)
        week_start = last_sunday - timedelta(days=6)
        week_key = iso_week_key(week_start)
        for user in users:
            try:
                from app.infrastructure.db.models import DigestModel
                existing = (
                    db.query(DigestModel)
                    .filter(
                        DigestModel.account_id == user.id,
                        DigestModel.period_type == "week",
                        DigestModel.period_key == week_key,
                    )
                    .first()
                )
                if not existing:
                    generate_and_save_weekly_digest(db, user.id, week_start)
                    logger.info("Generated weekly digest %s for user_id=%s", week_key, user.id)
            except Exception:
                logger.exception("Weekly digest generation failed for user_id=%s", user.id)
    except Exception:
        logger.exception("Weekly digest job failed")
    finally:
        db.close()


def _run_habit_streak_reminders():
    from app.infrastructure.db.session import get_session_factory
    from app.application.habit_reminders import dispatch_habit_streak_reminders

    Session = get_session_factory()
    db = Session()
    try:
        dispatch_habit_streak_reminders(db)
    except Exception:
        logger.exception("Habit streak reminder job failed")
    finally:
        db.close()


def _run_event_autocomplete():
    """Закрыть вчерашние вхождения событий с авто-режимом завершения."""
    from app.infrastructure.db.session import get_session_factory
    from app.application.event_autocomplete import auto_complete_occurrences

    Session = get_session_factory()
    db = Session()
    try:
        auto_complete_occurrences(db)
    except Exception:
        logger.exception("Event autocomplete job failed")
    finally:
        db.close()


def _run_calendar_refresh():
    """Refresh the production-calendar DB cache for current + next year."""
    from app.application.production_calendar import refresh_year
    today = today_local()
    for year in (today.year, today.year + 1):
        try:
            refresh_year(year)
        except Exception:
            logger.exception("calendar_refresh failed for year %d", year)


def _run_plan_accuracy_reminder():
    from app.infrastructure.db.session import get_session_factory
    from app.application.plan_accuracy_reminder import send_plan_accuracy_reminders
    Session = get_session_factory()
    db = Session()
    try:
        send_plan_accuracy_reminders(db)
    except Exception:
        logger.exception("Plan accuracy reminder job failed")
    finally:
        db.close()


def _run_telegram_polling():
    from app.infrastructure.db.session import get_session_factory
    from app.application.telegram_polling import poll_telegram_updates

    Session = get_session_factory()
    db = Session()
    try:
        poll_telegram_updates(db)
    except Exception:
        logger.exception("Telegram polling job failed")
    finally:
        db.close()


def _run_journal_cleanup():
    """Журнал ошибок и медленных запросов — хранить 30 дней, не копить вечно."""
    from datetime import timedelta

    from app.infrastructure.db.models import ErrorEventModel, SlowRequestModel
    from app.infrastructure.db.session import get_session_factory
    from app.utils.clock import now_utc

    cutoff = now_utc() - timedelta(days=30)
    Session = get_session_factory()
    db = Session()
    try:
        for model in (ErrorEventModel, SlowRequestModel):
            db.query(model).filter(model.occurred_at < cutoff).delete(synchronize_session=False)
        db.commit()
    except Exception:
        logger.exception("Journal cleanup job failed")
    finally:
        db.close()


def start_scheduler():
    """Start the background scheduler with all periodic jobs."""
    from app.config import get_settings
    from app.infrastructure.error_journal import JournalHandler

    # Сбои задач → журнал ошибок (Настройки) и оповещение админу раз в сутки.
    # Задачи и так ловят исключения и пишут logger.exception — обработчик
    # подхватывает это, не переписывая каждую задачу. Раньше всё уходило
    # только в docker logs.
    if not any(isinstance(h, JournalHandler) for h in logger.handlers):
        logger.addHandler(JournalHandler())

    # Чистка журнала — не уведомление, работает и при DISABLE_NOTIFICATIONS.
    scheduler.add_job(
        _run_journal_cleanup,
        CronTrigger(hour=1, minute=30, timezone="UTC"),
        id="journal_cleanup",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    if get_settings().DISABLE_NOTIFICATIONS:
        logger.info("DISABLE_NOTIFICATIONS=True — skipping notification scheduler jobs")
        scheduler.start()
        return
    # Morning digest — 08:00 MSK (05:00 UTC)
    scheduler.add_job(
        _run_morning_digest,
        CronTrigger(hour=5, minute=0, timezone="UTC"),
        id="morning_digest",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Evening digest — 21:00 MSK (18:00 UTC)
    scheduler.add_job(
        _run_evening_digest,
        CronTrigger(hour=18, minute=0, timezone="UTC"),
        id="evening_digest",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Reminder dispatcher — every 2 minutes
    scheduler.add_job(
        _run_reminders,
        "interval",
        minutes=2,
        id="reminders",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Purchase tasks from the shopping list — 05:00 MSK (02:00 UTC),
    # до утренних уведомлений: задача должна уже существовать к рассылке.
    scheduler.add_job(
        _run_purchase_tasks,
        CronTrigger(hour=2, minute=0, timezone="UTC"),
        id="purchase_tasks",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Subscription expiration notifications — 09:00 MSK (06:00 UTC)
    scheduler.add_job(
        _run_subscription_notifications,
        CronTrigger(hour=6, minute=0, timezone="UTC"),
        id="subscription_notifications",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Notification engine — 09:30 MSK (06:30 UTC)
    scheduler.add_job(
        _run_notification_engine,
        CronTrigger(hour=6, minute=30, timezone="UTC"),
        id="notification_engine",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Weekly digest — Sunday 18:00 MSK (15:00 UTC)
    scheduler.add_job(
        _run_weekly_digest_job,
        CronTrigger(day_of_week="sun", hour=15, minute=0, timezone="UTC"),  # 18:00 MSK
        id="weekly_digest",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Habit streak reminders — hourly 18:00–23:00 MSK (15:00–20:00 UTC)
    scheduler.add_job(
        _run_habit_streak_reminders,
        CronTrigger(hour="15,16,17,18,19,20", minute=0, timezone="UTC"),
        id="habit_streak_reminders",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Автозакрытие вхождений событий — ежедневно 07:00 MSK (04:00 UTC)
    scheduler.add_job(
        _run_event_autocomplete,
        CronTrigger(hour=4, minute=0, timezone="UTC"),
        id="event_autocomplete",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Production calendar refresh — Monday 03:00 UTC
    # Refreshes xmlcalendar.ru data for current + next year so request path
    # stays instant and survives if xmlcalendar.ru goes down later in the week.
    scheduler.add_job(
        _run_calendar_refresh,
        CronTrigger(day_of_week="mon", hour=3, minute=0, timezone="UTC"),
        id="calendar_refresh",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Оценить точность плана — 1-го числа 09:00 МСК (06:00 UTC)
    scheduler.add_job(
        _run_plan_accuracy_reminder,
        CronTrigger(day=1, hour=6, minute=0, timezone="UTC"),
        id="plan_accuracy_reminder",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Telegram long-polling — каждые 30 сек (основной режим получения команд;
    # вебхук Telegram->сервер из РФ может не проходить). TELEGRAM_POLLING=0 выключает.
    import os
    if os.getenv("TELEGRAM_POLLING", "1") != "0":
        scheduler.add_job(
            _run_telegram_polling,
            "interval",
            seconds=30,
            id="telegram_polling",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )

    scheduler.start()
    logger.info(
        "Scheduler started: morning_digest (05:00 UTC), evening_digest (18:00 UTC), "
        "reminders (every 2 min), sub_notifications (06:00 UTC), notification_engine (06:30 UTC), "
        "weekly_digest (Sun 15:00 UTC), calendar_refresh (Mon 03:00 UTC), "
        "habit_streak_reminders (15-20 UTC hourly)"
    )


def shutdown_scheduler():
    """Gracefully stop the scheduler."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")
