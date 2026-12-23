"""Премьеры и серии как события календаря.

Медиалог сам по себе — список намерений: «хочу посмотреть». Напомнить
о себе он не мог, и фильм, вышедший в прокат, молча лежал в списке
дальше. Поэтому дата премьеры и даты серий заводятся обычными
событиями: они видны в Плане, их можно перенести, а закрываются они
только руками — серия висит, пока её не отметят просмотренной.

Расписание не дублируется в медиалоге: оно живёт в правиле повторения
события, и читается оттуда же. Два места для одной даты неизбежно
разошлись бы.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date as date_type, timedelta

from sqlalchemy.orm import Session

from app.application.id_sequence import next_entity_id
from app.infrastructure.db.models import (
    CalendarEventModel, EventDefaultReminderModel, EventOccurrenceModel,
    EventReminderModel, MediaEntryModel, RecurrenceRuleModel, WorkCategory,
)

# Во сколько напоминать в день премьеры или серии. Времени у таких
# событий нет — без фиксированного часа напоминание не сработало бы.
REMIND_AT = "10:00"

CINEMA_SLUG = "cinema"
CINEMA_TITLE = "Кино"
CINEMA_EMOJI = "🎬"

# Как часто выходят серии. Больше вариантов не нужно: сериал выходит
# либо раз в неделю, либо каждый день (ежедневная премьера сезона).
EVERY_WEEK = "week"
EVERY_DAY = "day"
VALID_EVERY = (EVERY_WEEK, EVERY_DAY)

# День недели правило хранит кодом, а не числом: цифру парсер молча
# отбрасывает, и повторение перестаёт порождать даты вовсе.
_WEEKDAY_CODES = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")


@dataclass(frozen=True)
class Schedule:
    """Что показывать в календаре по одной записи медиалога."""
    start: date_type
    count: int = 1
    every: str = EVERY_WEEK

    @property
    def is_single(self) -> bool:
        return self.count <= 1


def get_or_create_cinema_category(db: Session, account_id: int) -> int:
    """Отдельная категория, чтобы кино не смешивалось с делами дня."""
    cat = db.query(WorkCategory).filter(
        WorkCategory.account_id == account_id,
        WorkCategory.slug == CINEMA_SLUG,
    ).first()
    if cat:
        return cat.category_id

    cat = WorkCategory(
        # Номер — тем же генератором, что у категорий из журнала: последовательность
        # Postgres о них не знает и выдала бы уже занятый номер (500 на премьере).
        category_id=next_entity_id(db, event_type="work_category_created",
                                   payload_key="category_id", column=WorkCategory.category_id),
        account_id=account_id,
        title=CINEMA_TITLE,
        emoji=CINEMA_EMOJI,
        slug=CINEMA_SLUG,
        is_system=True,
    )
    db.add(cat)
    db.commit()
    return cat.category_id


def _event_title(entry: MediaEntryModel, schedule: Schedule) -> str:
    if entry.media_type == "series" and not schedule.is_single:
        return f"Серия «{entry.title}»"
    if entry.media_type == "series":
        return f"«{entry.title}»"
    return f"Премьера «{entry.title}»"


def _current_schedule(db: Session, entry: MediaEntryModel) -> Schedule | None:
    """Расписание, по которому событие было заведено."""
    if not entry.event_id:
        return None
    ev = db.query(CalendarEventModel).filter(
        CalendarEventModel.event_id == entry.event_id,
        CalendarEventModel.account_id == entry.account_id,
    ).first()
    if not ev:
        return None

    if not ev.repeat_rule_id:
        occ = db.query(EventOccurrenceModel).filter(
            EventOccurrenceModel.event_id == ev.event_id,
            EventOccurrenceModel.account_id == entry.account_id,
            EventOccurrenceModel.is_cancelled == False,  # noqa: E712
        ).order_by(EventOccurrenceModel.start_date).first()
        return Schedule(start=occ.start_date, count=1) if occ else None

    rule = db.query(RecurrenceRuleModel).filter(
        RecurrenceRuleModel.rule_id == ev.repeat_rule_id,
    ).first()
    if not rule:
        return None
    return Schedule(
        start=rule.start_date,
        count=rule.count or 1,
        every=EVERY_DAY if rule.freq == "DAILY" else EVERY_WEEK,
    )


def _delete_event(db: Session, entry: MediaEntryModel) -> None:
    """Снести событие записи вместе с вхождениями.

    Именно снести, а не деактивировать: деактивированное событие
    остаётся в списке событий, и в медиалоге накапливались бы призраки
    каждой правки расписания.
    """
    if not entry.event_id:
        return
    db.query(EventReminderModel).filter(
        EventReminderModel.occurrence_id.in_(
            db.query(EventOccurrenceModel.id).filter(
                EventOccurrenceModel.event_id == entry.event_id,
                EventOccurrenceModel.account_id == entry.account_id,
            )
        )
    ).delete(synchronize_session=False)
    db.query(EventDefaultReminderModel).filter(
        EventDefaultReminderModel.event_id == entry.event_id,
    ).delete(synchronize_session=False)
    db.query(EventOccurrenceModel).filter(
        EventOccurrenceModel.event_id == entry.event_id,
        EventOccurrenceModel.account_id == entry.account_id,
    ).delete(synchronize_session=False)
    ev = db.query(CalendarEventModel).filter(
        CalendarEventModel.event_id == entry.event_id,
        CalendarEventModel.account_id == entry.account_id,
    ).first()
    rule_id = ev.repeat_rule_id if ev else None
    if ev:
        db.delete(ev)
    if rule_id:
        db.query(RecurrenceRuleModel).filter(
            RecurrenceRuleModel.rule_id == rule_id,
        ).delete(synchronize_session=False)
    entry.event_id = None
    db.commit()


def _create_event(db: Session, entry: MediaEntryModel, schedule: Schedule) -> int:
    from app.application.events import CreateEventUseCase

    category_id = get_or_create_cinema_category(db, entry.account_id)
    title = _event_title(entry, schedule)
    start_iso = schedule.start.isoformat()

    if schedule.is_single:
        event_id = CreateEventUseCase(db).execute(
            account_id=entry.account_id,
            title=title,
            category_id=category_id,
            occ_start_date=start_iso,
            actor_user_id=entry.account_id,
        )
    else:
        freq = "DAILY" if schedule.every == EVERY_DAY else "WEEKLY"
        by_weekday = (
            None if freq == "DAILY" else _WEEKDAY_CODES[schedule.start.weekday()]
        )
        event_id = CreateEventUseCase(db).execute(
            account_id=entry.account_id,
            title=title,
            category_id=category_id,
            freq=freq,
            interval=1,
            start_date=start_iso,
            by_weekday=by_weekday,
            count=schedule.count,
            actor_user_id=entry.account_id,
        )

    # Серия не исчезает сама: пропущенная висит просроченной, пока её не
    # отметят. Ради этого всё и затевалось, поэтому режим ставим сразу.
    ev = db.query(CalendarEventModel).filter(
        CalendarEventModel.event_id == event_id,
    ).first()
    if ev:
        ev.completion_mode = "manual"
        db.commit()

    # Без напоминания событие просто лежало бы в Плане: о премьере
    # хочется узнать в тот же день, а не обнаружить её неделю спустя.
    from app.application.events import CreateDefaultReminderUseCase
    CreateDefaultReminderUseCase(db).execute(
        event_id=event_id,
        account_id=entry.account_id,
        channel="ui",
        mode="fixed_time",
        fixed_time=REMIND_AT,
        actor_user_id=entry.account_id,
    )

    from app.application.occurrence_generator import OccurrenceGenerator
    OccurrenceGenerator(db).generate_event_occurrences(entry.account_id)

    return event_id


def sync_media_event(
    db: Session, entry: MediaEntryModel, schedule: Schedule | None,
) -> None:
    """Привести событие записи в соответствие с расписанием.

    Расписание не изменилось — не трогаем: пересоздание стёрло бы
    отметки о просмотренных сериях.
    """
    current = _current_schedule(db, entry)
    if schedule is None:
        if current is not None or entry.event_id:
            _delete_event(db, entry)
        return

    if current == schedule:
        return

    _delete_event(db, entry)
    entry.event_id = _create_event(db, entry, schedule)
    db.commit()


def schedule_from_request(
    media_type: str,
    release_date: date_type | None,
    episodes: int | None,
    every: str | None,
) -> Schedule | None:
    """Расписание из полей формы. Без даты расписания нет."""
    if release_date is None:
        return None
    if media_type != "series":
        return Schedule(start=release_date, count=1)
    count = episodes if episodes and episodes > 0 else 1
    every_val = every if every in VALID_EVERY else EVERY_WEEK
    return Schedule(start=release_date, count=count, every=every_val)


def last_episode_date(schedule: Schedule) -> date_type:
    """Когда выйдет последняя серия — для подписи в карточке."""
    step = 1 if schedule.every == EVERY_DAY else 7
    return schedule.start + timedelta(days=step * (schedule.count - 1))
