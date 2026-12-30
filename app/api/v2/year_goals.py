"""
Цели на год — раздел «Год».

GET    /api/v2/year-goals?year=        — цели года с прогрессом и темпом
GET    /api/v2/year-goals/task-goals   — цели-задачи текущего и следующего года (поле «Цель года»)
GET    /api/v2/year-goals/event-options?year= — повторяющиеся события и сколько раз они будут в году
GET    /api/v2/year-goals/{id}         — окно цели: график факта и плана или задачи цели
POST   /api/v2/year-goals              — поставить цель
POST   /api/v2/year-goals/carry-over   — перенести цели года в следующий
PATCH  /api/v2/year-goals/{id}         — название, цель
DELETE /api/v2/year-goals/{id}         — снять цель (задачи отвязываются, не удаляются)

Расчёты — app/application/year_goals.py.
"""
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v2.deps import get_user_id
from app.api.v2.parsing import bad_input
from app.application import year_goals as yg
from app.infrastructure.db.models import CalendarEventModel, TaskModel, YearGoalModel
from app.infrastructure.db.session import get_db

router = APIRouter()

# Какие типы можно ставить.
ENABLED_KINDS = yg.KINDS
# Предел суммы: столбец Numeric(14, 2).
_MAX_AMOUNT = Decimal("999999999999")
# Вес — как в трекере (окно замера).
_MIN_WEIGHT, _MAX_WEIGHT = Decimal("20"), Decimal("500")
_MAX_TIMES = 10_000


# ── Schemas ───────────────────────────────────────────────────────────────────

class YearGoalOut(BaseModel):
    id: int
    year: int
    kind: str            # capital | credit | weight | tasks | event
    title: str
    unit: str            # rub | kg | times | tasks
    target_value: float | None
    start_value: float | None
    current_value: float | None
    # «Где должен быть сегодня» — только у идущего года.
    expected_value: float | None
    # Отклонение от графика в единицах цели: плюс — опережаем.
    gap: float | None
    # Доля пути от старта к цели (может быть < 0 и > 1).
    progress: float | None
    # not_started | no_data | ahead | on_track | behind | reached | missed | vector
    status: str
    tasks_total: int | None
    tasks_done: int | None
    tasks_overdue: int | None
    event_id: int | None
    event_title: str | None
    event_done: int | None
    event_skipped: int | None
    event_max: int | None


class YearGoalsOut(BaseModel):
    year: int
    phase: str           # past | current | future
    today: date
    goals: list[YearGoalOut]
    # Итог: сколько целей достигнуто из тех, у которых он есть (не задачи).
    reached_count: int
    total_count: int
    # Есть цели, которых ещё нет в следующем году.
    can_carry_over: bool
    # Год пуст, а у прошлого цели есть — предложить итоги и перенос.
    prev_year: int | None


class YearGoalPoint(BaseModel):
    date: date
    value: float


class YearGoalTask(BaseModel):
    id: int
    title: str
    due_date: date | None
    is_done: bool
    is_overdue: bool


class YearGoalDetailOut(BaseModel):
    goal: YearGoalOut
    # Факт по месяцам (капитал, кредиты, вес).
    points: list[YearGoalPoint]
    # Ровная линия плана: старт на 1 января → цель на 31 декабря.
    plan: list[YearGoalPoint]
    tasks: list[YearGoalTask]


class YearGoalCreate(BaseModel):
    year: int
    kind: str
    title: str
    target_value: float | None = None
    event_id: int | None = None


class YearGoalUpdate(BaseModel):
    title: str | None = None
    target_value: float | None = None


class TaskGoalOption(BaseModel):
    id: int
    year: int
    title: str


class CarryOverRequest(BaseModel):
    from_year: int


class CarryOverOut(BaseModel):
    created: int
    to_year: int


class EventGoalOption(BaseModel):
    event_id: int
    title: str
    # Сколько раз событие будет в году по расписанию (цель по умолчанию).
    max_count: int


# ── Проверки ввода ────────────────────────────────────────────────────────────

def _check_year(year: int) -> None:
    if not yg.MIN_YEAR <= year <= yg.MAX_YEAR:
        raise bad_input(f"Год — от {yg.MIN_YEAR} до {yg.MAX_YEAR}")


def _clean_title(title: str | None) -> str:
    t = (title or "").strip()
    if not t:
        raise bad_input("Укажите название цели")
    if len(t) > 255:
        raise bad_input("Название длиннее 255 символов")
    return t


