"""
Budget use cases and query helpers.

Use cases follow Event Sourcing pattern (domain event → EventLog → Projector → read model).
План и факт считает матрица (budget_matrix.py); сводка месяца для страницы
«Бюджет» и Telegram-бота — budget_summary.py.
"""
from decimal import Decimal
from typing import Dict, Any, List

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.infrastructure.eventlog.repository import EventLogRepository
from app.infrastructure.db.models import (
    BudgetMonth, BudgetLine, BudgetGoalPlan, BudgetGoalWithdrawalPlan, BudgetVariant, BudgetVariantHiddenCategory, BudgetVariantHiddenGoal, BudgetVariantHiddenWithdrawalGoal,
    GoalInfo,
)
from app.domain.budget import Budget
from app.readmodels.projectors.budget import BudgetProjector


class BudgetValidationError(ValueError):
    pass


# ---------------------------------------------------------------------------
# Budget Variant — granularity restrictions
# ---------------------------------------------------------------------------

# Ordered from finest to coarsest
GRANULARITY_ORDER = ["day", "week", "month", "year"]


def get_allowed_granularities(base_granularity: str) -> List[str]:
    """Return list of view granularities allowed for the given base.

    Rule: only base granularity and coarser (upward aggregation).
    e.g. base=MONTH => ["month", "year"]
         base=WEEK  => ["week", "month", "year"]
         base=DAY   => ["day", "week", "month", "year"]
    """
    base = base_granularity.lower()
    if base not in GRANULARITY_ORDER:
        base = "month"
    idx = GRANULARITY_ORDER.index(base)
    return GRANULARITY_ORDER[idx:]


def clamp_granularity(grain: str, base_granularity: str) -> str:
    """If grain is finer than base, return the base. Otherwise return grain as-is."""
    allowed = get_allowed_granularities(base_granularity)
    if grain.lower() in allowed:
        return grain.lower()
    return allowed[0]  # fallback to base


class CreateBudgetVariantUseCase:
    """Create a new BudgetVariant for the account."""

    def __init__(self, db: Session):
        self.db = db

    def execute(
        self,
        account_id: int,
        name: str,
        base_granularity: str = "MONTH",
        week_starts_on: int = 1,
        timezone: str = "Europe/Moscow",
    ) -> BudgetVariant:
        name = name.strip()
        if not name:
            raise BudgetValidationError("Название варианта обязательно")

        bg = base_granularity.upper()
        if bg not in ("DAY", "WEEK", "MONTH", "YEAR"):
            raise BudgetValidationError("Недопустимая гранулярность")

        variant = BudgetVariant(
            account_id=account_id,
            name=name,
            base_granularity=bg,
            week_starts_on=week_starts_on,
            timezone=timezone,
            is_archived=False,
        )
        self.db.add(variant)
        self.db.flush()
        return variant


def get_active_variant(db: Session, account_id: int, variant_id: int | None = None) -> BudgetVariant | None:
    """Load variant by id (if given) or the first non-archived by created_at."""
    if variant_id is not None:
        return db.query(BudgetVariant).filter(
            BudgetVariant.id == variant_id,
            BudgetVariant.account_id == account_id,
        ).first()

    return db.query(BudgetVariant).filter(
        BudgetVariant.account_id == account_id,
        BudgetVariant.is_archived == False,
    ).order_by(BudgetVariant.created_at.asc()).first()


# ---------------------------------------------------------------------------
# Use Cases
# ---------------------------------------------------------------------------


class EnsureBudgetMonthUseCase:
    """Idempotently ensure a BudgetMonth exists for (account_id, year, month)."""

    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(
        self,
        account_id: int,
        year: int,
        month: int,
        actor_user_id: int | None = None,
        budget_variant_id: int | None = None,
    ) -> int:
        existing = self.db.query(BudgetMonth).filter(
            BudgetMonth.account_id == account_id,
            BudgetMonth.year == year,
            BudgetMonth.month == month,
        ).first()

        if existing:
            return existing.id

        budget_month_id = self._next_id()

        payload = Budget.create_month(
            account_id=account_id,
            budget_month_id=budget_month_id,
            year=year,
            month=month,
            budget_variant_id=budget_variant_id,
        )
        self.event_repo.append_event(
            account_id=account_id,
            event_type="budget_month_created",
            payload=payload,
            actor_user_id=actor_user_id,
            idempotency_key=f"budget-month-{account_id}-{year}-{month}",
        )
        BudgetProjector(self.db).run(account_id, event_types=["budget_month_created"])
        return budget_month_id

    def _next_id(self) -> int:
        max_id = self.db.query(func.max(BudgetMonth.id)).scalar() or 0
        return max_id + 1


