"""
GET /api/v2/budget?year=YYYY&month=M  — plan-vs-actual summary for one month.
GET /api/v2/budget/matrix             — full multi-period budget matrix.
POST /api/v2/budget/plan              — save plan lines for a month.
"""
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.infrastructure.db.session import get_db
from app.api.v2.deps import get_user_id
from app.api.v2.ownership import own_fin_categories
from app.utils.clock import today_local

router = APIRouter()


# ── Матрица бюджета: модель ответа ────────────────────────────────────────────
# Форма снята с BudgetMatrixService по всем тестам бюджета; те же тесты
# прогоняют каждый результат сервиса через эту модель (tests/test_application/
# conftest.py): поле, которого тут нет, модель молча вырезала бы из ответа —
# страж это ловит. У ячеек разных разделов разный набор полей — лишние None.

class MatrixCell(BaseModel):
    plan: float
    fact: float
    deviation: float
    plan_manual: float | None = Field(None, description="Вписано руками. Нет у целей и долгов.")
    plan_planned: float | None = Field(None, description="Из плановых операций. Нет у целей и долгов.")
    note: str | None = Field(None, description="Заметка к плану (статьи и снятия).")
    plan_unknown: bool | None = Field(
        None, description="Есть плановая операция без суммы — сайт рисует точку вместо «—».")
    is_computed: bool | None = Field(
        None, description="План посчитан накопительным планом цели, а не вписан руками — "
        "показывается иначе, иначе непонятно, откуда сумма, которую не вводили.")
    plan_rest: float | None = Field(
        None, description="Только «Прочие»: остаток, посчитанный по каждой статье отдельно "
        "(сумма положительных). Простое план − факт тут врёт: факт одной статьи гасил бы план другой.")
    fact_prepaid: float | None = Field(
        None, description="Цели: сколько из факта переведено заранее, до начала месяца "
        "(операции с выбранным «месяцем бюджета»).")


class MatrixCategoryCell(BaseModel):
    """Ячейка строки статьи: у неё всегда полный набор полей."""
    plan: float
    fact: float
    deviation: float
    plan_manual: float = Field(description="Вписано руками.")
    plan_planned: float = Field(description="Из плановых операций.")
    note: str = Field(description="Заметка к плану, пустая строка — нет заметки.")
    plan_unknown: bool = Field(description="Есть плановая операция без суммы — точка вместо «—». "
                               "У группы поднимается с любой подстатьи.")
    is_computed: bool = Field(description="План взят из накопительного плана цели (трата из "
                              "накоплений), а не вписан руками.")
    plan_part1: float | None = Field(
        None, description="Бюджет по половинам: сумма 1-й части от плана клетки, null — статья "
        "не разбита. Только у статьи при шаге «месяц»; у группы null — её части сайт "
        "складывает из подстатей. Без ручной разбивки — по настройке статьи.")
    plan_part1_auto: bool = Field(
        False, description="plan_part1 посчитан по настройке статьи (часть месяца по "
        "умолчанию), а не раскидан руками.")


class MatrixResultCell(BaseModel):
    plan: float
    fact: float


class MatrixPeriod(BaseModel):
    index: int
    label: str
    short_label: str
    range_start: str
    range_end: str
    year: int
    month: int
    has_manual_plan: bool
    has_fact: bool = Field(description="В периоде есть хоть какой-то факт. У будущих месяцев это "
                           "значит, что деньги внесены заранее; колонки П/Ф/Ост фронт раскрывает "
                           "только у следующего месяца, дальше — один план.")


