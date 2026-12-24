"""
GET  /api/v2/tasks                       — list tasks (with filters + category emoji)
GET  /api/v2/work-categories             — list work categories (for task modal)
POST /api/v2/tasks                       — create a task (once or recurring)
POST /api/v2/tasks/{id}/complete         — complete a task
POST /api/v2/tasks/{id}/archive          — archive a task
POST /api/v2/tasks/{id}/board-status     — move task to kanban column
GET  /api/v2/task-presets                — list user task presets
GET  /api/v2/reminder-presets            — list user reminder time presets
"""
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Request, Query, HTTPException
from pydantic import BaseModel, field_serializer
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.infrastructure.db.session import get_db
from app.api.v2.deps import get_user_id
from app.api.v2.ownership import own_fin_category, own_list, own_work_category
from app.api.v2.parsing import parse_date, parse_time
from app.application.id_sequence import next_entity_id
from app.domain.recurrence import CHAINABLE_FREQ
from app.infrastructure.db.models import TaskModel, WorkCategory, TaskTemplateModel, TaskOccurrence, RecurrenceRuleModel, TaskProjectTagModel
from app.application.occurrence_dates import TASK_OCC_DATE, effective_date
from app.utils.clock import as_utc, today_local

router = APIRouter()

# Самое раннее время, aware — ключ сортировки для дат без значения.
_EPOCH = datetime.min.replace(tzinfo=timezone.utc)


class TaskItem(BaseModel):
    task_id: int
    title: str
    note: str | None
    status: str
    due_date: date | None
    due_time: str | None = None
    due_kind: str | None = None
    completed_at: datetime | None
    project_id: int | None
    list_id: int | None = None
    category_id: int | None
    category_emoji: str | None
    is_overdue: bool
    is_recurring: bool = False
    occurrence_id: int | None = None
    tag_ids: list[int] = []

    @field_serializer("due_date")
    def _date(self, v: date | None) -> str | None:
        return v.isoformat() if v else None

    @field_serializer("completed_at")
    def _dt(self, v: datetime | None) -> str | None:
        return v.isoformat() if v else None


@router.get("/tasks", response_model=list[TaskItem])
def list_tasks(
    request: Request,
    status: str = Query("ACTIVE"),
    project_id: int | None = Query(None),
    list_id: int | None = Query(None),
    limit: int = Query(100, le=500),
    db: Session = Depends(get_db),
):
    user_id = get_user_id(request, db)
    today = today_local()

    q = db.query(TaskModel).filter(TaskModel.account_id == user_id)
    if status in ("ACTIVE", "DONE", "ARCHIVED"):
        q = q.filter(TaskModel.status == status)
    if project_id is not None:
        q = q.filter(TaskModel.project_id == project_id)
    if list_id is not None:
        q = q.filter(TaskModel.list_id == list_id)

    if status == "DONE":
        tasks = q.order_by(TaskModel.completed_at.desc()).limit(limit).all()
    else:
        tasks = q.order_by(TaskModel.due_date.asc().nullslast(), TaskModel.task_id.desc()).limit(limit).all()

    # Batch-load category emojis for regular tasks
    cat_ids = {t.category_id for t in tasks if t.category_id}
    emoji_map: dict[int, str] = {}
    if cat_ids:
        cats = db.query(WorkCategory).filter(
            WorkCategory.category_id.in_(cat_ids), WorkCategory.account_id == user_id,
        ).all()
        emoji_map = {c.category_id: c.emoji for c in cats if c.emoji}

    regular_items = [
        TaskItem(
            task_id=t.task_id,
            title=t.title,
            note=t.note,
            status=t.status,
            due_date=t.due_date,
            completed_at=t.completed_at,
            project_id=t.project_id,
            list_id=t.list_id,
            category_id=t.category_id,
            category_emoji=emoji_map.get(t.category_id) if t.category_id else None,
            is_overdue=(
                t.due_date is not None
                and t.due_date < today
                and t.status == "ACTIVE"
            ),
        )
        for t in tasks
    ]

    # --- Recurring task occurrences (project_id filter skips them) ---
    if project_id is not None or status == "ARCHIVED":
        return regular_items

    if status == "ACTIVE":
        occ_q = (
            db.query(TaskOccurrence, TaskTemplateModel)
            .join(TaskTemplateModel, TaskOccurrence.template_id == TaskTemplateModel.template_id)
            .filter(
                TaskOccurrence.account_id == user_id,
                TaskOccurrence.status == "ACTIVE",
                # Перенос экземпляра живёт в display_date: перенесённая на
                # завтра задача не должна оставаться в сегодняшнем списке.
                TASK_OCC_DATE <= today,
                TaskTemplateModel.is_archived == False,  # noqa: E712
            )
            .order_by(TASK_OCC_DATE.asc())
            .limit(limit)
        )
    else:  # DONE
        occ_q = (
            db.query(TaskOccurrence, TaskTemplateModel)
            .join(TaskTemplateModel, TaskOccurrence.template_id == TaskTemplateModel.template_id)
            .filter(
                TaskOccurrence.account_id == user_id,
                TaskOccurrence.status == "DONE",
                TaskTemplateModel.is_archived == False,  # noqa: E712
            )
            .order_by(TaskOccurrence.completed_at.desc())
            .limit(limit)
        )

    occ_rows = occ_q.all()

    # Batch-load category emojis for templates
    tmpl_cat_ids = {tmpl.category_id for _, tmpl in occ_rows if tmpl.category_id}
    tmpl_emoji_map: dict[int, str] = {}
    if tmpl_cat_ids:
        tmpl_cats = db.query(WorkCategory).filter(
            WorkCategory.category_id.in_(tmpl_cat_ids), WorkCategory.account_id == user_id,
        ).all()
        tmpl_emoji_map = {c.category_id: c.emoji for c in tmpl_cats if c.emoji}

    occ_items = [
        TaskItem(
            task_id=occ.id,          # use occurrence id as task_id
            title=tmpl.title,
            note=tmpl.note,
            status=occ.status,
            due_date=effective_date(occ),
            completed_at=occ.completed_at,
            project_id=None,
            category_id=tmpl.category_id,
            category_emoji=tmpl_emoji_map.get(tmpl.category_id) if tmpl.category_id else None,
            is_overdue=(effective_date(occ) < today and occ.status == "ACTIVE"),
            is_recurring=True,
            occurrence_id=occ.id,
        )
        for occ, tmpl in occ_rows
    ]

    # Merge: sort by due_date asc (None last) for ACTIVE, by completed_at desc for DONE
    all_items = regular_items + occ_items
    if status == "DONE":
        # Без даты выполнения — в конец; время приводим к aware UTC, иначе
        # naive datetime.min не сравнить с aware из Postgres.
        all_items.sort(key=lambda x: (x.completed_at is not None,
                                      as_utc(x.completed_at) if x.completed_at else _EPOCH),
                       reverse=True)
    else:
        all_items.sort(key=lambda x: (x.due_date is None, x.due_date or date.max))

    return all_items