class SetBudgetLineUseCase:
    """Set (upsert) a budget plan line for a category + kind."""

    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(
        self,
        account_id: int,
        budget_month_id: int,
        category_id: int,
        kind: str,
        plan_amount: str,
        note: str | None = None,
        actor_user_id: int | None = None,
    ) -> None:
        if kind not in ("INCOME", "EXPENSE"):
            raise BudgetValidationError("kind must be INCOME or EXPENSE")

        amount = Decimal(plan_amount)
        if amount < 0:
            raise BudgetValidationError("plan_amount must be >= 0")

        line_id = self._next_id()

        payload = Budget.set_plan(
            budget_month_id=budget_month_id,
            line_id=line_id,
            category_id=category_id,
            kind=kind,
            plan_amount=str(amount),
            note=note,
        )
        self.event_repo.append_event(
            account_id=account_id,
            event_type="budget_line_set",
            payload=payload,
            actor_user_id=actor_user_id,
        )
        BudgetProjector(self.db).run(account_id, event_types=["budget_line_set"])

    def _next_id(self) -> int:
        max_id = self.db.query(func.max(BudgetLine.id)).scalar() or 0
        return max_id + 1


class SetBudgetSplitUseCase:
    """Бюджет по половинам: разбить план статьи на 1-ю и 2-ю части месяца.

    plan_part1 — сумма 1-й части от всего плана клетки (руками + плановые
    операции), None — не разбивать. 2-я часть сайт считает сам: план − 1-я.
    Если план потом станет меньше 1-й части, сайт урежет её до плана при
    показе — сохранённое число не трогаем.
    """

    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(
        self,
        account_id: int,
        year: int,
        month: int,
        category_id: int,
        kind: str,
        plan_part1: Decimal | None,
        actor_user_id: int | None = None,
        budget_variant_id: int | None = None,
    ) -> None:
        if kind not in ("INCOME", "EXPENSE"):
            raise BudgetValidationError("Вид статьи — INCOME или EXPENSE")
        if plan_part1 is not None and plan_part1 < 0:
            raise BudgetValidationError("Сумма части не может быть меньше нуля")

        budget_month_id = EnsureBudgetMonthUseCase(self.db).execute(
            account_id, year, month, actor_user_id,
            budget_variant_id=budget_variant_id,
        )
        line_id = (self.db.query(func.max(BudgetLine.id)).scalar() or 0) + 1
        payload = Budget.set_split(
            budget_month_id=budget_month_id,
            line_id=line_id,
            category_id=category_id,
            kind=kind,
            plan_part1=str(plan_part1) if plan_part1 is not None else None,
        )
        self.event_repo.append_event(
            account_id=account_id,
            event_type="budget_line_split_set",
            payload=payload,
            actor_user_id=actor_user_id,
        )
        self.db.commit()
        BudgetProjector(self.db).run(account_id, event_types=["budget_line_split_set"])


class SaveBudgetPlanUseCase:
    """Batch-save budget plan lines for a given month.

    Optimized: appends all events in one batch, single commit, single projector run.
    """

    def __init__(self, db: Session):
        self.db = db
        self.event_repo = EventLogRepository(db)

    def execute(
        self,
        account_id: int,
        year: int,
        month: int,
        lines: List[Dict[str, Any]],
        actor_user_id: int | None = None,
        budget_variant_id: int | None = None,
    ) -> None:
        """
        Args:
            lines: list of {"category_id": int, "kind": str, "plan_amount": str, "note": str|None}
        """
        # Ensure month exists
        ensure_uc = EnsureBudgetMonthUseCase(self.db)
        budget_month_id = ensure_uc.execute(
            account_id, year, month, actor_user_id,
            budget_variant_id=budget_variant_id,
        )

        # Pre-load existing lines for this month to avoid N+1
        existing_lines = {
            (bl.category_id, bl.kind): bl
            for bl in self.db.query(BudgetLine).filter(
                BudgetLine.budget_month_id == budget_month_id,
            ).all()
        }

        # Collect events to append in batch
        next_id = self.db.query(func.max(BudgetLine.id)).scalar() or 0
        events = []

        for line in lines:
            plan_amount = line.get("plan_amount", "0")
            kind = line.get("kind", "EXPENSE")
            category_id = line["category_id"]

            if kind not in ("INCOME", "EXPENSE"):
                continue

            amount = Decimal(plan_amount)
            if amount < 0:
                continue

            # Skip zero amounts that have no existing line
            if amount == 0 and (category_id, kind) not in existing_lines:
                continue

            next_id += 1
            payload = Budget.set_plan(
                budget_month_id=budget_month_id,
                line_id=next_id,
                category_id=category_id,
                kind=kind,
                plan_amount=str(amount),
                note=line.get("note"),
            )
            events.append(payload)

        if not events:
            return

        # Append all events in batch
        for payload in events:
            self.event_repo.append_event(
                account_id=account_id,
                event_type="budget_line_set",
                payload=payload,
                actor_user_id=actor_user_id,
            )

        # Single commit + single projector run
        self.db.commit()
        BudgetProjector(self.db).run(account_id, event_types=["budget_line_set"])


