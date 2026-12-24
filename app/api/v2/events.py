"""
GET    /api/v2/events                              — upcoming event occurrences
POST   /api/v2/events                              — create a one-time event
PATCH  /api/v2/events/occurrences/{id}             — update occurrence + parent event
DELETE /api/v2/events/occurrences/{id}             — cancel occurrence
POST   /api/v2/events/occurrences/{id}/duplicate   — duplicate occurrence
POST   /api/v2/events/occurrences/{id}/reschedule  — reschedule a single occurrence
"""
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.v2.deps import get_user_id
from app.api.v2.ownership import own_work_category
from app.api.v2.parsing import parse_date, parse_time
from app.application.occurrence_generator import OccurrenceGenerator
from app.infrastructure.db.models import EventOccurrenceModel, CalendarEventModel, WorkCategory
from app.infrastructure.db.session import get_db
from app.utils.clock import today_local

router = APIRouter()


JUBILEE_AGES = {30, 40, 50, 60, 70, 75, 80, 90, 100}


class EventItem(BaseModel):
    occurrence_id: int
    event_id: int
    title: str
    description: str | None
    start_date: str
    start_time: str | None
    end_date: str | None
    end_time: str | None = None
    is_all_day: bool
    category_id: int | None
    category_emoji: str | None
    category_title: str | None
    category_slug: str | None = None
    is_today: bool
    is_past: bool
    birth_year: int | None = None
    person_age: int | None = None
    is_jubilee: bool = False
    is_completed: bool = False
    completion_mode: str = "end_of_day"


def _build_item(occ: EventOccurrenceModel, evt: CalendarEventModel, cat: WorkCategory | None, today: date) -> EventItem:
    time_str = occ.start_time.strftime("%H:%M") if occ.start_time else None
    end_str = str(occ.end_date) if occ.end_date else None
    end_time_str = occ.end_time.strftime("%H:%M") if occ.end_time else None

    person_age: int | None = None
    is_jubilee = False
    if evt.birth_year and occ.start_date:
        person_age = occ.start_date.year - evt.birth_year
        is_jubilee = person_age in JUBILEE_AGES

    return EventItem(
        occurrence_id=occ.id,
        event_id=occ.event_id,
        title=evt.title,
        description=evt.description,
        start_date=str(occ.start_date),
        start_time=time_str,
        end_date=end_str,
        end_time=end_time_str,
        is_all_day=occ.start_time is None,
        category_id=evt.category_id,
        category_emoji=cat.emoji if cat else None,
        category_title=cat.title if cat else None,
        category_slug=cat.slug if cat else None,
        is_today=occ.start_date == today,
        is_past=occ.start_date < today,
        birth_year=evt.birth_year,
        person_age=person_age,
        is_jubilee=is_jubilee,
        is_completed=occ.is_completed,
        completion_mode=evt.completion_mode,
    )


