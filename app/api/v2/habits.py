"""
GET    /api/v2/habits                            — habit list (with today status + 14-day history)
POST   /api/v2/habits                            — create habit
POST   /api/v2/habits/{habit_id}/complete-today  — mark today as done
POST   /api/v2/habits/{habit_id}/skip-today      — skip today (SKIPPED status)
PATCH  /api/v2/habits/{habit_id}                 — update habit fields
DELETE /api/v2/habits/{habit_id}                 — archive habit
POST   /api/v2/habits/occurrences/{id}/complete  — complete specific occurrence
"""
from datetime import date, timedelta
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v2.deps import get_user_id
from app.api.v2.ownership import own_work_category
from app.api.v2.parsing import parse_date, parse_time
from app.infrastructure.db.models import HabitModel, WorkCategory, HabitOccurrence
from app.infrastructure.db.session import get_db
from app.utils.clock import today_local

router = APIRouter()

LEVEL_LABELS = {1: "Просто", 2: "Средне", 3: "Сложно"}
HISTORY_DAYS = 14


class HabitItem(BaseModel):
    habit_id: int
    title: str
    note: str | None
    level: int
    level_label: str
    category_id: int | None
    category_emoji: str | None
    category_title: str | None
    current_streak: int
    best_streak: int
    done_count_30d: int
    reminder_time: str | None
    done_today: bool
    scheduled_today: bool
    recent_days: list[bool]   # last 14 days, oldest first
    is_archived: bool
    habit_type: str            # 'binary' | 'counter'
    target_count: int | None
    unit_label: str | None
    today_count: int           # completion_count for today's occurrence (counter habits)


@router.get("/habits", response_model=list[HabitItem])
def get_habits(
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
    include_archived: bool = Query(False),
):
    today = today_local()
    history_start = today - timedelta(days=HISTORY_DAYS - 1)

    q = db.query(HabitModel).filter(HabitModel.account_id == user_id)
    if not include_archived:
        q = q.filter(HabitModel.is_archived == False)  # noqa: E712
    habits = q.order_by(HabitModel.current_streak.desc(), HabitModel.habit_id).all()

    # Load categories
    cat_ids = {h.category_id for h in habits if h.category_id}
    cats: dict[int, WorkCategory] = {}
    if cat_ids:
        rows = db.query(WorkCategory).filter(
            WorkCategory.category_id.in_(cat_ids), WorkCategory.account_id == user_id,
        ).all()
        cats = {c.category_id: c for c in rows}

    # Load occurrences for last 14 days (all habits at once)
    habit_ids = [h.habit_id for h in habits]
    occ_by_habit: dict[int, dict[date, HabitOccurrence]] = defaultdict(dict)
    if habit_ids:
        occs = (
            db.query(HabitOccurrence)
            .filter(
                HabitOccurrence.account_id == user_id,
                HabitOccurrence.habit_id.in_(habit_ids),
                HabitOccurrence.scheduled_date >= history_start,
                HabitOccurrence.scheduled_date <= today,
            )
            .all()
        )
        for occ in occs:
            occ_by_habit[occ.habit_id][occ.scheduled_date] = occ

    result = []
    for h in habits:
        cat = cats.get(h.category_id) if h.category_id else None
        reminder_str = h.reminder_time.strftime("%H:%M") if h.reminder_time else None

        today_occ = occ_by_habit[h.habit_id].get(today)
        done_today = today_occ is not None and today_occ.status == "DONE"
        scheduled_today = today_occ is not None
        today_count = today_occ.completion_count if today_occ else 0

        # recent_days: last 14 days, oldest first
        recent_days = []
        for i in range(HISTORY_DAYS - 1, -1, -1):
            d = today - timedelta(days=i)
            occ = occ_by_habit[h.habit_id].get(d)
            recent_days.append(occ is not None and occ.status == "DONE")

        result.append(HabitItem(
            habit_id=h.habit_id,
            title=h.title,
            note=h.note,
            level=h.level,
            level_label=LEVEL_LABELS.get(h.level, ""),
            category_id=h.category_id,
            category_emoji=cat.emoji if cat else None,
            category_title=cat.title if cat else None,
            current_streak=h.current_streak,
            best_streak=h.best_streak,
            done_count_30d=h.done_count_30d,
            reminder_time=reminder_str,
            done_today=done_today,
            scheduled_today=scheduled_today,
            recent_days=recent_days,
            is_archived=h.is_archived,
            habit_type=h.habit_type or "binary",
            target_count=h.target_count,
            unit_label=h.unit_label,
            today_count=today_count,
        ))
    return result