class WorkCategoryItem(BaseModel):
    category_id: int
    title: str
    emoji: str | None


class WorkCategoryFullItem(BaseModel):
    category_id: int
    title: str
    emoji: str | None
    is_archived: bool
    slug: str | None = None
    is_system: bool = False


def _seed_system_work_categories(db: Session, user_id: int) -> None:
    """Ensure predefined system categories exist for the user."""
    # slug-based system categories (idempotent)
    system_slugs = [
        ("Отпуск", "🏖️", "vacation"),
        ("День рождения", "🎂", "birthday"),
    ]
    for title, emoji, slug in system_slugs:
        exists = db.query(WorkCategory).filter(
            WorkCategory.account_id == user_id,
            WorkCategory.slug == slug,
        ).first()
        if not exists:
            try:
                cat = WorkCategory(
                    # Не последовательностью Postgres: она не знает номеров из
                    # журнала, столкновение молча съедалось rollback'ом ниже.
                    category_id=next_entity_id(db, event_type="work_category_created",
                                               payload_key="category_id",
                                               column=WorkCategory.category_id),
                    account_id=user_id,
                    title=title,
                    emoji=emoji,
                    slug=slug,
                    is_system=True,
                )
                db.add(cat)
                db.commit()
            except Exception:
                db.rollback()  # concurrent insert


@router.get("/work-categories", response_model=list[WorkCategoryFullItem])
def list_work_categories(request: Request, db: Session = Depends(get_db), include_archived: bool = Query(False)):
    user_id = get_user_id(request, db)
    _seed_system_work_categories(db, user_id)
    q = db.query(WorkCategory).filter(WorkCategory.account_id == user_id)
    if not include_archived:
        q = q.filter(WorkCategory.is_archived == False)  # noqa: E712
    cats = q.order_by(WorkCategory.title).all()
    return [
        WorkCategoryFullItem(
            category_id=c.category_id, title=c.title, emoji=c.emoji,
            is_archived=c.is_archived, slug=c.slug, is_system=c.is_system,
        )
        for c in cats
    ]


class CreateWorkCategoryRequest(BaseModel):
    title: str
    emoji: str | None = None


@router.post("/work-categories", status_code=201)
def create_work_category(
    body: CreateWorkCategoryRequest, request: Request, db: Session = Depends(get_db)
):
    from app.application.work_categories import CreateWorkCategoryUseCase, WorkCategoryValidationError
    user_id = get_user_id(request, db)
    try:
        category_id = CreateWorkCategoryUseCase(db).execute(
            account_id=user_id,
            title=body.title,
            emoji=body.emoji,
            actor_user_id=user_id,
        )
    except WorkCategoryValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"category_id": category_id}


class UpdateWorkCategoryRequest(BaseModel):
    title: str | None = None
    emoji: str | None = None


@router.patch("/work-categories/{category_id}")
def update_work_category(
    category_id: int,
    body: UpdateWorkCategoryRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    from app.application.work_categories import UpdateWorkCategoryUseCase, WorkCategoryValidationError
    user_id = get_user_id(request, db)
    try:
        kwargs: dict = dict(category_id=category_id, account_id=user_id, actor_user_id=user_id)
        if "title" in body.model_fields_set:
            kwargs["title"] = body.title
        if "emoji" in body.model_fields_set:
            kwargs["emoji"] = body.emoji
        UpdateWorkCategoryUseCase(db).execute(**kwargs)
    except WorkCategoryValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True}