def _target(kind: str, value: float | None) -> Decimal | None:
    """Цель в единицах типа; у задач её нет."""
    if kind == "tasks":
        return None
    if value is None:
        raise bad_input("Укажите цель")
    amount = Decimal(str(value))
    if kind in ("capital", "credit") and abs(amount) > _MAX_AMOUNT:
        raise bad_input("Слишком большая сумма")
    if kind == "credit" and amount < 0:
        raise bad_input("Остаток долга не может быть меньше нуля")
    if kind == "weight" and not _MIN_WEIGHT <= amount <= _MAX_WEIGHT:
        raise bad_input(f"Вес — от {_MIN_WEIGHT} до {_MAX_WEIGHT} кг")
    if kind == "event":
        if amount != amount.to_integral_value() or not 1 <= amount <= _MAX_TIMES:
            raise bad_input(f"Сколько раз — целое число от 1 до {_MAX_TIMES}")
    return amount


def _event_for_goal(db: Session, account_id: int, event_id: int | None) -> CalendarEventModel:
    """Своё повторяющееся событие — иначе 400."""
    if event_id is None:
        raise bad_input("Выберите событие")
    ev = db.query(CalendarEventModel).filter(
        CalendarEventModel.event_id == event_id, CalendarEventModel.account_id == account_id,
    ).first()
    if ev is None:
        raise bad_input("Событие не найдено")
    if ev.repeat_rule_id is None:
        raise bad_input("Цель ставится по повторяющемуся событию")
    return ev


def _own_goal(db: Session, account_id: int, goal_id: int) -> YearGoalModel:
    goal = db.query(YearGoalModel).filter(
        YearGoalModel.id == goal_id, YearGoalModel.account_id == account_id,
    ).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Цель не найдена")
    return goal


# ── Ручки ─────────────────────────────────────────────────────────────────────

@router.get("/year-goals", response_model=YearGoalsOut)
def get_year_goals(
    year: int = Query(...),
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    _check_year(year)
    return yg.year_overview(db, account_id, year)


@router.post("/year-goals/carry-over", response_model=CarryOverOut)
def carry_over_year_goals(
    body: CarryOverRequest,
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    _check_year(body.from_year)
    if body.from_year >= yg.MAX_YEAR:
        raise bad_input(f"Год — от {yg.MIN_YEAR} до {yg.MAX_YEAR}")
    if not yg.list_goals(db, account_id, body.from_year):
        raise bad_input(f"В {body.from_year} нет целей")
    return {"created": yg.carry_over(db, account_id, body.from_year), "to_year": body.from_year + 1}


@router.get("/year-goals/task-goals", response_model=list[TaskGoalOption])
def get_task_goal_options(account_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    return [{"id": g.id, "year": g.year, "title": g.title} for g in yg.task_goal_options(db, account_id)]


@router.get("/year-goals/event-options", response_model=list[EventGoalOption])
def get_event_goal_options(
    year: int = Query(...),
    account_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    _check_year(year)
    return yg.event_goal_options(db, account_id, year)


@router.get("/year-goals/{goal_id}", response_model=YearGoalDetailOut)
def get_year_goal(goal_id: int, account_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    return yg.goal_detail(db, account_id, _own_goal(db, account_id, goal_id))


@router.post("/year-goals", response_model=YearGoalOut, status_code=201)
def create_year_goal(body: YearGoalCreate, account_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    if body.kind not in ENABLED_KINDS:
        raise bad_input("Неизвестный тип цели")
    _check_year(body.year)
    title = _clean_title(body.title)
    event_id = None
    target_value = body.target_value
    if body.kind == "event":
        event_id = _event_for_goal(db, account_id, body.event_id).event_id
        if target_value is None:
            # По умолчанию — максимум: сколько раз событие будет в году.
            target_value = yg.event_max(db, account_id, event_id, body.year) or None
            if target_value is None:
                raise bad_input("В этом году у события нет дат — укажите, сколько раз")
    goal = YearGoalModel(
        account_id=account_id,
        year=body.year,
        kind=body.kind,
        title=title,
        target_value=_target(body.kind, target_value),
        event_id=event_id,
    )
    db.add(goal)
    db.commit()
    return yg.compute_for(db, account_id, [goal])[0]


@router.patch("/year-goals/{goal_id}", response_model=YearGoalOut)
def update_year_goal(
    goal_id: int, body: YearGoalUpdate,
    account_id: int = Depends(get_user_id), db: Session = Depends(get_db),
):
    goal = _own_goal(db, account_id, goal_id)
    fields = body.model_fields_set
    if "title" in fields:
        goal.title = _clean_title(body.title)
    if "target_value" in fields:
        goal.target_value = _target(goal.kind, body.target_value)
    db.commit()
    return yg.compute_for(db, account_id, [goal])[0]


@router.delete("/year-goals/{goal_id}", status_code=204)
def delete_year_goal(goal_id: int, account_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    goal = _own_goal(db, account_id, goal_id)
    # Задачи остаются в Плане — просто без цели. SQLite в тестах внешний
    # ключ не соблюдает, поэтому отвязываем явно.
    db.query(TaskModel).filter(
        TaskModel.account_id == account_id, TaskModel.year_goal_id == goal.id,
    ).update({TaskModel.year_goal_id: None}, synchronize_session=False)
    db.delete(goal)
    db.commit()
