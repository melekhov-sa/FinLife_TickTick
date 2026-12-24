"""
Вердикт точности плана по статье за месяц — из окна клетки расширенного бюджета.

GET  /api/v2/plan-accuracy/verdict — текущий вердикт (месяц, статья).
POST /api/v2/plan-accuracy/verdict — поставить/снять вердикт.

По вердиктам «Статистика бюджета» считает точность плана. Отдельная
страница «Точность плана» убрана 24.12 (юзер перешёл на «Статистику»).
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.infrastructure.db.session import get_db
from app.api.v2.deps import get_user_id
from app.infrastructure.db.models import PlanAccuracyVerdict
from app.application.plan_accuracy import CORRIDOR

router = APIRouter(prefix="/plan-accuracy", tags=["plan-accuracy"])


@router.get("/verdict")
def get_verdict(
    request: Request,
    year: int = Query(...), month: int = Query(...), category_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """Текущий вердикт ячейки + классификация (для окна плана в бюджете)."""
    user_id = get_user_id(request, db)
    row = db.query(PlanAccuracyVerdict).filter(
        PlanAccuracyVerdict.account_id == user_id,
        PlanAccuracyVerdict.year == year,
        PlanAccuracyVerdict.month == month,
        PlanAccuracyVerdict.category_id == category_id,
    ).first()
    return {"verdict": row.verdict if row else None, "corridor_pct": round(CORRIDOR * 100)}


class VerdictIn(BaseModel):
    year: int
    month: int
    category_id: int
    verdict: str | None  # FIT | MISS | null (снять)


@router.post("/verdict")
def set_verdict(body: VerdictIn, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    if body.verdict not in ("FIT", "MISS", None):
        raise HTTPException(400, "verdict: FIT, MISS или null")

    row = db.query(PlanAccuracyVerdict).filter(
        PlanAccuracyVerdict.account_id == user_id,
        PlanAccuracyVerdict.year == body.year,
        PlanAccuracyVerdict.month == body.month,
        PlanAccuracyVerdict.category_id == body.category_id,
    ).first()

    if body.verdict is None:
        if row:
            db.delete(row)
            db.commit()
        return {"ok": True, "verdict": None}

    if row:
        row.verdict = body.verdict
    else:
        db.add(PlanAccuracyVerdict(
            account_id=user_id, year=body.year, month=body.month,
            category_id=body.category_id, verdict=body.verdict,
        ))
    db.commit()
    return {"ok": True, "verdict": body.verdict}