class MatrixCategoryRow(BaseModel):
    category_id: int
    title: str
    is_system: bool
    is_credit: bool
    kind: Literal["INCOME", "EXPENSE"]
    parent_id: int | None
    half_default: Literal["FIRST", "SECOND", "EQUAL"] | None = Field(
        None, description="Бюджет по половинам: своя настройка статьи — куда идёт план, "
        "если месяц не раскидан руками.")
    half_default_effective: Literal["FIRST", "SECOND", "EQUAL"] | None = Field(
        None, description="Действующая настройка: своя или унаследованная от группы.")
    depth: int
    # Статья с подстатьями — заголовок группы: её план и факт — сумма детей,
    # план в ней не правится. Подстатьи в итоги раздела не идут (is_child).
    is_group: bool = False
    is_child: bool = False
    cells: list[MatrixCategoryCell]
    total: MatrixCell
    avg_fact: float = Field(description="Средний месячный факт за avg_months закрытых месяцев.")
    avg_months_used: int = Field(description="В скольких из этих месяцев факт вообще был — иначе "
                                 "редкая статья молча выглядела бы дешевле, чем она есть.")


class MatrixSection(BaseModel):
    cells: list[MatrixCell]
    total: MatrixCell
    avg_total: float | None = None


class MatrixResult(BaseModel):
    cells: list[MatrixResultCell]
    total: MatrixResultCell


class MatrixGoalRow(BaseModel):
    goal_id: int
    title: str
    currency: str | None = None  # у строк снятий нет
    cells: list[MatrixCell]
    total: MatrixCell
    avg_fact: float | None = None
    avg_months_used: int | None = None


class MatrixDebtRow(BaseModel):
    debt_id: int
    title: str
    due_date: str | None
    is_closed: bool
    cells: list[MatrixCell]
    total: MatrixCell


class MatrixDebtSection(BaseModel):
    rows: list[MatrixDebtRow]
    cells: list[MatrixCell]
    total: MatrixCell


class BudgetMatrixOut(BaseModel):
    grain: Literal["day", "week", "month", "year"]
    range_count: int
    periods: list[MatrixPeriod]
    income_rows: list[MatrixCategoryRow]
    expense_rows: list[MatrixCategoryRow]
    other_income: MatrixSection
    other_expense: MatrixSection
    income_totals: MatrixSection
    expense_totals: MatrixSection
    result: MatrixResult
    goal_rows: list[MatrixGoalRow]
    goal_totals: MatrixSection
    credit_row: None = None  # кредит давно идёт строкой расходов; поле для старых клиентов
    withdrawal_rows: list[MatrixGoalRow]
    withdrawal_totals: MatrixSection
    # Долги со сроком: «вернут» и «отдать» — только те, у которых есть дата.
    debt_lent: MatrixDebtSection
    debt_borrowed: MatrixDebtSection
    avg_months: int
    wallet_balance: float
    hidden_category_ids: list[int] = []
    hidden_goal_ids: list[int] = []
    hidden_withdrawal_goal_ids: list[int] = []