@router.post("/work-categories/{category_id}/archive")
def archive_work_category(category_id: int, request: Request, db: Session = Depends(get_db)):
    from app.application.work_categories import ArchiveWorkCategoryUseCase, WorkCategoryValidationError
    user_id = get_user_id(request, db)
    cat = db.query(WorkCategory).filter(
        WorkCategory.category_id == category_id,
        WorkCategory.account_id == user_id,
    ).first()
    if cat and cat.is_system:
        raise HTTPException(status_code=400, detail="Системную категорию нельзя архивировать")
    try:
        ArchiveWorkCategoryUseCase(db).execute(category_id, user_id, actor_user_id=user_id)
    except WorkCategoryValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True}


@router.post("/work-categories/{category_id}/restore")
def restore_work_category(category_id: int, request: Request, db: Session = Depends(get_db)):
    from app.application.work_categories import UnarchiveWorkCategoryUseCase, WorkCategoryValidationError
    user_id = get_user_id(request, db)
    try:
        UnarchiveWorkCategoryUseCase(db).execute(category_id, user_id, actor_user_id=user_id)
    except WorkCategoryValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True}


class CreateTaskRequest(BaseModel):
    # Mode
    mode: str = "once"  # "once" or "recurring"

    # Common
    title: str
    note: str | None = None
    category_id: int | None = None

    # One-time fields
    due_kind: str = "NONE"  # NONE | DATE | DATETIME | WINDOW
    due_date: str | None = None
    due_time: str | None = None
    due_start_time: str | None = None  # for WINDOW mode
    due_end_time: str | None = None    # for WINDOW mode
    reminders: list[dict] | None = None  # [{offset_minutes: -15}, ...]
    multi_dates: str | None = None  # comma-separated ISO dates
    requires_expense: bool = False
    suggested_expense_category_id: int | None = None
    suggested_amount: str | None = None
    list_id: int | None = None  # trip container link

    # Recurring fields
    freq: str | None = None  # DAILY, WEEKLY, MONTHLY, YEARLY
    interval: int = 1
    start_date: str | None = None
    active_until: str | None = None
    by_weekday: str | None = None  # "MO,TU,FR" or "0,1,4"
    by_monthday: int | None = None  # 1-31
    # SCHEDULE — даты по календарю; COMPLETION — следующая задача через
    # interval единиц freq после закрытия предыдущей (одна активная за раз).
    anchor: str = "SCHEDULE"


@router.post("/tasks", status_code=201)
def create_task(body: CreateTaskRequest, request: Request, db: Session = Depends(get_db)):
    from app.application.tasks_usecases import CreateTaskUseCase
    user_id = get_user_id(request, db)
    own_work_category(db, user_id, body.category_id)
    own_fin_category(db, user_id, body.suggested_expense_category_id)
    own_list(db, user_id, body.list_id)

    if body.mode == "recurring":
        from app.application.task_templates import CreateTaskTemplateUseCase
        parse_date(body.start_date, "начало")
        parse_date(body.active_until, "действует до")
        try:
            template_id = CreateTaskTemplateUseCase(db).execute(
                account_id=user_id,
                title=body.title,
                freq=body.freq or "DAILY",
                interval=body.interval,
                start_date=body.start_date or today_local().isoformat(),
                note=body.note,
                active_until=body.active_until,
                category_id=body.category_id,
                by_weekday=body.by_weekday,
                by_monthday=body.by_monthday,
                anchor=body.anchor,
                actor_user_id=user_id,
            )
        except ValueError as e:  # TaskTemplateValidationError, RecurrenceRuleValidationError
            raise HTTPException(status_code=400, detail=str(e))
        return {"id": template_id}

    # mode == "once"
    # Handle multi-dates
    if body.multi_dates:
        dates = [d.strip() for d in body.multi_dates.split(",") if d.strip()]
        for d in dates:
            parse_date(d, "дата задачи")
        ids = []
        for d in dates:
            try:
                task_id = CreateTaskUseCase(db).execute(
                    account_id=user_id,
                    title=body.title,
                    note=body.note,
                    due_kind="DATE",
                    due_date=d,
                    category_id=body.category_id,
                    actor_user_id=user_id,
                )
                ids.append(task_id)
            except ValueError as e:  # TaskValidationError, DueSpecValidationError
                raise HTTPException(status_code=400, detail=str(e))
        return {"ids": ids}

    # Single task
    parse_date(body.due_date, "срок")
    for value, what in ((body.due_time, "время"), (body.due_start_time, "начало окна"),
                        (body.due_end_time, "конец окна")):
        parse_time(value, what)
    try:
        task_id = CreateTaskUseCase(db).execute(
            account_id=user_id,
            title=body.title,
            note=body.note,
            due_kind=body.due_kind,
            due_date=body.due_date,
            due_time=body.due_time,
            due_start_time=body.due_start_time,
            due_end_time=body.due_end_time,
            category_id=body.category_id,
            actor_user_id=user_id,
            reminders=body.reminders,
            requires_expense=body.requires_expense,
            suggested_expense_category_id=body.suggested_expense_category_id,
            suggested_amount=body.suggested_amount,
        )
    except ValueError as e:  # TaskValidationError, DueSpecValidationError
        raise HTTPException(status_code=400, detail=str(e))
    # Set list_id directly on the read model (not event-sourced)
    if body.list_id is not None:
        task = db.query(TaskModel).filter(TaskModel.task_id == task_id).first()
        if task:
            task.list_id = body.list_id
            db.commit()
    return {"id": task_id}


