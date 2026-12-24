"""
Точность плана: классификация статей и общие карты факт/план.

Правила (согласовано с юзером):
- коридор ±15% от плана → авто-«точно»;
- перерасход больше +15% → всегда «мимо» (вердиктом не помечается);
- недорасход меньше −15% (в т.ч. факт 0) → по ручному вердикту:
  FIT («сэкономил/вписался») = точно, MISS = мимо, без вердикта = ждёт оценки.

По этой классификации «Статистика бюджета» считает точность плана;
вердикты ставятся в окне клетки расширенного бюджета.
"""

from sqlalchemy.orm import Session

from app.infrastructure.db.models import (
    PlanAccuracyVerdict,
)

CORRIDOR = 0.15


def classify(plan: float, fact: float, verdict: str | None, closed: bool = False) -> str:
    """Статус ячейки: 'accurate' | 'miss' | 'pending' | 'skip'.

    closed=True (статья закрыта на период) для недорасхода = авто-«вписался»:
    закрыл → сэкономил. Явный вердикт перебивает авто.
    """
    if plan <= 0:
        return "skip"
    lo = plan * (1 - CORRIDOR)
    hi = plan * (1 + CORRIDOR)
    if fact > hi:
        return "miss"          # перерасход вне коридора — всегда мимо
    if fact >= lo:
        return "accurate"      # в коридоре
    # недорасход вне коридора — вердикт → закрытие → ждёт
    if verdict == "FIT":
        return "accurate"
    if verdict == "MISS":
        return "miss"
    if closed:
        return "accurate"      # закрыл статью = осознанно сэкономил
    return "pending"


def load_verdicts(db: Session, user_id: int) -> dict:
    """(year, month, category_id) → 'FIT' | 'MISS'."""
    rows = (
        db.query(PlanAccuracyVerdict)
        .filter(PlanAccuracyVerdict.account_id == user_id)
        .all()
    )
    return {(r.year, r.month, r.category_id): r.verdict for r in rows}


def load_closures(db: Session, user_id: int) -> set:
    """{(year, month, category_id)} — закрытые расходные/доходные статьи."""
    from app.infrastructure.db.models import BudgetPeriodClosure
    rows = (
        db.query(BudgetPeriodClosure)
        .filter(
            BudgetPeriodClosure.account_id == user_id,
            BudgetPeriodClosure.entity_type == "category",
        )
        .all()
    )
    # entity_type='category' → entity_id это category_id (модель хранит в entity_id)
    return {(r.year, r.month, r.entity_id) for r in rows}
