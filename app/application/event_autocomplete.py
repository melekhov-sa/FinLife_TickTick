"""
Автозакрытие вхождений событий.

Раз в сутки (утром следующего дня) закрывает вчерашние вхождения тех
событий, у которых completion_mode не «manual»: день прошёл — событие
состоялось. При «manual» вхождение остаётся открытым, пока его не отметят
руками (на этом держится, например, расписание серий в медиалоге).

Переехало сюда из event_task_templates_service при удалении «задач к
событию»: автозакрытие жило в одном файле с ними, хотя к ним отношения
не имеет.
"""
import logging
from datetime import timedelta

from sqlalchemy.orm import Session

from app.infrastructure.db.models import CalendarEventModel, EventOccurrenceModel
from app.utils.clock import today_local

AUTO_COMPLETE_OCCURRENCE_MODES = {"end_of_day", "at_event_end"}

logger = logging.getLogger(__name__)


def auto_complete_occurrences(db: Session) -> None:
    """Закрывает вчерашние неотменённые вхождения событий с авто-режимом."""
    yesterday = today_local() - timedelta(days=1)

    events = (
        db.query(CalendarEventModel)
        .filter(
            CalendarEventModel.is_active == True,  # noqa: E712
            CalendarEventModel.completion_mode.in_(AUTO_COMPLETE_OCCURRENCE_MODES),
        )
        .all()
    )

    event_ids = [ev.event_id for ev in events]
    if not event_ids:
        return

    occs = (
        db.query(EventOccurrenceModel)
        .filter(
            EventOccurrenceModel.event_id.in_(event_ids),
            EventOccurrenceModel.start_date == yesterday,
            EventOccurrenceModel.is_cancelled == False,  # noqa: E712
            EventOccurrenceModel.is_completed == False,  # noqa: E712
        )
        .all()
    )

    for occ in occs:
        occ.is_completed = True
        logger.info(
            "Auto-completed occurrence id=%s for event_id=%s on %s",
            occ.id, occ.event_id, yesterday,
        )

    if occs:
        db.commit()