def _get_or_create_today_occurrence(
    habit_id: int, user_id: int, db: Session
) -> HabitOccurrence:
    today = today_local()
    occ = db.query(HabitOccurrence).filter(
        HabitOccurrence.habit_id == habit_id,
        HabitOccurrence.account_id == user_id,
        HabitOccurrence.scheduled_date == today,
    ).first()
    if not occ:
        occ = HabitOccurrence(
            account_id=user_id,
            habit_id=habit_id,
            scheduled_date=today,
            status="ACTIVE",
        )
        db.add(occ)
        db.flush()
    return occ


HABIT_MILESTONES = {7, 14, 21, 30, 50, 100, 200, 365}


@router.post("/habits/{habit_id}/complete-today")
def complete_habit_today(habit_id: int, request: Request, db: Session = Depends(get_db)):
    from app.application.habits import CompleteHabitOccurrenceUseCase
    user_id = get_user_id(request, db)
    habit = db.query(HabitModel).filter(
        HabitModel.habit_id == habit_id, HabitModel.account_id == user_id,
    ).first()
    if not habit:
        raise HTTPException(status_code=404, detail="Habit not found")
    occ = _get_or_create_today_occurrence(habit_id, user_id, db)
    if occ.status == "DONE":
        return {"ok": True, "already_done": True, "xp_gained": 0, "context": {"streak": habit.current_streak, "is_milestone": False}}
    try:
        CompleteHabitOccurrenceUseCase(db).execute(occ.id, user_id, actor_user_id=user_id)
    except ValueError as e:  # ошибки правил; прочее — честная 500 в журнал
        raise HTTPException(status_code=400, detail=str(e))
    db.refresh(habit)
    streak = habit.current_streak
    return {
        "ok": True,
        "xp_gained": 3,
        "context": {
            "streak": streak,
            "is_milestone": streak in HABIT_MILESTONES,
        },
    }