@router.get("/events", response_model=list[EventItem])
def get_events(
    days: int = Query(default=30, ge=1, le=90),
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    OccurrenceGenerator(db).generate_event_occurrences(user_id)

    today = today_local()
    until = today + timedelta(days=days)

    occurrences = (
        db.query(EventOccurrenceModel)
        .join(CalendarEventModel, CalendarEventModel.event_id == EventOccurrenceModel.event_id)
        .filter(
            EventOccurrenceModel.account_id == user_id,
            EventOccurrenceModel.start_date >= today.replace(day=1),
            EventOccurrenceModel.start_date <= until,
            EventOccurrenceModel.is_cancelled == False,  # noqa: E712
            CalendarEventModel.is_active == True,  # noqa: E712
        )
        .order_by(
            EventOccurrenceModel.start_date,
            EventOccurrenceModel.start_time.nullslast(),
        )
        .all()
    )

    if not occurrences:
        return []

    event_ids = {o.event_id for o in occurrences}
    events_map: dict[int, CalendarEventModel] = {}
    if event_ids:
        rows = db.query(CalendarEventModel).filter(
            CalendarEventModel.event_id.in_(event_ids)
        ).all()
        events_map = {e.event_id: e for e in rows}

    cat_ids = {e.category_id for e in events_map.values() if e.category_id}
    cats: dict[int, WorkCategory] = {}
    if cat_ids:
        rows = db.query(WorkCategory).filter(
            WorkCategory.category_id.in_(cat_ids),
            WorkCategory.account_id == user_id,
        ).all()
        cats = {c.category_id: c for c in rows}

    result = []
    for occ in occurrences:
        evt = events_map.get(occ.event_id)
        if not evt:
            continue
        cat = cats.get(evt.category_id) if evt.category_id else None
        result.append(_build_item(occ, evt, cat, today))

    return result


class RecurrenceInput(BaseModel):
    """Повторение события в терминах интерфейса.

    freq = None означает «не повторять»: правило отвязывается, будущие
    порождённые им вхождения удаляются.
    """
    freq: str | None = None              # daily, weekly, monthly, yearly, interval
    start_date_rule: str | None = None
    start_date: str | None = None
    until_date: str | None = None
    rec_weekdays: str | None = None
    rec_day: int | None = None
    rec_month: int | None = None
    rec_day_yearly: int | None = None
    rec_interval: int | None = None


def build_rule_fields(body) -> dict:
    """UI-термины → поля recurrence_rules.

    Общая для создания и правки: разъедься они, одно и то же повторение
    означало бы разные даты в зависимости от того, как его завели.
    """
    today = today_local()
    kind = body.freq
    out = {
        "freq": None, "interval": 1, "start_date": None,
        "by_weekday": None, "by_monthday": None,
        "by_month": None, "by_monthday_for_year": None,
    }
    if kind == "yearly":
        out["freq"] = "YEARLY"
        out["by_month"] = body.rec_month
        out["by_monthday_for_year"] = body.rec_day_yearly
        if body.rec_month and body.rec_day_yearly:
            out["start_date"] = f"{today.year}-{body.rec_month:02d}-{body.rec_day_yearly:02d}"
    elif kind == "monthly":
        out["freq"] = "MONTHLY"
        out["by_monthday"] = body.rec_day
        out["start_date"] = today.isoformat()
    elif kind == "weekly":
        out["freq"] = "WEEKLY"
        out["by_weekday"] = body.rec_weekdays
        out["start_date"] = body.start_date_rule or body.start_date or today.isoformat()
    elif kind == "interval":
        out["freq"] = "INTERVAL_DAYS"
        out["interval"] = body.rec_interval or 1
        out["start_date"] = body.start_date_rule or body.start_date or today.isoformat()
    elif kind == "daily":
        out["freq"] = "DAILY"
        out["start_date"] = body.start_date_rule or body.start_date or today.isoformat()
    return out


# Обратное преобразование — чтобы форма правки открывалась заполненной.
_FREQ_TO_UI = {
    "YEARLY": "yearly", "MONTHLY": "monthly", "WEEKLY": "weekly",
    "INTERVAL_DAYS": "interval", "DAILY": "daily",
}


class CreateEventRequest(BaseModel):
    title: str
    start_date: str
    start_time: str | None = None
    end_date: str | None = None
    end_time: str | None = None
    description: str | None = None
    category_id: int | None = None
    birth_year: int | None = None
    # Recurrence
    freq: str | None = None              # daily, weekly, monthly, yearly, interval
    start_date_rule: str | None = None   # recurrence rule start (used for interval)
    until_date: str | None = None        # end date for recurrence
    rec_weekdays: str | None = None      # "MO,TU,WE" for weekly
    rec_day: int | None = None           # day of month for monthly (1-31)
    rec_month: int | None = None         # month for yearly (1-12)
    rec_day_yearly: int | None = None    # day for yearly (1-31)
    rec_interval: int | None = None      # interval in days
    # Reminder offset in minutes (e.g. 10, 60, 1440)
    reminder_offset: int | None = None


def _fallback_work_category(db: Session, user_id: int) -> int:
    """Своя категория для события, когда её не выбрали."""
    def first_own():
        return (
            db.query(WorkCategory)
            .filter(WorkCategory.account_id == user_id)
            .order_by(WorkCategory.is_archived, WorkCategory.category_id)
            .first()
        )
    cat = first_own()
    if cat is None:
        from app.api.v2.tasks import _seed_system_work_categories
        _seed_system_work_categories(db, user_id)
        cat = first_own()
    if cat is None:
        raise HTTPException(status_code=400, detail="Сначала создайте категорию")
    return cat.category_id


@router.post("/events", status_code=201)
def create_event(body: CreateEventRequest, request: Request, db: Session = Depends(get_db)):
    from app.application.events import (
        CreateEventUseCase, CreateDefaultReminderUseCase, EventValidationError,
    )
    user_id = get_user_id(request, db)
    if not body.title.strip():
        raise HTTPException(status_code=400, detail="Название не может быть пустым")

    # Категория — только своя. Не выбрана — первая своя (активная, иначе
    # любая); своих нет вовсе — заводим системные. Раньше запасным было
    # «category_id = 1», то есть чужая категория первого пользователя.
    cat_id = body.category_id
    if cat_id:
        own_work_category(db, user_id, cat_id)
    else:
        cat_id = _fallback_work_category(db, user_id)

    # Validate end_date >= start_date
    if body.end_date and body.start_date:
        if body.end_date < body.start_date:
            raise HTTPException(
                status_code=400,
                detail="Дата окончания не может быть раньше даты начала",
            )

    # Validate recurrence-specific fields
    if body.freq == "weekly" and not body.rec_weekdays:
        raise HTTPException(status_code=422, detail="Для еженедельного события выберите хотя бы один день недели")

    try:
        recurrence_type = body.freq  # daily, weekly, monthly, yearly, interval
        if not recurrence_type:
            event_id = CreateEventUseCase(db).execute(
                account_id=user_id,
                title=body.title,
                category_id=cat_id,
                description=body.description,
                occ_start_date=body.start_date,
                occ_start_time=body.start_time,
                occ_end_date=body.end_date,
                occ_end_time=body.end_time,
                actor_user_id=user_id,
            )
        else:
            # Тот же конвертер, что и у правки повторения: иначе одно и то
            # же расписание означало бы разные даты в зависимости от того,
            # завели его при создании события или поменяли потом.
            _f = build_rule_fields(body)
            freq_val = _f["freq"]
            interval = _f["interval"]
            rule_start_date = _f["start_date"]
            by_weekday = _f["by_weekday"]
            by_monthday = _f["by_monthday"]
            by_month = _f["by_month"]
            by_monthday_for_year = _f["by_monthday_for_year"]

            event_id = CreateEventUseCase(db).execute(
                account_id=user_id,
                title=body.title,
                category_id=cat_id,
                description=body.description,
                freq=freq_val,
                interval=interval,
                start_date=rule_start_date,
                by_weekday=by_weekday,
                by_monthday=by_monthday,
                by_month=by_month,
                by_monthday_for_year=by_monthday_for_year,
                until_date=body.until_date,
                occ_start_time=body.start_time,
                occ_end_time=body.end_time,
                actor_user_id=user_id,
            )
    except EventValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Save birth_year if provided
    if body.birth_year:
        evt = db.query(CalendarEventModel).filter(CalendarEventModel.event_id == event_id).first()
        if evt:
            evt.birth_year = body.birth_year
            db.commit()

    # Create default reminder if requested
    if body.reminder_offset and body.reminder_offset > 0:
        try:
            CreateDefaultReminderUseCase(db).execute(
                event_id=event_id,
                account_id=user_id,
                channel="ui",
                mode="offset",
                offset_minutes=body.reminder_offset,
                actor_user_id=user_id,
            )
        except EventValidationError:
            pass  # non-critical, event already created

    return {"id": event_id}


class UpdateOccurrenceRequest(BaseModel):
    title: str | None = None
    description: str | None = None
    start_date: str | None = None
    start_time: str | None = None
    end_date: str | None = None
    category_id: int | None = None
    birth_year: int | None = None


@router.patch("/events/occurrences/{occurrence_id}")
def update_occurrence(
    occurrence_id: int,
    body: UpdateOccurrenceRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = get_user_id(request, db)
    occ = db.query(EventOccurrenceModel).filter(
        EventOccurrenceModel.id == occurrence_id,
        EventOccurrenceModel.account_id == user_id,
    ).first()
    if not occ:
        raise HTTPException(status_code=404, detail="Occurrence not found")
    evt = db.query(CalendarEventModel).filter(
        CalendarEventModel.event_id == occ.event_id,
    ).first()
    if not evt:
        raise HTTPException(status_code=404, detail="Event not found")

    fields = body.model_fields_set
    if "title" in fields and body.title is not None:
        evt.title = body.title.strip()
    if "description" in fields:
        evt.description = body.description or None
    if "category_id" in fields and body.category_id is not None:
        # без категории событие быть не может (колонка NOT NULL)
        own_work_category(db, user_id, body.category_id)
        evt.category_id = body.category_id
    if "start_date" in fields and body.start_date:
        occ.start_date = parse_date(body.start_date, "дата")
    if "start_time" in fields:
        occ.start_time = parse_time(body.start_time, "время")
    if "end_date" in fields:
        occ.end_date = parse_date(body.end_date, "дата окончания")
    if "birth_year" in fields:
        evt.birth_year = body.birth_year

    db.commit()
    return {"ok": True}


@router.delete("/events/occurrences/{occurrence_id}", status_code=204)
def delete_occurrence(
    occurrence_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = get_user_id(request, db)
    occ = db.query(EventOccurrenceModel).filter(
        EventOccurrenceModel.id == occurrence_id,
        EventOccurrenceModel.account_id == user_id,
    ).first()
    if not occ:
        raise HTTPException(status_code=404, detail="Occurrence not found")
    occ.is_cancelled = True
    db.commit()


@router.post("/events/occurrences/{occurrence_id}/duplicate", status_code=201)
def duplicate_occurrence(
    occurrence_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = get_user_id(request, db)
    occ = db.query(EventOccurrenceModel).filter(
        EventOccurrenceModel.id == occurrence_id,
        EventOccurrenceModel.account_id == user_id,
    ).first()
    if not occ:
        raise HTTPException(status_code=404, detail="Occurrence not found")

    new_occ = EventOccurrenceModel(
        event_id=occ.event_id,
        account_id=user_id,
        start_date=occ.start_date + timedelta(days=1),
        start_time=occ.start_time,
        end_date=(occ.end_date + timedelta(days=1)) if occ.end_date else None,
        end_time=None,
        is_cancelled=False,
    )
    db.add(new_occ)
    db.commit()
    db.refresh(new_occ)
    return {"id": new_occ.id}


class RescheduleOccurrenceRequest(BaseModel):
    new_date: str  # YYYY-MM-DD


@router.post("/events/occurrences/{occurrence_id}/reschedule", status_code=200)
def reschedule_occurrence(
    occurrence_id: int,
    body: RescheduleOccurrenceRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = get_user_id(request, db)
    occ = db.query(EventOccurrenceModel).filter(
        EventOccurrenceModel.id == occurrence_id,
        EventOccurrenceModel.account_id == user_id,
    ).first()
    if not occ:
        raise HTTPException(status_code=404, detail="Occurrence not found")

    try:
        new_date = date.fromisoformat(body.new_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Некорректная дата")

    if occ.source == "rule":
        # Cancel the rule-generated occurrence so the generator won't recreate it,
        # then create a manual one on the new date.
        occ.is_cancelled = True
        new_occ = EventOccurrenceModel(
            account_id=user_id,
            event_id=occ.event_id,
            start_date=new_date,
            start_time=occ.start_time,
            end_date=None,
            is_cancelled=False,
            source="manual",
        )
        db.add(new_occ)
    else:
        # Manual occurrence — just move it directly.
        occ.start_date = new_date

    db.commit()
    return {"ok": True}


_WEEKDAY_ORDER_RU = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
_WEEKDAY_NAMES_RU = {"MO": "Пн", "TU": "Вт", "WE": "Ср", "TH": "Чт", "FR": "Пт", "SA": "Сб", "SU": "Вс"}


def _fmt_weekdays(by_weekday: str | None) -> str:
    if not by_weekday:
        return ""
    parts = sorted(
        [p.strip().upper() for p in by_weekday.split(",") if p.strip()],
        key=lambda x: _WEEKDAY_ORDER_RU.index(x) if x in _WEEKDAY_ORDER_RU else 99,
    )
    return ", ".join(_WEEKDAY_NAMES_RU.get(p, p) for p in parts)


CompletionMode = Literal["end_of_day", "at_event_end", "manual"]


class EventTemplateItem(BaseModel):
    """Строка на странице «Шаблоны событий»."""
    event_id: int
    title: str
    description: str | None
    category_id: int | None
    category_emoji: str | None
    category_title: str | None
    freq: str | None
    by_weekday: str | None
    freq_label: str
    is_archived: bool
    next_date: date | None
    created_at: datetime
    completion_mode: CompletionMode
    default_start_time: str | None  # «ЧЧ:ММ»
    default_end_time: str | None


@router.get("/event-templates", response_model=list[EventTemplateItem])
def list_event_templates(request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    events = (
        db.query(CalendarEventModel)
        .filter(CalendarEventModel.account_id == user_id)
        .order_by(CalendarEventModel.created_at.desc())
        .all()
    )

    # Load categories
    cat_ids = {ev.category_id for ev in events if ev.category_id}
    cats: dict[int, WorkCategory] = {}
    if cat_ids:
        rows = db.query(WorkCategory).filter(
            WorkCategory.category_id.in_(cat_ids),
            WorkCategory.account_id == user_id,
        ).all()
        cats = {c.category_id: c for c in rows}

    # Load recurrence rules
    from app.infrastructure.db.models import RecurrenceRuleModel
    rule_ids = {ev.repeat_rule_id for ev in events if ev.repeat_rule_id}
    rules: dict[int, RecurrenceRuleModel] = {}
    if rule_ids:
        rows2 = db.query(RecurrenceRuleModel).filter(RecurrenceRuleModel.rule_id.in_(rule_ids)).all()
        rules = {r.rule_id: r for r in rows2}

    # Ближайшая дата каждого события — одним запросом, не по запросу на событие
    today = today_local()
    next_dates: dict[int, date] = dict(
        db.query(EventOccurrenceModel.event_id, func.min(EventOccurrenceModel.start_date))
        .filter(
            EventOccurrenceModel.account_id == user_id,
            EventOccurrenceModel.event_id.in_([ev.event_id for ev in events]),
            EventOccurrenceModel.start_date >= today,
            EventOccurrenceModel.is_cancelled == False,  # noqa: E712
        )
        .group_by(EventOccurrenceModel.event_id)
        .all()
    ) if events else {}

    result = []
    for ev in events:
        cat = cats.get(ev.category_id) if ev.category_id else None
        rule = rules.get(ev.repeat_rule_id) if ev.repeat_rule_id else None

        freq_label: str | None = None
        by_weekday_str: str | None = None
        if rule:
            if rule.freq == "WEEKLY":
                by_weekday_str = rule.by_weekday
                days_str = _fmt_weekdays(rule.by_weekday)
                freq_label = f"еженедельно · {days_str}" if days_str else "еженедельно"
            else:
                freq_map = {
                    "DAILY": "ежедневно",
                    "MONTHLY": "ежемесячно",
                    "YEARLY": "ежегодно",
                    "INTERVAL_DAYS": f"каждые {rule.interval} дн.",
                }
                freq_label = freq_map.get(rule.freq, rule.freq.lower())
        else:
            freq_label = "однократно"

        result.append({
            "event_id": ev.event_id,
            "title": ev.title,
            "description": ev.description,
            "category_id": ev.category_id,
            "category_emoji": cat.emoji if cat else None,
            "category_title": cat.title if cat else None,
            "freq": rule.freq if rule else None,
            "by_weekday": by_weekday_str,
            "freq_label": freq_label,
            "is_archived": not ev.is_active,
            "next_date": next_dates.get(ev.event_id),
            "created_at": ev.created_at,
            "completion_mode": ev.completion_mode,
            "default_start_time": ev.default_start_time.strftime("%H:%M") if ev.default_start_time else None,
            "default_end_time": ev.default_end_time.strftime("%H:%M") if ev.default_end_time else None,
        })

    return result


COMPLETION_MODES = {"end_of_day", "at_event_end", "manual"}


class UpdateEventRequest(BaseModel):
    title: str | None = None
    description: str | None = None
    category_id: int | None = None
    completion_mode: str | None = None
    default_start_time: str | None = None  # "HH:MM" or "" to clear
    default_end_time: str | None = None    # "HH:MM" or "" to clear


class EventDetail(BaseModel):
    event_id: int
    title: str
    description: str | None
    category_id: int | None
    category_emoji: str | None
    category_title: str | None
    default_start_time: str | None  # «ЧЧ:ММ»
    default_end_time: str | None
    completion_mode: CompletionMode
    is_active: bool


@router.get("/events/{event_id}", response_model=EventDetail)
def get_event(event_id: int, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    ev = db.query(CalendarEventModel).filter_by(event_id=event_id, account_id=user_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Событие не найдено")
    cat = (
        db.query(WorkCategory).filter_by(category_id=ev.category_id, account_id=user_id).first()
        if ev.category_id else None
    )
    return {
        "event_id": ev.event_id,
        "title": ev.title,
        "description": ev.description,
        "category_id": ev.category_id,
        "category_emoji": cat.emoji if cat else None,
        "category_title": cat.title if cat else None,
        "default_start_time": ev.default_start_time.strftime("%H:%M") if ev.default_start_time else None,
        "default_end_time": ev.default_end_time.strftime("%H:%M") if ev.default_end_time else None,
        "completion_mode": ev.completion_mode,
        "is_active": ev.is_active,
    }


@router.patch("/events/{event_id}")
def update_event(event_id: int, body: UpdateEventRequest, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    event = db.query(CalendarEventModel).filter_by(event_id=event_id, account_id=user_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Событие не найдено")
    fields = body.model_fields_set
    if "title" in fields and body.title is not None:
        event.title = body.title
    if "description" in fields:
        event.description = body.description or None
    if "category_id" in fields and body.category_id is not None:
        own_work_category(db, user_id, body.category_id)
        event.category_id = body.category_id
    if "completion_mode" in fields and body.completion_mode is not None:
        if body.completion_mode not in COMPLETION_MODES:
            raise HTTPException(400, f"completion_mode must be one of: {COMPLETION_MODES}")
        event.completion_mode = body.completion_mode
    if "default_start_time" in fields:
        event.default_start_time = parse_time(body.default_start_time, "время начала")
    if "default_end_time" in fields:
        event.default_end_time = parse_time(body.default_end_time, "время окончания")
    db.commit()
    return {"ok": True}


# ── Повторение события ───────────────────────────────────────────────────────

class EventRecurrenceOut(BaseModel):
    """Повторение в терминах формы; всё None — событие не повторяется."""
    freq: Literal["yearly", "monthly", "weekly", "interval", "daily"] | None
    start_date_rule: date | None
    until_date: date | None
    rec_weekdays: str | None  # «MO,WE»
    rec_day: int | None
    rec_month: int | None
    rec_day_yearly: int | None
    rec_interval: int | None


@router.get("/events/{event_id}/recurrence", response_model=EventRecurrenceOut)
def get_event_recurrence(event_id: int, request: Request, db: Session = Depends(get_db)):
    """Текущее повторение в терминах формы — чтобы она открывалась заполненной."""
    user_id = get_user_id(request, db)
    event = db.query(CalendarEventModel).filter_by(event_id=event_id, account_id=user_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Событие не найдено")

    empty = {
        "freq": None, "start_date_rule": None, "until_date": None,
        "rec_weekdays": None, "rec_day": None, "rec_month": None,
        "rec_day_yearly": None, "rec_interval": None,
    }
    if not event.repeat_rule_id:
        return empty

    from app.infrastructure.db.models import RecurrenceRuleModel
    rule = db.query(RecurrenceRuleModel).filter_by(rule_id=event.repeat_rule_id).first()
    if not rule:
        return empty

    return {
        "freq": _FREQ_TO_UI.get(rule.freq),
        "start_date_rule": rule.start_date.isoformat() if rule.start_date else None,
        "until_date": rule.until_date.isoformat() if rule.until_date else None,
        "rec_weekdays": rule.by_weekday,
        "rec_day": rule.by_monthday,
        "rec_month": rule.by_month,
        "rec_day_yearly": rule.by_monthday_for_year,
        "rec_interval": rule.interval,
    }


@router.put("/events/{event_id}/recurrence")
def set_event_recurrence(
    event_id: int, body: RecurrenceInput, request: Request, db: Session = Depends(get_db),
):
    """Задать или изменить повторение события.

    Существующие вхождения сохраняются избирательно: удаляются только
    будущие, порождённые правилом и не отменённые. Прошлое остаётся
    историей, перенесённые вручную переживают смену правила, отменённые
    не воскресают. Эта семантика уже была в rebuild_event_occurrences —
    здесь она просто становится доступна новому интерфейсу.
    """
    from app.application.events import (
        UpdateEventUseCase, EventValidationError, rebuild_event_occurrences,
    )
    from app.application.recurrence_rules import (
        CreateRecurrenceRuleUseCase, UpdateRecurrenceRuleUseCase,
        RecurrenceRuleValidationError,
    )
    from app.application.occurrence_generator import OccurrenceGenerator

    user_id = get_user_id(request, db)
    event = db.query(CalendarEventModel).filter_by(event_id=event_id, account_id=user_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Событие не найдено")

    if body.freq == "weekly" and not body.rec_weekdays:
        raise HTTPException(status_code=422, detail="Для еженедельного события выберите хотя бы один день недели")

    today = today_local()
    fields = build_rule_fields(body)

    try:
        # «Не повторять»: отвязываем правило и убираем будущие вхождения.
        if fields["freq"] is None:
            if event.repeat_rule_id:
                UpdateEventUseCase(db).execute(
                    event_id=event_id, account_id=user_id,
                    repeat_rule_id=None, actor_user_id=user_id,
                )
                rebuild_event_occurrences(db, event_id, user_id, today)
            return {"ok": True, "freq": None}

        if event.repeat_rule_id:
            UpdateRecurrenceRuleUseCase(db).execute(
                rule_id=event.repeat_rule_id, account_id=user_id,
                actor_user_id=user_id,
                until_date=body.until_date or None,
                **fields,
            )
            rebuild_event_occurrences(db, event_id, user_id, today)
        else:
            rule_id = CreateRecurrenceRuleUseCase(db).execute(
                account_id=user_id,
                until_date=body.until_date or None,
                actor_user_id=user_id,
                **fields,
            )
            UpdateEventUseCase(db).execute(
                event_id=event_id, account_id=user_id,
                repeat_rule_id=rule_id, actor_user_id=user_id,
            )
            OccurrenceGenerator(db).generate_event_occurrences(user_id)
    except (EventValidationError, RecurrenceRuleValidationError) as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"ok": True, "freq": body.freq}


@router.post("/events/occurrences/{occurrence_id}/complete", status_code=200)
def complete_occurrence(occurrence_id: int, request: Request, db: Session = Depends(get_db)):
    """Manually mark an event occurrence as completed."""
    user_id = get_user_id(request, db)
    occ = db.query(EventOccurrenceModel).filter(
        EventOccurrenceModel.id == occurrence_id,
        EventOccurrenceModel.account_id == user_id,
    ).first()
    if not occ:
        raise HTTPException(status_code=404, detail="Occurrence not found")
    # Через use case, а не напрямую: отметка должна попасть в журнал,
    # иначе её не увидят ни активность, ни XP, ни история.
    from app.application.events import CompleteEventOccurrenceUseCase, EventValidationError
    try:
        CompleteEventOccurrenceUseCase(db).execute(
            occurrence_id=occurrence_id, account_id=user_id, actor_user_id=user_id,
        )
    except EventValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True}


@router.post("/events/occurrences/{occurrence_id}/uncomplete", status_code=200)
def uncomplete_occurrence(occurrence_id: int, request: Request, db: Session = Depends(get_db)):
    """Mark a completed occurrence as not completed."""
    user_id = get_user_id(request, db)
    occ = db.query(EventOccurrenceModel).filter(
        EventOccurrenceModel.id == occurrence_id,
        EventOccurrenceModel.account_id == user_id,
    ).first()
    if not occ:
        raise HTTPException(status_code=404, detail="Occurrence not found")
    occ.is_completed = False
    occ.completed_at = None
    db.commit()
    return {"ok": True}


@router.post("/events/{event_id}/archive")
def archive_event(event_id: int, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    event = db.query(CalendarEventModel).filter_by(event_id=event_id, account_id=user_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Событие не найдено")
    event.is_active = False
    db.commit()
    return {"ok": True}


@router.post("/events/{event_id}/restore")
def restore_event(event_id: int, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    event = db.query(CalendarEventModel).filter_by(event_id=event_id, account_id=user_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Событие не найдено")
    event.is_active = True
    db.commit()
    return {"ok": True}


# ── Event default reminders CRUD ─────────────────────────────────────────────

class EventReminderItem(BaseModel):
    id: int
    channel: str
    mode: str
    offset_minutes: int | None
    fixed_time: str | None
    is_enabled: bool


class AddEventReminderRequest(BaseModel):
    mode: str = "offset"  # offset | fixed_time
    offset_minutes: int | None = None
    fixed_time: str | None = None  # "HH:MM"
    channel: str = "ui"


def _serialize_event_reminder(r) -> EventReminderItem:
    return EventReminderItem(
        id=r.id,
        channel=r.channel,
        mode=r.mode,
        offset_minutes=r.offset_minutes,
        fixed_time=r.fixed_time.strftime("%H:%M") if r.fixed_time else None,
        is_enabled=r.is_enabled,
    )


@router.get("/events/{event_id}/reminders", response_model=list[EventReminderItem])
def list_event_reminders(event_id: int, request: Request, db: Session = Depends(get_db)):
    from app.infrastructure.db.models import EventDefaultReminderModel
    user_id = get_user_id(request, db)
    evt = db.query(CalendarEventModel).filter(
        CalendarEventModel.event_id == event_id,
        CalendarEventModel.account_id == user_id,
    ).first()
    if not evt:
        raise HTTPException(404, "Событие не найдено")
    rows = db.query(EventDefaultReminderModel).filter(
        EventDefaultReminderModel.event_id == event_id
    ).all()
    return [_serialize_event_reminder(r) for r in rows]


@router.post("/events/{event_id}/reminders", response_model=EventReminderItem)
def add_event_reminder(event_id: int, body: AddEventReminderRequest, request: Request, db: Session = Depends(get_db)):
    from app.application.events import CreateDefaultReminderUseCase
    from app.infrastructure.db.models import EventDefaultReminderModel

    user_id = get_user_id(request, db)
    evt = db.query(CalendarEventModel).filter(
        CalendarEventModel.event_id == event_id,
        CalendarEventModel.account_id == user_id,
    ).first()
    if not evt:
        raise HTTPException(404, "Событие не найдено")

    if body.mode not in ("offset", "fixed_time"):
        raise HTTPException(400, "mode должен быть offset или fixed_time")
    if body.mode == "offset" and body.offset_minutes is None:
        raise HTTPException(400, "offset_minutes обязателен")
    if body.mode == "fixed_time" and not body.fixed_time:
        raise HTTPException(400, "fixed_time обязателен")

    try:
        CreateDefaultReminderUseCase(db).execute(
            event_id=event_id,
            account_id=user_id,
            channel=body.channel,
            mode=body.mode,
            offset_minutes=body.offset_minutes,
            fixed_time=body.fixed_time,
            actor_user_id=user_id,
        )
    except Exception as e:
        raise HTTPException(400, str(e))

    # Return the newly created reminder
    row = db.query(EventDefaultReminderModel).filter(
        EventDefaultReminderModel.event_id == event_id
    ).order_by(EventDefaultReminderModel.id.desc()).first()
    return _serialize_event_reminder(row)


@router.delete("/events/{event_id}/reminders/{reminder_id}")
def delete_event_reminder(event_id: int, reminder_id: int, request: Request, db: Session = Depends(get_db)):
    from app.application.events import DeleteDefaultReminderUseCase
    from app.infrastructure.db.models import EventDefaultReminderModel

    user_id = get_user_id(request, db)
    evt = db.query(CalendarEventModel).filter(
        CalendarEventModel.event_id == event_id,
        CalendarEventModel.account_id == user_id,
    ).first()
    if not evt:
        raise HTTPException(404, "Событие не найдено")

    rem = db.query(EventDefaultReminderModel).filter(
        EventDefaultReminderModel.id == reminder_id,
        EventDefaultReminderModel.event_id == event_id,
    ).first()
    if not rem:
        raise HTTPException(404, "Напоминание не найдено")

    DeleteDefaultReminderUseCase(db).execute(
        reminder_id=reminder_id,
        account_id=user_id,
        actor_user_id=user_id,
    )
    return {"ok": True}


@router.post("/events/rebuild-projector")
def rebuild_projector(request: Request, db: Session = Depends(get_db)):
    """Re-run the events projector to fix missing occurrences."""
    user_id = get_user_id(request, db)
    from app.readmodels.projectors.events import EventsProjector
    from app.infrastructure.db.models import ProjectorCheckpoint
    # Reset checkpoint to 0 so projector reprocesses all events
    cp = db.query(ProjectorCheckpoint).filter(
        ProjectorCheckpoint.projector_name == "events",
        ProjectorCheckpoint.account_id == user_id,
    ).first()
    if cp:
        cp.last_event_id = 0
        db.commit()
    count = EventsProjector(db).run(user_id)
    return {"reprocessed": count}