# ── Reorder tasks (manual sort order for dashboard today-block) ──────────────

class ReorderTasksRequest(BaseModel):
    ordered_ids: list[int]


@router.post("/tasks/reorder")
def reorder_tasks(body: ReorderTasksRequest, request: Request, db: Session = Depends(get_db)):
    """Persist manual_order for a list of task IDs (0-based index).

    Only tasks belonging to the authenticated user are accepted.
    Tasks not in the list are left untouched.
    """
    user_id = get_user_id(request, db)
    if not body.ordered_ids:
        return {"ok": True}

    # Verify ownership — fetch all tasks in one query
    tasks = db.query(TaskModel).filter(
        TaskModel.task_id.in_(body.ordered_ids),
    ).all()

    task_map = {t.task_id: t for t in tasks}
    for tid in body.ordered_ids:
        t = task_map.get(tid)
        if t is None or t.account_id != user_id:
            raise HTTPException(status_code=404, detail="Задача не найдена")

    # Assign 0-based positions
    for idx, tid in enumerate(body.ordered_ids):
        task_map[tid].manual_order = idx

    db.commit()
    return {"ok": True}


@router.post("/tasks/{task_id}/complete")
def complete_task(task_id: int, request: Request, db: Session = Depends(get_db)):
    from fastapi import HTTPException
    from app.application.tasks_usecases import CompleteTaskUseCase, TaskValidationError
    from app.readmodels.projectors.xp import preview_task_xp

    user_id = get_user_id(request, db)
    task = db.query(TaskModel).filter(
        TaskModel.task_id == task_id,
        TaskModel.account_id == user_id,
    ).first()
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    due_date = task.due_date
    try:
        CompleteTaskUseCase(db).execute(task_id=task_id, account_id=user_id, actor_user_id=user_id)
    except TaskValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))

    today_msk = today_local()
    xp = preview_task_xp(due_date, today_msk)
    days_early = (due_date - today_msk).days if due_date and today_msk < due_date else 0
    days_overdue = (today_msk - due_date).days if due_date and today_msk > due_date else 0
    return {
        "ok": True,
        "xp_gained": xp,
        "context": {
            "is_early": days_early > 0,
            "days_early": days_early,
            "days_overdue": days_overdue,
        },
    }


@router.post("/tasks/{task_id}/uncomplete")
def uncomplete_task(task_id: int, request: Request, db: Session = Depends(get_db)):
    """Снять выполнение задачи (undo). Возвращает её в ACTIVE."""
    from fastapi import HTTPException
    from app.application.tasks_usecases import UncompleteTaskUseCase, TaskValidationError

    user_id = get_user_id(request, db)
    try:
        UncompleteTaskUseCase(db).execute(task_id=task_id, account_id=user_id, actor_user_id=user_id)
    except TaskValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True}


@router.post("/tasks/{task_id}/archive")
def archive_task(task_id: int, request: Request, db: Session = Depends(get_db)):
    from fastapi import HTTPException
    from app.application.tasks_usecases import ArchiveTaskUseCase, TaskValidationError
    user_id = get_user_id(request, db)
    try:
        ArchiveTaskUseCase(db).execute(task_id=task_id, account_id=user_id, actor_user_id=user_id)
    except TaskValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True}