@router.post("/habits/{habit_id}/skip-today")
def skip_habit_today(habit_id: int, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    habit = db.query(HabitModel).filter(
        HabitModel.habit_id == habit_id, HabitModel.account_id == user_id,
    ).first()
    if not habit:
        raise HTTPException(status_code=404, detail="Habit not found")
    occ = _get_or_create_today_occurrence(habit_id, user_id, db)
    if occ.status != "DONE":
        occ.status = "SKIPPED"
        db.commit()
    return {"ok": True}


class UpdateHabitRequest(BaseModel):
    title: str | None = None
    note: str | None = None
    level: int | None = None
    category_id: int | None = None
    reminder_time: str | None = None  # "HH:MM" or "" to clear


@router.patch("/habits/{habit_id}")
def update_habit(habit_id: int, body: UpdateHabitRequest, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    habit = db.query(HabitModel).filter(
        HabitModel.habit_id == habit_id, HabitModel.account_id == user_id,
    ).first()
    if not habit:
        raise HTTPException(status_code=404, detail="Habit not found")

    fields = body.model_fields_set
    if "title" in fields and body.title:
        habit.title = body.title.strip()
    if "note" in fields:
        habit.note = body.note or None
    if "level" in fields and body.level:
        habit.level = body.level
    if "category_id" in fields:
        own_work_category(db, user_id, body.category_id)
        habit.category_id = body.category_id
    if "reminder_time" in fields:
        habit.reminder_time = parse_time(body.reminder_time, "напоминание")

    db.commit()
    return {"ok": True}


@router.delete("/habits/{habit_id}", status_code=204)
def archive_habit(habit_id: int, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    habit = db.query(HabitModel).filter(
        HabitModel.habit_id == habit_id, HabitModel.account_id == user_id,
    ).first()
    if not habit:
        raise HTTPException(status_code=404, detail="Habit not found")
    habit.is_archived = True
    db.commit()


@router.post("/habits/{habit_id}/restore")
def restore_habit(habit_id: int, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    habit = db.query(HabitModel).filter(
        HabitModel.habit_id == habit_id, HabitModel.account_id == user_id,
    ).first()
    if not habit:
        raise HTTPException(status_code=404, detail="Habit not found")
    habit.is_archived = False
    db.commit()
    return {"ok": True}


class CreateHabitRequest(BaseModel):
    title: str
    freq: str = "DAILY"
    interval: int = 1
    start_date: str | None = None
    active_until: str | None = None
    by_weekday: str | None = None
    by_monthday: int | None = None
    level: int = 1
    category_id: int | None = None
    note: str | None = None
    reminder_time: str | None = None  # HH:MM
    habit_type: str = "binary"         # 'binary' | 'counter'
    target_count: int | None = None
    unit_label: str | None = None


@router.post("/habits", status_code=201)
def create_habit(body: CreateHabitRequest, request: Request, db: Session = Depends(get_db)):
    from app.application.habits import CreateHabitUseCase
    user_id = get_user_id(request, db)
    start = body.start_date or today_local().isoformat()
    parse_date(start, "начало")
    parse_date(body.active_until, "действует до")
    parse_time(body.reminder_time, "напоминание")
    own_work_category(db, user_id, body.category_id)
    try:
        habit_id = CreateHabitUseCase(db).execute(
            account_id=user_id,
            title=body.title,
            freq=body.freq,
            interval=body.interval,
            start_date=start,
            active_until=body.active_until,
            by_weekday=body.by_weekday,
            by_monthday=body.by_monthday,
            level=body.level,
            category_id=body.category_id,
            note=body.note,
            reminder_time=body.reminder_time,
            habit_type=body.habit_type,
            target_count=body.target_count,
            unit_label=body.unit_label,
            actor_user_id=user_id,
        )
    except ValueError as e:  # HabitValidationError, RecurrenceRuleValidationError
        raise HTTPException(status_code=400, detail=str(e))
    return {"id": habit_id}


@router.post("/habits/{habit_id}/increment-today")
def increment_habit_today(habit_id: int, request: Request, db: Session = Depends(get_db)):
    from app.application.habits import IncrementHabitCountUseCase, HabitValidationError
    user_id = get_user_id(request, db)
    try:
        result = IncrementHabitCountUseCase(db).execute(habit_id, user_id, actor_user_id=user_id)
    except HabitValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return result


@router.post("/habits/{habit_id}/decrement-today")
def decrement_habit_today(habit_id: int, request: Request, db: Session = Depends(get_db)):
    from app.application.habits import DecrementHabitCountUseCase, HabitValidationError
    user_id = get_user_id(request, db)
    try:
        result = DecrementHabitCountUseCase(db).execute(habit_id, user_id, actor_user_id=user_id)
    except HabitValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return result


@router.post("/habits/occurrences/{occurrence_id}/complete")
def complete_habit_occurrence(occurrence_id: int, request: Request, db: Session = Depends(get_db)):
    from app.application.habits import CompleteHabitOccurrenceUseCase
    user_id = get_user_id(request, db)
    try:
        CompleteHabitOccurrenceUseCase(db).execute(occurrence_id, user_id, actor_user_id=user_id)
    except ValueError as e:  # ошибки правил; прочее — честная 500 в журнал
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True}


@router.post("/task-occurrences/{occurrence_id}/complete")
def complete_task_occurrence(occurrence_id: int, request: Request, db: Session = Depends(get_db)):
    from app.application.task_templates import CompleteTaskOccurrenceUseCase
    user_id = get_user_id(request, db)
    try:
        CompleteTaskOccurrenceUseCase(db).execute(
            occurrence_id=occurrence_id, account_id=user_id, actor_user_id=user_id
        )
    except ValueError as e:  # ошибки правил; прочее — честная 500 в журнал
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True}


@router.post("/task-occurrences/{occurrence_id}/uncomplete")
def uncomplete_task_occurrence(occurrence_id: int, request: Request, db: Session = Depends(get_db)):
    """Снять выполнение вхождения повторяющейся задачи (undo)."""
    from app.application.task_templates import UncompleteTaskOccurrenceUseCase
    user_id = get_user_id(request, db)
    try:
        UncompleteTaskOccurrenceUseCase(db).execute(
            occurrence_id=occurrence_id, account_id=user_id, actor_user_id=user_id
        )
    except ValueError as e:  # ошибки правил; прочее — честная 500 в журнал
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True}