class SaveGoalPlansUseCase:
    """Batch-save goal savings plan amounts for a given month."""

    def __init__(self, db: Session):
        self.db = db

    def execute(
        self,
        account_id: int,
        year: int,
        month: int,
        goal_plans: List[Dict[str, Any]],
        actor_user_id: int | None = None,
        budget_variant_id: int | None = None,
    ) -> None:
        """
        Args:
            goal_plans: list of {"goal_id": int, "plan_amount": str, "note": str|None}
        """
        # Ensure month exists
        ensure_uc = EnsureBudgetMonthUseCase(self.db)
        budget_month_id = ensure_uc.execute(
            account_id, year, month, actor_user_id,
            budget_variant_id=budget_variant_id,
        )

        for gp in goal_plans:
            goal_id = gp["goal_id"]
            plan_amount = Decimal(gp.get("plan_amount", "0"))
            note = gp.get("note")
            if plan_amount < 0:
                raise BudgetValidationError("plan_amount must be >= 0")

            # Validate goal exists and belongs to account
            goal = self.db.query(GoalInfo).filter(
                GoalInfo.goal_id == goal_id,
                GoalInfo.account_id == account_id,
            ).first()
            if not goal:
                continue
            if goal.is_system or goal.is_archived:
                continue

            # Upsert
            existing = self.db.query(BudgetGoalPlan).filter(
                BudgetGoalPlan.budget_month_id == budget_month_id,
                BudgetGoalPlan.goal_id == goal_id,
            ).first()

            if existing:
                if plan_amount == 0 and not note:
                    # Не храним пустые нули: клетка и так выглядит пустой,
                    # а оставшаяся строка перебивала бы накопительный план
                    # цели — молча и навсегда. Вставка нулей тоже
                    # пропускается (ветка ниже), так что правила совпадают.
                    self.db.delete(existing)
                else:
                    existing.plan_amount = plan_amount
                    existing.note = note
            else:
                if plan_amount == 0 and not note:
                    continue
                new_plan = BudgetGoalPlan(
                    budget_month_id=budget_month_id,
                    account_id=account_id,
                    goal_id=goal_id,
                    plan_amount=plan_amount,
                    note=note,
                )
                self.db.add(new_plan)

        self.db.commit()


class SaveGoalWithdrawalPlansUseCase:
    """Batch-save goal withdrawal plan amounts ('Взять из отложенного') for a given month."""

    def __init__(self, db: Session):
        self.db = db

    def execute(
        self,
        account_id: int,
        year: int,
        month: int,
        goal_plans: List[Dict[str, Any]],
        actor_user_id: int | None = None,
        budget_variant_id: int | None = None,
    ) -> None:
        """
        Args:
            goal_plans: list of {"goal_id": int, "plan_amount": str, "note": str|None}
        """
        ensure_uc = EnsureBudgetMonthUseCase(self.db)
        budget_month_id = ensure_uc.execute(
            account_id, year, month, actor_user_id,
            budget_variant_id=budget_variant_id,
        )

        for gp in goal_plans:
            goal_id = gp["goal_id"]
            plan_amount = Decimal(gp.get("plan_amount", "0"))
            note = gp.get("note")
            if plan_amount < 0:
                raise BudgetValidationError("plan_amount must be >= 0")

            goal = self.db.query(GoalInfo).filter(
                GoalInfo.goal_id == goal_id,
                GoalInfo.account_id == account_id,
            ).first()
            if not goal or goal.is_system or goal.is_archived:
                continue

            existing = self.db.query(BudgetGoalWithdrawalPlan).filter(
                BudgetGoalWithdrawalPlan.budget_month_id == budget_month_id,
                BudgetGoalWithdrawalPlan.goal_id == goal_id,
            ).first()

            if existing:
                existing.plan_amount = plan_amount
                existing.note = note
            else:
                if plan_amount == 0 and not note:
                    continue
                self.db.add(BudgetGoalWithdrawalPlan(
                    budget_month_id=budget_month_id,
                    account_id=account_id,
                    goal_id=goal_id,
                    plan_amount=plan_amount,
                    note=note,
                ))

        self.db.commit()