@router.get("/tasks/{task_id}", response_model=TaskItem)
def get_task(task_id: int, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    today = today_local()
    task = db.query(TaskModel).filter(
        TaskModel.task_id == task_id,
        TaskModel.account_id == user_id,
    ).first()
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    emoji = None
    if task.category_id:
        cat = db.query(WorkCategory).filter(
            WorkCategory.category_id == task.category_id, WorkCategory.account_id == user_id,
        ).first()
        emoji = cat.emoji if cat else None
    tag_ids = [
        row.project_tag_id for row in
        db.query(TaskProjectTagModel).filter(TaskProjectTagModel.task_id == task.task_id).all()
    ]
    return TaskItem(
        task_id=task.task_id,
        title=task.title,
        note=task.note,
        status=task.status,
        due_date=task.due_date,
        due_time=task.due_time.strftime("%H:%M") if task.due_time else None,
        due_kind=task.due_kind,
        completed_at=task.completed_at,
        project_id=task.project_id,
        list_id=task.list_id,
        category_id=task.category_id,
        category_emoji=emoji,
        is_overdue=(task.due_date is not None and task.due_date < today and task.status == "ACTIVE"),
        tag_ids=tag_ids,
    )


class UpdateTaskRequest(BaseModel):
    title: str | None = None
    note: str | None = None
    due_date: str | None = None
    due_time: str | None = None
    category_id: int | None = None
    list_id: int | None = None


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, body: UpdateTaskRequest, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    task = db.query(TaskModel).filter(
        TaskModel.task_id == task_id,
        TaskModel.account_id == user_id,
    ).first()
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    fields = body.model_fields_set
    if "title" in fields:
        if not body.title or not body.title.strip():
            raise HTTPException(status_code=400, detail="Название не может быть пустым")
        task.title = body.title.strip()
    if "note" in fields:
        task.note = body.note or None
    if "due_date" in fields:
        if body.due_date:
            task.due_date = parse_date(body.due_date, "срок")
            task.due_kind = "DATETIME" if task.due_time else "DATE"
        elif task.due_date is not None:
            # Дату можно поменять, но не снять: иначе запрет на создание
            # задач без даты обходился бы в два клика — создал с датой,
            # стёр. Задачи, заведённые до этого правила, под запрет не
            # попадают: у них снимать уже нечего, и правка остального
            # (название, заметка) не должна упираться в 400.
            raise HTTPException(status_code=400, detail="У задачи должна быть дата")
    if "due_time" in fields:
        if body.due_time:
            parsed = parse_time(body.due_time, "время")
            task.due_time = parsed
            if task.due_date:
                task.due_kind = "DATETIME"
        else:
            task.due_time = None
            if task.due_date and task.due_kind == "DATETIME":
                task.due_kind = "DATE"
    if "category_id" in fields:
        own_work_category(db, user_id, body.category_id)
        task.category_id = body.category_id
    if "list_id" in fields:
        own_list(db, user_id, body.list_id)
        task.list_id = body.list_id
    db.commit()
    return {"ok": True}


# ── Task reminders CRUD (event-sourced) ─────────────────────────────────────

class TaskReminderItem(BaseModel):
    id: int
    reminder_kind: str  # OFFSET | FIXED_TIME
    offset_minutes: int
    fixed_time: str | None


class AddReminderRequest(BaseModel):
    reminder_kind: str = "OFFSET"
    offset_minutes: int | None = None
    fixed_time: str | None = None  # "HH:MM"


def _serialize_reminder(r) -> TaskReminderItem:
    return TaskReminderItem(
        id=r.id,
        reminder_kind=r.reminder_kind,
        offset_minutes=r.offset_minutes,
        fixed_time=r.fixed_time.strftime("%H:%M") if r.fixed_time else None,
    )


def _current_reminders_payload(db: Session, task_id: int) -> list[dict]:
    from app.infrastructure.db.models import TaskReminderModel
    rows = db.query(TaskReminderModel).filter(TaskReminderModel.task_id == task_id).all()
    result = []
    for r in rows:
        if r.reminder_kind == "FIXED_TIME":
            result.append({
                "reminder_kind": "FIXED_TIME",
                "fixed_time": r.fixed_time.strftime("%H:%M") if r.fixed_time else None,
            })
        else:
            result.append({
                "reminder_kind": "OFFSET",
                "offset_minutes": r.offset_minutes,
            })
    return result


def _compatible_with_due_kind(rem: dict, due_kind: str) -> bool:
    """Drop legacy reminders that don't match the current due_kind.

    When due_kind changes (e.g. DATETIME → DATE) old OFFSET reminders are
    kept in the DB but become invalid for validation. When the user mutates
    reminders we silently drop them so the op succeeds.
    """
    kind = rem.get("reminder_kind", "OFFSET")
    if kind == "FIXED_TIME":
        return due_kind == "DATE"
    return due_kind in ("DATETIME", "WINDOW")


@router.get("/tasks/{task_id}/reminders", response_model=list[TaskReminderItem])
def list_task_reminders(task_id: int, request: Request, db: Session = Depends(get_db)):
    from app.infrastructure.db.models import TaskReminderModel
    user_id = get_user_id(request, db)
    task = db.query(TaskModel).filter(
        TaskModel.task_id == task_id,
        TaskModel.account_id == user_id,
    ).first()
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    rows = db.query(TaskReminderModel).filter(TaskReminderModel.task_id == task_id).all()
    return [_serialize_reminder(r) for r in rows]


@router.post("/tasks/{task_id}/reminders", response_model=list[TaskReminderItem])
def add_task_reminder(task_id: int, body: AddReminderRequest, request: Request, db: Session = Depends(get_db)):
    from app.infrastructure.db.models import TaskReminderModel
    from app.application.tasks_usecases import UpdateTaskUseCase
    from app.domain.task_due_spec import ReminderSpecValidationError

    user_id = get_user_id(request, db)
    task = db.query(TaskModel).filter(
        TaskModel.task_id == task_id,
        TaskModel.account_id == user_id,
    ).first()
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    current = _current_reminders_payload(db, task_id)
    # Drop legacy reminders incompatible with current due_kind so the update
    # passes validation and the user doesn't get stuck with old entries
    current = [r for r in current if _compatible_with_due_kind(r, task.due_kind)]
    new_rem: dict = {"reminder_kind": body.reminder_kind}
    if body.reminder_kind == "FIXED_TIME":
        if not body.fixed_time:
            raise HTTPException(status_code=400, detail="fixed_time обязателен")
        new_rem["fixed_time"] = body.fixed_time
    else:
        if body.offset_minutes is None:
            raise HTTPException(status_code=400, detail="offset_minutes обязателен")
        new_rem["offset_minutes"] = body.offset_minutes

    new_list = current + [new_rem]
    try:
        UpdateTaskUseCase(db).execute(task_id, user_id, actor_user_id=user_id, reminders=new_list)
    except ReminderSpecValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))

    rows = db.query(TaskReminderModel).filter(TaskReminderModel.task_id == task_id).all()
    return [_serialize_reminder(r) for r in rows]