def jsonable_matrix(obj):
    """Decimal → float, дата → ISO: так матрица уходила на сайт всегда."""
    if isinstance(obj, dict):
        return {k: jsonable_matrix(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [jsonable_matrix(v) for v in obj]
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, date):
        return obj.isoformat()
    return obj


# ── Бюджет месяца (страница «Бюджет», бот /budget) ────────────────────────────

class PlanFact(BaseModel):
    plan: float
    fact: float


class MonthBudgetRow(BaseModel):
    category_id: int | None  # None — строка «Прочие доходы/расходы»
    title: str
    depth: int  # 1 — подстатья
    parent_id: int | None
    plan: float
    fact: float


class MonthGoalRow(BaseModel):
    goal_id: int
    title: str
    plan: float
    fact: float
    is_computed: bool  # план подставлен накопительным планом, а не вписан руками


class MonthBudgetOut(BaseModel):
    year: int
    month: int
    period_label: str
    income_total: PlanFact
    expense_total: PlanFact
    income_rows: list[MonthBudgetRow]
    expense_rows: list[MonthBudgetRow]
    # Накопления: «Отложить» и «Взять из отложенного»; в результат месяца не входят
    saving_total: PlanFact
    saving_rows: list[MonthGoalRow]
    withdrawal_total: PlanFact
    withdrawal_rows: list[MonthGoalRow]


@router.get("/budget", response_model=MonthBudgetOut)
def budget_summary(
    request: Request,
    year: int | None = Query(None, ge=1970, le=2100),
    month: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
):
    # Та же сводка, что у Telegram-бота (/budget) — расчёт один.
    from app.application.budget_summary import build_month_summary

    user_id = get_user_id(request, db)
    today = today_local()
    return build_month_summary(db, user_id, year or today.year, month or today.month)


@router.get("/budget/matrix", response_model=BudgetMatrixOut)
def budget_matrix(
    request: Request,
    grain: str = Query("month"),
    range_count: int = Query(4, ge=1, le=12),
    year: int | None = Query(None, ge=1970, le=2100),
    month: int | None = Query(None, ge=1, le=12),
    variant_id: int | None = Query(None),
    avg_months: int = Query(0, ge=0, le=36),
    show_hidden: bool = Query(False),
    db: Session = Depends(get_db),
):
    from app.application.budget_matrix import BudgetMatrixService
    from app.application.budget import (
        get_active_variant, get_hidden_category_ids,
        get_hidden_goal_ids, get_hidden_withdrawal_goal_ids,
        clamp_granularity, EnsureBudgetMonthUseCase,
    )
    from datetime import date as date_type

    user_id = get_user_id(request, db)
    today = today_local()

    if year is None:
        year = today.year
    if month is None:
        month = today.month

    variant = get_active_variant(db, user_id, variant_id)
    base_gran = variant.base_granularity if variant else "MONTH"
    grain = clamp_granularity(grain, base_gran)

    variant_id_resolved = variant.id if variant else None

    hidden_cats = get_hidden_category_ids(db, variant_id_resolved) if variant_id_resolved and not show_hidden else set()
    hidden_goals = get_hidden_goal_ids(db, variant_id_resolved) if variant_id_resolved and not show_hidden else set()
    hidden_wgoals = get_hidden_withdrawal_goal_ids(db, variant_id_resolved) if variant_id_resolved and not show_hidden else set()

    if grain == "month":
        for offset in range(range_count):
            m = month + offset
            y = year
            while m > 12:
                m -= 12
                y += 1
            EnsureBudgetMonthUseCase(db).execute(
                account_id=user_id,
                year=y, month=m,
                budget_variant_id=variant_id_resolved,
            )
        # Материализуем плановые операции до конца просматриваемого диапазона,
        # чтобы будущие операции (напр. годовые) появлялись в бюджете, а не только
        # в пределах стандартного окна генерации (~до конца текущего года).
        end_y, end_m = (y + 1, 1) if m == 12 else (y, m + 1)
        from app.application.occurrence_generator import OccurrenceGenerator
        OccurrenceGenerator(db).generate_operation_occurrences(
            user_id, until=date_type(end_y, end_m, 1)
        )

    view = BudgetMatrixService(db).build(
        account_id=user_id,
        grain=grain,
        range_count=range_count,
        anchor_year=year,
        anchor_month=month,
        base_granularity=base_gran,
        budget_variant_id=variant_id_resolved,
        hidden_category_ids=hidden_cats,
        hidden_goal_ids=hidden_goals,
        hidden_withdrawal_goal_ids=hidden_wgoals,
        avg_months=avg_months,
    )

    result = jsonable_matrix(view)
    # Include hidden IDs so frontend can mark them
    if show_hidden and variant_id_resolved:
        all_hidden_cats = get_hidden_category_ids(db, variant_id_resolved)
        result["hidden_category_ids"] = list(all_hidden_cats)
        all_hidden_goals = get_hidden_goal_ids(db, variant_id_resolved)
        all_hidden_wgoals = get_hidden_withdrawal_goal_ids(db, variant_id_resolved)
        result["hidden_goal_ids"] = list(all_hidden_goals)
        result["hidden_withdrawal_goal_ids"] = list(all_hidden_wgoals)
    else:
        result["hidden_category_ids"] = []
        result["hidden_goal_ids"] = []
        result["hidden_withdrawal_goal_ids"] = []
    return result


class BudgetPlanLine(BaseModel):
    category_id: int
    kind: str  # INCOME or EXPENSE
    plan_amount: str  # Decimal as string
    note: str | None = None


class SaveBudgetPlanRequest(BaseModel):
    year: int
    month: int
    lines: list[BudgetPlanLine]
    variant_id: int | None = None


@router.post("/budget/plan")
def save_budget_plan(body: SaveBudgetPlanRequest, request: Request, db: Session = Depends(get_db)):
    from app.application.budget import SaveBudgetPlanUseCase, get_active_variant
    user_id = get_user_id(request, db)

    variant = get_active_variant(db, user_id, body.variant_id)
    variant_id = variant.id if variant else None

    own_fin_categories(db, user_id, [l.category_id for l in body.lines])
    lines = [
        {"category_id": l.category_id, "kind": l.kind, "plan_amount": l.plan_amount, "note": l.note}
        for l in body.lines
    ]

    SaveBudgetPlanUseCase(db).execute(
        account_id=user_id,
        year=body.year,
        month=body.month,
        lines=lines,
        actor_user_id=user_id,
        budget_variant_id=variant_id,
    )
    return {"ok": True}


class BudgetPlanSplitIn(BaseModel):
    year: int = Field(ge=1970, le=2100)
    month: int = Field(ge=1, le=12)
    category_id: int
    kind: Literal["INCOME", "EXPENSE"]
    plan_part1: float | None = Field(
        description="Сумма 1-й части месяца от всего плана клетки; null — не делить. "
        "2-я часть — остаток плана, её не храним.")
    variant_id: int | None = None


class OkOut(BaseModel):
    ok: bool


@router.post("/budget/plan-split", response_model=OkOut)
def save_budget_plan_split(body: BudgetPlanSplitIn, request: Request, db: Session = Depends(get_db)):
    """Бюджет по половинам: разбить план статьи на 1-ю и 2-ю части месяца."""
    from app.application.budget import BudgetValidationError, SetBudgetSplitUseCase, get_active_variant
    from app.api.v2.parsing import bad_input

    user_id = get_user_id(request, db)
    own_fin_categories(db, user_id, [body.category_id])
    variant = get_active_variant(db, user_id, body.variant_id)

    part1 = (
        Decimal(str(body.plan_part1)).quantize(Decimal("0.01"))
        if body.plan_part1 is not None else None
    )
    try:
        SetBudgetSplitUseCase(db).execute(
            account_id=user_id,
            year=body.year,
            month=body.month,
            category_id=body.category_id,
            kind=body.kind,
            plan_part1=part1,
            actor_user_id=user_id,
            budget_variant_id=variant.id if variant else None,
        )
    except BudgetValidationError as e:
        raise bad_input(str(e)) from e
    return {"ok": True}


class ReorderItem(BaseModel):
    category_id: int
    sort_order: int


class ReorderRequest(BaseModel):
    items: list[ReorderItem]


@router.post("/categories/reorder")
def reorder_categories(body: ReorderRequest, request: Request, db: Session = Depends(get_db)):
    from app.infrastructure.db.models import CategoryInfo
    user_id = get_user_id(request, db)

    for item in body.items:
        db.query(CategoryInfo).filter(
            CategoryInfo.category_id == item.category_id,
            CategoryInfo.account_id == user_id,
        ).update({"sort_order": item.sort_order})

    db.commit()
    return {"ok": True}


class GoalPlanLine(BaseModel):
    goal_id: int
    plan_amount: str
    note: str | None = None


class SaveGoalPlanRequest(BaseModel):
    year: int
    month: int
    lines: list[GoalPlanLine]
    variant_id: int | None = None
    plan_type: str = "goal"  # "goal" or "withdrawal"


@router.delete("/budget/goal-plan")
def clear_goal_plan(
    request: Request,
    goal_id: int = Query(...),
    year: int = Query(..., ge=1970, le=2100),
    month: int = Query(..., ge=1, le=12),
    variant_id: int | None = Query(None),
    plan_type: str = Query("goal"),
    db: Session = Depends(get_db),
):
    """Убрать вписанную руками сумму и вернуть клетку к расчётной.

    Нужно именно удаление, а не запись нуля: ноль — это осознанное «в
    этом месяце не откладываю», он так же перебивает накопительный план.
    Без этой ручки ноль было бы невозможно отменить.
    """
    from app.application.budget import get_active_variant
    from app.infrastructure.db.models import BudgetGoalPlan, BudgetGoalWithdrawalPlan, BudgetMonth

    user_id = get_user_id(request, db)
    variant = get_active_variant(db, user_id, variant_id)

    q = db.query(BudgetMonth).filter(
        BudgetMonth.account_id == user_id,
        BudgetMonth.year == year,
        BudgetMonth.month == month,
    )
    if variant is not None:
        q = q.filter(BudgetMonth.budget_variant_id == variant.id)
    month_ids = [bm.id for bm in q.all()]
    if not month_ids:
        return {"ok": True, "removed": 0}

    Model = BudgetGoalWithdrawalPlan if plan_type == "withdrawal" else BudgetGoalPlan
    removed = (
        db.query(Model)
        .filter(
            Model.account_id == user_id,
            Model.goal_id == goal_id,
            Model.budget_month_id.in_(month_ids),
        )
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"ok": True, "removed": removed}


@router.post("/budget/goal-plan")
def save_goal_plan(body: SaveGoalPlanRequest, request: Request, db: Session = Depends(get_db)):
    from app.application.budget import SaveGoalPlansUseCase, SaveGoalWithdrawalPlansUseCase, get_active_variant
    user_id = get_user_id(request, db)

    variant = get_active_variant(db, user_id, body.variant_id)
    variant_id = variant.id if variant else None

    plans = [
        {"goal_id": l.goal_id, "plan_amount": l.plan_amount, "note": l.note}
        for l in body.lines
    ]

    UseCase = SaveGoalWithdrawalPlansUseCase if body.plan_type == "withdrawal" else SaveGoalPlansUseCase
    UseCase(db).execute(
        account_id=user_id,
        year=body.year,
        month=body.month,
        goal_plans=plans,
        actor_user_id=user_id,
        budget_variant_id=variant_id,
    )
    return {"ok": True}


# ── Toggle category visibility in budget ──────────────────────────────────

class ToggleVisibilityBody(BaseModel):
    category_id: int
    hidden: bool
    variant_id: int | None = None

@router.post("/budget/toggle-visibility")
def toggle_category_visibility(body: ToggleVisibilityBody, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    from app.application.budget import get_active_variant, get_hidden_category_ids, save_hidden_category_ids
    variant = get_active_variant(db, user_id, body.variant_id)
    if not variant:
        return {"ok": False}
    hidden = get_hidden_category_ids(db, variant.id)
    if body.hidden:
        hidden.add(body.category_id)
    else:
        hidden.discard(body.category_id)
    save_hidden_category_ids(db, variant.id, hidden)
    db.commit()
    return {"ok": True}


class ToggleGoalVisibilityBody(BaseModel):
    goal_id: int
    hidden: bool
    section: str = "goal"  # "goal" or "withdrawal"
    variant_id: int | None = None

@router.post("/budget/toggle-goal-visibility")
def toggle_goal_visibility(body: ToggleGoalVisibilityBody, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    from app.application.budget import (
        get_active_variant, get_hidden_goal_ids, save_hidden_goal_ids,
        get_hidden_withdrawal_goal_ids, save_hidden_withdrawal_goal_ids,
    )
    variant = get_active_variant(db, user_id, body.variant_id)
    if not variant:
        return {"ok": False}
    if body.section == "withdrawal":
        hidden = get_hidden_withdrawal_goal_ids(db, variant.id)
        if body.hidden:
            hidden.add(body.goal_id)
        else:
            hidden.discard(body.goal_id)
        save_hidden_withdrawal_goal_ids(db, variant.id, hidden)
    else:
        hidden = get_hidden_goal_ids(db, variant.id)
        if body.hidden:
            hidden.add(body.goal_id)
        else:
            hidden.discard(body.goal_id)
        save_hidden_goal_ids(db, variant.id, hidden)
    db.commit()
    return {"ok": True}


# ── Закрытие статьи/цели на период ──────────────────────────────────────────

class BudgetClosureOut(BaseModel):
    entity_type: Literal["category", "goal", "withdrawal"]
    entity_id: int
    year: int
    month: int


@router.get("/budget/closures", response_model=list[BudgetClosureOut])
def list_closures(request: Request, db: Session = Depends(get_db)):
    """Все закрытые (статья/цель × месяц) для аккаунта. Их немного."""
    from app.infrastructure.db.models import BudgetPeriodClosure
    user_id = get_user_id(request, db)
    rows = db.query(BudgetPeriodClosure).filter(
        BudgetPeriodClosure.account_id == user_id
    ).all()
    return [
        {"entity_type": r.entity_type, "entity_id": r.entity_id, "year": r.year, "month": r.month}
        for r in rows
    ]


class ClosureToggleBody(BaseModel):
    entity_type: str          # category | goal | withdrawal
    entity_id: int
    year: int
    month: int
    closed: bool


@router.post("/budget/closures/toggle")
def toggle_closure(body: ClosureToggleBody, request: Request, db: Session = Depends(get_db)):
    from app.infrastructure.db.models import BudgetPeriodClosure
    user_id = get_user_id(request, db)
    if body.entity_type not in ("category", "goal", "withdrawal"):
        raise HTTPException(400, "entity_type: category, goal или withdrawal")

    row = db.query(BudgetPeriodClosure).filter(
        BudgetPeriodClosure.account_id == user_id,
        BudgetPeriodClosure.year == body.year,
        BudgetPeriodClosure.month == body.month,
        BudgetPeriodClosure.entity_type == body.entity_type,
        BudgetPeriodClosure.entity_id == body.entity_id,
    ).first()

    if body.closed and not row:
        db.add(BudgetPeriodClosure(
            account_id=user_id, year=body.year, month=body.month,
            entity_type=body.entity_type, entity_id=body.entity_id,
        ))
    elif not body.closed and row:
        db.delete(row)
    db.commit()
    return {"ok": True, "closed": body.closed}


# ── Подсказка плана: типичная сумма (вес по похожести, устойчиво к выбросам) ─

class OtherBreakdownRow(BaseModel):
    category_id: int | None  # None — операции без статьи
    title: str
    plan: float
    plan_manual: float
    plan_planned: float
    fact: float
    is_hidden: bool
    is_archived: bool
    is_system: bool  # сама «Прочие»: сайт не пишет её имя дважды


class OtherBreakdownOut(BaseModel):
    kind: Literal["INCOME", "EXPENSE"]
    year: int
    month: int
    rows: list[OtherBreakdownRow]


@router.get("/budget/other-breakdown", response_model=OtherBreakdownOut)
def other_breakdown(
    request: Request,
    kind: str = Query(..., pattern="^(INCOME|EXPENSE)$"),
    year: int = Query(..., ge=1970, le=2100),
    month: int = Query(..., ge=1, le=12),
    variant_id: int | None = Query(None),
    db: Session = Depends(get_db),
):
    """Из чего складывается строка «Прочие» за месяц.

    Туда сливается всё, чему не досталось строки в таблице: скрытые
    статьи и архивные. Сумма была видна, а что внутри — нет, и редкий
    расход вроде годового интернета оставался безымянным.
    """
    from app.application.budget_matrix import BudgetMatrixService
    from app.application.budget import get_active_variant, get_hidden_category_ids

    user_id = get_user_id(request, db)
    variant = get_active_variant(db, user_id, variant_id)
    variant_id_resolved = variant.id if variant else None
    hidden = (
        get_hidden_category_ids(db, variant_id_resolved)
        if variant_id_resolved else set()
    )

    rows = BudgetMatrixService(db).other_breakdown(
        user_id,
        kind=kind,
        year=year,
        month=month,
        budget_variant_id=variant_id_resolved,
        hidden_category_ids=hidden,
    )
    return {
        "kind": kind,
        "year": year,
        "month": month,
        "rows": [
            {
                "category_id": r["category_id"],
                "title": r["title"],
                "plan": float(r["plan"]),
                "plan_manual": float(r["plan_manual"]),
                "plan_planned": float(r["plan_planned"]),
                "fact": float(r["fact"]),
                "is_hidden": r["is_hidden"],
                "is_archived": r["is_archived"],
                # Системная «Прочие» зовётся так же, как сама строка;
                # фронту нужен признак, чтобы не писать её имя дважды.
                "is_system": r["is_system"],
            }
            for r in rows
        ],
    }


class PlannedAmountChangeOut(BaseModel):
    effective_from: str
    amount: float


class BudgetPlannedOpOut(BaseModel):
    occurrence_id: int
    template_id: int
    title: str
    date: str = Field(description="Дата платежа с учётом переноса — по ней он попал в месяц.")
    scheduled_date: str
    status: str = Field(description="ACTIVE / DONE (пропущенные в план не входят).")
    amount: float | None = Field(description="Сумма платежа: своя, иначе по графику шаблона.")
    template_amount: float | None = Field(description="Сумма повторов на дату платежа — «обычно …».")
    next_amount_change: PlannedAmountChangeOut | None = None
    op_kind: str
    op_kind_label: str
    category_id: int | None
    category_title: str | None
    wallet_id: int | None


@router.get("/budget/planned-ops", response_model=list[BudgetPlannedOpOut])
def budget_planned_ops(
    request: Request,
    category_id: int = Query(...),
    kind: str = Query(..., pattern="^(INCOME|EXPENSE)$"),
    start: str = Query(..., description="Начало периода, ГГГГ-ММ-ДД"),
    end: str = Query(..., description="Конец периода (не включая), ГГГГ-ММ-ДД"),
    db: Session = Depends(get_db),
):
    """Из каких плановых операций сложился план клетки бюджета.

    Те же условия, что у плана в матрице: шаблон не в архиве, платёж не
    пропущен, месяц — по дате с учётом переноса. У строки-группы — и
    платежи её подстатей. Каждый платёж открывается тем же окном, что из
    календаря: своя сумма, «этот и следующие», перенос.
    """
    from app.api.v2.parsing import parse_date
    from app.application.occurrence_amount import next_amount_change, occurrence_amount, series_amount
    from app.application.occurrence_dates import OP_OCC_DATE, effective_date
    from app.application.plan import OP_KIND_LABEL
    from app.infrastructure.db.models import CategoryInfo, OperationOccurrence, OperationTemplateModel

    user_id = get_user_id(request, db)
    range_start = parse_date(start, "начало периода")
    range_end = parse_date(end, "конец периода")
    if range_start is None or range_end is None:
        raise HTTPException(status_code=400, detail="Укажите начало и конец периода")

    cats = db.query(CategoryInfo).filter(
        CategoryInfo.account_id == user_id,
        (CategoryInfo.category_id == category_id) | (CategoryInfo.parent_id == category_id),
    ).all()
    titles = {c.category_id: c.title for c in cats}
    if not titles:
        return []

    rows = (
        db.query(OperationOccurrence, OperationTemplateModel)
        .join(OperationTemplateModel, OperationOccurrence.template_id == OperationTemplateModel.template_id)
        .filter(
            OperationTemplateModel.account_id == user_id,
            OperationOccurrence.account_id == user_id,
            OperationTemplateModel.is_archived == False,  # noqa: E712
            OperationTemplateModel.kind == kind,
            OperationTemplateModel.category_id.in_(titles),
            OP_OCC_DATE >= range_start,
            OP_OCC_DATE < range_end,
            OperationOccurrence.status != "SKIPPED",
        )
        .order_by(OP_OCC_DATE, OperationOccurrence.id)
        .all()
    )

    def _f(v):
        return float(v) if v is not None else None

    out = []
    for occ, tmpl in rows:
        nxt = next_amount_change(tmpl, occ.scheduled_date)
        out.append(BudgetPlannedOpOut(
            occurrence_id=occ.id,
            template_id=tmpl.template_id,
            title=tmpl.title,
            date=effective_date(occ).isoformat(),
            scheduled_date=occ.scheduled_date.isoformat(),
            status=occ.status,
            amount=_f(occurrence_amount(occ, tmpl)),
            template_amount=_f(series_amount(tmpl, occ.scheduled_date)),
            next_amount_change=(
                PlannedAmountChangeOut(effective_from=nxt.effective_from.isoformat(), amount=float(nxt.amount))
                if nxt else None
            ),
            op_kind=tmpl.kind,
            op_kind_label=OP_KIND_LABEL.get(tmpl.kind, tmpl.kind),
            category_id=tmpl.category_id,
            category_title=titles.get(tmpl.category_id),
            wallet_id=tmpl.wallet_id,
        ))
    return out


class PlanSuggestionOut(BaseModel):
    suggestion: int | None  # типичная сумма; None — истории нет
    months: int  # по скольким месяцам посчитано


@router.get("/budget/plan-suggestion", response_model=PlanSuggestionOut)
def plan_suggestion(
    request: Request,
    category_id: int = Query(...),
    kind: str = Query("EXPENSE", pattern="^(INCOME|EXPENSE)$"),
    db: Session = Depends(get_db),
):
    """Типичный факт по статье за 6 закрытых месяцев.

    Не среднее (его перекашивает разовый скачок), а средневзвешенное по
    похожести: каждый месяц весит числом близких (±15%) месяцев — та сумма,
    что повторяется чаще, и получается.
    """
    from datetime import date as _date
    from sqlalchemy import func as _f, extract as _ex
    from app.application.budget_day import BUDGET_DAY
    from app.infrastructure.db.models import TransactionFeed

    user_id = get_user_id(request, db)
    today = today_local()

    # окно: 6 месяцев до текущего (текущий незакрытый не берём)
    cur = (today.year, today.month)
    months = []
    for i in range(6, 0, -1):
        m, y = today.month - i, today.year
        while m <= 0:
            m += 12
            y -= 1
        months.append((y, m))
    d_start = _date(months[0][0], months[0][1], 1)
    d_end = _date(cur[0], cur[1], 1)

    _bdt = BUDGET_DAY  # выбранный месяц бюджета или день операции по Москве
    rows = (
        db.query(
            _ex("year", _bdt).label("yr"), _ex("month", _bdt).label("mo"),
            _f.sum(TransactionFeed.amount).label("total"),
        )
        .filter(
            TransactionFeed.account_id == user_id,
            TransactionFeed.operation_type == kind,
            TransactionFeed.category_id == category_id,
            _bdt >= d_start, _bdt < d_end,
        )
        .group_by(_ex("year", _bdt), _ex("month", _bdt))
        .all()
    )
    vals = [float(r.total) for r in rows if r.total and float(r.total) > 0]
    if len(vals) < 2:
        return {"suggestion": round(vals[0]) if vals else None, "months": len(vals)}

    # вес месяца = число значений в пределах ±15% от него
    band = 0.15
    num = den = 0.0
    for v in vals:
        w = sum(1 for u in vals if abs(u - v) <= v * band)
        num += v * w
        den += w
    return {"suggestion": round(num / den) if den else round(vals[0]), "months": len(vals)}