# ---------------------------------------------------------------------------
# Copy / Template Use Cases
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Query Helpers
# ---------------------------------------------------------------------------

MONTH_NAMES = {
    1: "Январь", 2: "Февраль", 3: "Март", 4: "Апрель",
    5: "Май", 6: "Июнь", 7: "Июль", 8: "Август",
    9: "Сентябрь", 10: "Октябрь", 11: "Ноябрь", 12: "Декабрь",
}

VALID_GRAINS = ("day", "week", "month", "year")

DAY_NAMES_SHORT = {0: "Пн", 1: "Вт", 2: "Ср", 3: "Чт", 4: "Пт", 5: "Сб", 6: "Вс"}


# ---------------------------------------------------------------------------
# Position management (read-model-level, not event-sourced)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Category visibility per variant
# ---------------------------------------------------------------------------

def get_hidden_category_ids(db: Session, variant_id: int) -> set:
    """Return set of category IDs hidden for this budget variant."""
    rows = db.query(BudgetVariantHiddenCategory.category_id).filter(
        BudgetVariantHiddenCategory.variant_id == variant_id,
    ).all()
    return {r.category_id for r in rows}


def save_hidden_category_ids(db: Session, variant_id: int, hidden_ids: set) -> None:
    """Replace all hidden category records for a variant."""
    db.query(BudgetVariantHiddenCategory).filter(
        BudgetVariantHiddenCategory.variant_id == variant_id,
    ).delete()
    for cat_id in hidden_ids:
        db.add(BudgetVariantHiddenCategory(variant_id=variant_id, category_id=cat_id))
    db.flush()


# ---------------------------------------------------------------------------
# Goal visibility per variant
# ---------------------------------------------------------------------------

def get_hidden_goal_ids(db: Session, variant_id: int) -> set:
    """Return set of goal IDs hidden for this budget variant."""
    rows = db.query(BudgetVariantHiddenGoal.goal_id).filter(
        BudgetVariantHiddenGoal.variant_id == variant_id,
    ).all()
    return {r.goal_id for r in rows}


def save_hidden_goal_ids(db: Session, variant_id: int, hidden_ids: set) -> None:
    """Replace all hidden goal records for a variant."""
    db.query(BudgetVariantHiddenGoal).filter(
        BudgetVariantHiddenGoal.variant_id == variant_id,
    ).delete()
    for goal_id in hidden_ids:
        db.add(BudgetVariantHiddenGoal(variant_id=variant_id, goal_id=goal_id))
    db.flush()


# Withdrawal goal visibility per variant
# ---------------------------------------------------------------------------

def get_hidden_withdrawal_goal_ids(db: Session, variant_id: int) -> set:
    """Return set of goal IDs hidden in the 'Взять из отложенного' section."""
    rows = db.query(BudgetVariantHiddenWithdrawalGoal.goal_id).filter(
        BudgetVariantHiddenWithdrawalGoal.variant_id == variant_id,
    ).all()
    return {r.goal_id for r in rows}


def save_hidden_withdrawal_goal_ids(db: Session, variant_id: int, hidden_ids: set) -> None:
    """Replace all hidden withdrawal goal records for a variant."""
    db.query(BudgetVariantHiddenWithdrawalGoal).filter(
        BudgetVariantHiddenWithdrawalGoal.variant_id == variant_id,
    ).delete()
    for goal_id in hidden_ids:
        db.add(BudgetVariantHiddenWithdrawalGoal(variant_id=variant_id, goal_id=goal_id))
    db.flush()