@router.delete("/tasks/{task_id}/reminders/{reminder_id}")
def delete_task_reminder(task_id: int, reminder_id: int, request: Request, db: Session = Depends(get_db)):
    from app.infrastructure.db.models import TaskReminderModel
    from app.application.tasks_usecases import UpdateTaskUseCase

    user_id = get_user_id(request, db)
    task = db.query(TaskModel).filter(
        TaskModel.task_id == task_id,
        TaskModel.account_id == user_id,
    ).first()
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    target = db.query(TaskReminderModel).filter(
        TaskReminderModel.id == reminder_id,
        TaskReminderModel.task_id == task_id,
    ).first()
    if not target:
        raise HTTPException(status_code=404, detail="Напоминание не найдено")

    # Rebuild list without the deleted one, also dropping legacy reminders
    # incompatible with the current due_kind (auto-migration on touch)
    current_rows = db.query(TaskReminderModel).filter(
        TaskReminderModel.task_id == task_id,
        TaskReminderModel.id != reminder_id,
    ).all()
    new_list = []
    for r in current_rows:
        if r.reminder_kind == "FIXED_TIME":
            rem_dict = {
                "reminder_kind": "FIXED_TIME",
                "fixed_time": r.fixed_time.strftime("%H:%M") if r.fixed_time else None,
            }
        else:
            rem_dict = {
                "reminder_kind": "OFFSET",
                "offset_minutes": r.offset_minutes,
            }
        if _compatible_with_due_kind(rem_dict, task.due_kind):
            new_list.append(rem_dict)

    UpdateTaskUseCase(db).execute(task_id, user_id, actor_user_id=user_id, reminders=new_list)
    return {"ok": True}


@router.delete("/tasks/{task_id}")
def delete_task(task_id: int, request: Request, db: Session = Depends(get_db)):
    from app.application.tasks_usecases import DeleteTaskUseCase, TaskValidationError
    user_id = get_user_id(request, db)
    try:
        DeleteTaskUseCase(db).execute(task_id=task_id, account_id=user_id, actor_user_id=user_id)
    except TaskValidationError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"ok": True}


@router.post("/tasks/{task_id}/duplicate")
def duplicate_task(task_id: int, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    task = db.query(TaskModel).filter(
        TaskModel.task_id == task_id,
        TaskModel.account_id == user_id,
    ).first()
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    new_task = TaskModel(
        account_id=user_id,
        title=f"{task.title} (копия)",
        note=task.note,
        due_kind=task.due_kind,
        due_date=task.due_date,
        due_time=task.due_time,
        category_id=task.category_id,
        project_id=task.project_id,
        status="ACTIVE",
    )
    db.add(new_task)
    db.commit()
    return {"id": new_task.task_id}


class BoardStatusRequest(BaseModel):
    board_status: str


@router.post("/tasks/{task_id}/board-status")
def update_board_status(
    task_id: int,
    body: BoardStatusRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    from fastapi import HTTPException
    from app.application.projects import ChangeTaskBoardStatusUseCase, ProjectValidationError
    user_id = get_user_id(request, db)
    try:
        ChangeTaskBoardStatusUseCase(db).execute(task_id, user_id, body.board_status)
    except ProjectValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True}


# --- Task Presets ---

class TaskPresetItem(BaseModel):
    id: int
    name: str
    title_template: str
    description_template: str | None
    default_task_category_id: int | None
    is_active: bool = True
    sort_order: int = 0


@router.get("/task-presets", response_model=list[TaskPresetItem])
def list_task_presets(request: Request, db: Session = Depends(get_db), include_inactive: bool = Query(False)):
    from app.infrastructure.db.models import TaskPresetModel
    user_id = get_user_id(request, db)
    q = db.query(TaskPresetModel).filter(TaskPresetModel.account_id == user_id)
    if not include_inactive:
        q = q.filter(TaskPresetModel.is_active == True)  # noqa: E712
    presets = q.order_by(TaskPresetModel.sort_order, TaskPresetModel.id).all()
    return [TaskPresetItem(
        id=p.id, name=p.name, title_template=p.title_template,
        description_template=p.description_template,
        default_task_category_id=p.default_task_category_id,
        is_active=p.is_active, sort_order=p.sort_order,
    ) for p in presets]


class CreateTaskPresetRequest(BaseModel):
    name: str
    title_template: str
    description_template: str | None = None
    default_task_category_id: int | None = None


@router.post("/task-presets", status_code=201)
def create_task_preset(body: CreateTaskPresetRequest, request: Request, db: Session = Depends(get_db)):
    from app.infrastructure.db.models import TaskPresetModel
    user_id = get_user_id(request, db)
    if not body.name.strip():
        raise HTTPException(status_code=400, detail="Название шаблона не может быть пустым")
    if not body.title_template.strip():
        raise HTTPException(status_code=400, detail="Заголовок задачи не может быть пустым")
    max_order = db.query(func.coalesce(func.max(TaskPresetModel.sort_order), 0)).filter(
        TaskPresetModel.account_id == user_id
    ).scalar()
    own_work_category(db, user_id, body.default_task_category_id)
    preset = TaskPresetModel(
        account_id=user_id,
        name=body.name.strip(),
        title_template=body.title_template.strip(),
        description_template=body.description_template,
        default_task_category_id=body.default_task_category_id,
        sort_order=max_order + 1,
    )
    db.add(preset)
    db.commit()
    return {"id": preset.id}


class UpdateTaskPresetRequest(BaseModel):
    name: str | None = None
    title_template: str | None = None
    description_template: str | None = None
    default_task_category_id: int | None = None
    is_active: bool | None = None


@router.patch("/task-presets/{preset_id}")
def update_task_preset(preset_id: int, body: UpdateTaskPresetRequest, request: Request, db: Session = Depends(get_db)):
    from app.infrastructure.db.models import TaskPresetModel
    user_id = get_user_id(request, db)
    preset = db.query(TaskPresetModel).filter(TaskPresetModel.id == preset_id, TaskPresetModel.account_id == user_id).first()
    if not preset:
        raise HTTPException(status_code=404, detail="Шаблон не найден")
    fields = body.model_fields_set
    if "name" in fields:
        preset.name = body.name.strip() if body.name else preset.name
    if "title_template" in fields:
        preset.title_template = body.title_template.strip() if body.title_template else preset.title_template
    if "description_template" in fields:
        preset.description_template = body.description_template
    if "default_task_category_id" in fields:
        own_work_category(db, user_id, body.default_task_category_id)
        preset.default_task_category_id = body.default_task_category_id
    if "is_active" in fields:
        preset.is_active = body.is_active
    db.commit()
    return {"ok": True}


class MovePresetRequest(BaseModel):
    direction: str  # "up" or "down"


@router.post("/task-presets/{preset_id}/move")
def move_task_preset(preset_id: int, body: MovePresetRequest, request: Request, db: Session = Depends(get_db)):
    from app.infrastructure.db.models import TaskPresetModel
    user_id = get_user_id(request, db)
    preset = db.query(TaskPresetModel).filter(TaskPresetModel.id == preset_id, TaskPresetModel.account_id == user_id).first()
    if not preset:
        raise HTTPException(status_code=404, detail="Шаблон не найден")
    if body.direction == "up":
        neighbor = db.query(TaskPresetModel).filter(
            TaskPresetModel.account_id == user_id,
            TaskPresetModel.sort_order < preset.sort_order
        ).order_by(TaskPresetModel.sort_order.desc()).first()
    else:
        neighbor = db.query(TaskPresetModel).filter(
            TaskPresetModel.account_id == user_id,
            TaskPresetModel.sort_order > preset.sort_order
        ).order_by(TaskPresetModel.sort_order.asc()).first()
    if neighbor:
        preset.sort_order, neighbor.sort_order = neighbor.sort_order, preset.sort_order
        db.commit()
    return {"ok": True}


# --- Reminder Presets ---

class ReminderPresetItem(BaseModel):
    id: int
    label: str
    offset_minutes: int


@router.get("/reminder-presets", response_model=list[ReminderPresetItem])
def list_reminder_presets(request: Request, db: Session = Depends(get_db)):
    from app.infrastructure.db.models import UserReminderTimePreset
    user_id = get_user_id(request, db)
    presets = (
        db.query(UserReminderTimePreset)
        .filter(UserReminderTimePreset.account_id == user_id)
        .order_by(UserReminderTimePreset.sort_order)
        .all()
    )
    return [ReminderPresetItem(id=p.id, label=p.label, offset_minutes=p.offset_minutes) for p in presets]


# --- Task Templates (recurring) ---

class TaskTemplateItem(BaseModel):
    template_id: int
    title: str
    note: str | None
    category_id: int | None
    category_emoji: str | None
    freq: str
    interval: int
    anchor: str
    active_from: date
    active_until: date | None
    is_archived: bool
    next_occurrence: date | None

    @field_serializer("active_from", "active_until", "next_occurrence")
    def _ser_date(self, v):
        return v.isoformat() if v else None


@router.get("/task-templates", response_model=list[TaskTemplateItem])
def list_task_templates(request: Request, db: Session = Depends(get_db), archived: bool = Query(False)):
    from app.infrastructure.db.models import RecurrenceRuleModel
    user_id = get_user_id(request, db)

    q = db.query(TaskTemplateModel).filter(TaskTemplateModel.account_id == user_id)
    if not archived:
        q = q.filter(TaskTemplateModel.is_archived == False)  # noqa: E712
    else:
        q = q.filter(TaskTemplateModel.is_archived == True)  # noqa: E712

    templates = q.order_by(TaskTemplateModel.template_id.desc()).all()

    rule_ids = [t.rule_id for t in templates]
    rules = db.query(RecurrenceRuleModel).filter(RecurrenceRuleModel.rule_id.in_(rule_ids)).all() if rule_ids else []
    rule_map = {r.rule_id: r for r in rules}

    cat_ids = {t.category_id for t in templates if t.category_id}
    emoji_map: dict[int, str] = {}
    if cat_ids:
        cats = db.query(WorkCategory).filter(
            WorkCategory.category_id.in_(cat_ids), WorkCategory.account_id == user_id,
        ).all()
        emoji_map = {c.category_id: c.emoji for c in cats if c.emoji}

    today = today_local()
    next_occ_rows = (
        db.query(TaskOccurrence.template_id, func.min(TASK_OCC_DATE).label("next_date"))
        .filter(
            TaskOccurrence.template_id.in_([t.template_id for t in templates]),
            TaskOccurrence.status == "ACTIVE",
            TASK_OCC_DATE >= today,
        )
        .group_by(TaskOccurrence.template_id)
        .all()
    ) if templates else []
    next_map = {r.template_id: r.next_date for r in next_occ_rows}

    items = []
    for t in templates:
        rule = rule_map.get(t.rule_id)
        items.append(TaskTemplateItem(
            template_id=t.template_id,
            title=t.title,
            note=t.note,
            category_id=t.category_id,
            category_emoji=emoji_map.get(t.category_id) if t.category_id else None,
            freq=rule.freq if rule else "DAILY",
            interval=rule.interval if rule else 1,
            anchor=rule.anchor if rule else "SCHEDULE",
            active_from=t.active_from,
            active_until=t.active_until,
            is_archived=t.is_archived,
            next_occurrence=next_map.get(t.template_id),
        ))
    return items


# ── PATCH task template ──────────────────────────────────────────────────────

class UpdateTaskTemplateRequest(BaseModel):
    title: str | None = None
    note: str | None = None           # "" to clear
    category_id: int | None = None    # 0 to clear
    active_until: str | None = None   # "YYYY-MM-DD" or "" to clear
    freq: str | None = None
    interval: int | None = None
    anchor: str | None = None


@router.patch("/task-templates/{template_id}")
def update_task_template(
    template_id: int,
    body: UpdateTaskTemplateRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = get_user_id(request, db)
    template = db.query(TaskTemplateModel).filter(
        TaskTemplateModel.template_id == template_id,
        TaskTemplateModel.account_id == user_id,
    ).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    fields = body.model_fields_set
    if "title" in fields and body.title:
        template.title = body.title.strip()
    if "note" in fields:
        template.note = body.note.strip() if body.note else None
    if "category_id" in fields:
        own_work_category(db, user_id, body.category_id or None)  # 0 — очистить
        template.category_id = body.category_id if body.category_id else None
    if "active_until" in fields:
        template.active_until = parse_date(body.active_until, "действует до")

    if ("freq" in fields or "interval" in fields or "anchor" in fields) and template.rule_id:
        rule = db.query(RecurrenceRuleModel).filter(
            RecurrenceRuleModel.rule_id == template.rule_id
        ).first()
        if rule:
            if "freq" in fields and body.freq:
                rule.freq = body.freq
            if "interval" in fields and body.interval is not None:
                rule.interval = max(1, body.interval)
            if "anchor" in fields and body.anchor:
                if body.anchor not in ("SCHEDULE", "COMPLETION"):
                    raise HTTPException(status_code=400, detail=f"Неверный режим отсчёта: {body.anchor}")
                if body.anchor == "COMPLETION":
                    if rule.freq not in CHAINABLE_FREQ:
                        raise HTTPException(
                            status_code=400,
                            detail="Отсчёт от даты выполнения возможен только для повторений "
                                   "раз в день/неделю/месяц/год",
                        )
                    # freq становится единицей измерения срока, уточнения дня
                    # недели и числа месяца теряют смысл.
                    rule.by_weekday = None
                    rule.by_monthday = None
                rule.anchor = body.anchor

    db.commit()
    return {"ok": True}


@router.delete("/task-templates/{template_id}", status_code=204)
def archive_task_template(
    template_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = get_user_id(request, db)
    template = db.query(TaskTemplateModel).filter(
        TaskTemplateModel.template_id == template_id,
        TaskTemplateModel.account_id == user_id,
    ).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    template.is_archived = True
    db.commit()


@router.post("/task-templates/{template_id}/restore")
def restore_task_template(
    template_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = get_user_id(request, db)
    template = db.query(TaskTemplateModel).filter(
        TaskTemplateModel.template_id == template_id,
        TaskTemplateModel.account_id == user_id,
    ).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    template.is_archived = False
    db.commit()
    return {"ok": True}


# ── Task Occurrence skip ─────────────────────────────────────────────────────

@router.post("/task-occurrences/{occurrence_id}/skip", status_code=200)
def skip_task_occurrence(occurrence_id: int, request: Request, db: Session = Depends(get_db)):
    from app.application.task_templates import SkipTaskOccurrenceUseCase, TaskTemplateValidationError
    user_id = get_user_id(request, db)
    try:
        SkipTaskOccurrenceUseCase(db).execute(
            occurrence_id=occurrence_id,
            account_id=user_id,
            actor_user_id=user_id,
        )
    except TaskTemplateValidationError:
        raise HTTPException(status_code=404, detail="Вхождение не найдено")
    return {"ok": True}


class RescheduleTaskOccurrenceRequest(BaseModel):
    new_date: str  # YYYY-MM-DD


@router.post("/task-occurrences/{occurrence_id}/reschedule", status_code=200)
def reschedule_task_occurrence(
    occurrence_id: int,
    body: RescheduleTaskOccurrenceRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = get_user_id(request, db)
    occ = db.query(TaskOccurrence).filter(
        TaskOccurrence.id == occurrence_id,
        TaskOccurrence.account_id == user_id,
        TaskOccurrence.status == "ACTIVE",
    ).first()
    if not occ:
        raise HTTPException(status_code=404, detail="Вхождение не найдено")
    try:
        new_date = date.fromisoformat(body.new_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Некорректная дата")
    # display_date overrides the shown date without touching scheduled_date,
    # so the generator's idempotency check stays intact.
    occ.display_date = new_date
    db.commit()
    return {"ok": True}
