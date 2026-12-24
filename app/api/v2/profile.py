"""GET /api/v2/profile — user profile data (XP, level, activity)."""
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.infrastructure.db.session import get_db
from app.api.v2.deps import get_user_id
from app.application.profile import ProfileService
from app.infrastructure.db.models import User

router = APIRouter()

# Смены пароля здесь больше нет: вход через Supabase, и пароль меняется
# там же (фронт: supabase.auth.updateUser). Старый эндпоинт менял
# локальный password_hash, которым вход не пользуется.


class UiPrefsOut(BaseModel):
    ui_prefs: dict[str, Any]  # ключ → настройки виджета (напр. «quick_expense»)


@router.get("/profile/ui-prefs", response_model=UiPrefsOut)
def get_ui_prefs(request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    user = db.query(User).filter(User.id == user_id).first()
    return {"ui_prefs": (user.ui_prefs if user else None) or {}}


class UiPrefsIn(BaseModel):
    key: str          # напр. "quick_expense"
    value: dict


@router.put("/profile/ui-prefs")
def put_ui_prefs(body: UiPrefsIn, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    if len(body.key) > 64:
        raise HTTPException(status_code=400, detail="Слишком длинный ключ")
    prefs = dict(user.ui_prefs or {})
    prefs[body.key] = body.value
    user.ui_prefs = prefs
    db.commit()
    return {"ok": True, "ui_prefs": prefs}


class XpLevelOut(BaseModel):
    level: int
    xp_total: int
    xp_in_level: int
    xp_needed: int
    progress_pct: float


class XpEventOut(BaseModel):
    created_at: str  # «ДД-ММ-ГГГГ ЧЧ:ММ» по Москве
    description: str
    xp_amount: int
    reason: str


class DailyXpOut(BaseModel):
    date_str: str  # «ДД-ММ-ГГГГ»
    day: int
    xp: int


class MonthlyXpOut(BaseModel):
    year: int
    month: int
    month_name: str
    xp: int


class ActivityOut(BaseModel):
    activity_index: int  # 0–100 за 7 дней
    trend_delta: int
    points_7d: int
    points_prev_7d: int
    points_30d_total: int
    points_30d_avg: float
    best_day_date_30d: str | None
    best_day_points_30d: int


class ProfileOut(BaseModel):
    email: str
    registration_date: str  # «ДД-ММ-ГГГГ» или «—»
    days_in_system: int
    xp: XpLevelOut
    level_title: str
    recent_xp_events: list[XpEventOut]
    daily_xp: list[DailyXpOut]
    daily_xp_total: int
    monthly_xp: list[MonthlyXpOut]  # от старых месяцев к текущему
    current_month_label: str
    activity: ActivityOut
    theme: str | None
    enable_task_expense_link: bool
    enable_task_templates: bool
    enable_task_reschedule_reasons: bool
    digest_morning: bool
    digest_evening: bool


@router.get("/profile", response_model=ProfileOut)
def get_profile(request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    data = ProfileService(db).get_profile_data(user_id)
    user = db.query(User).filter(User.id == user_id).first()

    # Serialize xp daily/monthly (might have complex objects)
    def _ser_list(lst):
        result = []
        for item in (lst or []):
            d = {}
            for k, v in item.items():
                if hasattr(v, "isoformat"):
                    d[k] = v.isoformat()
                else:
                    d[k] = v
            result.append(d)
        return result

    xp_raw = data["xp"]
    xp = {
        "level": xp_raw["level"],
        "xp_total": xp_raw["total_xp"],
        "xp_in_level": xp_raw["current_level_xp"],
        "xp_needed": xp_raw["xp_to_next_level"],
        "progress_pct": xp_raw["percent_progress"],
    }

    return {
        "email": data["email"],
        "registration_date": data["registration_date"],
        "days_in_system": data["days_in_system"],
        "xp": xp,
        "level_title": data["level_title"],
        "recent_xp_events": _ser_list(data["recent_xp_events"]),
        "daily_xp": data["daily_xp"],
        "daily_xp_total": data["daily_xp_total"],
        "monthly_xp": data["monthly_xp"],
        "current_month_label": data["current_month_label"],
        "activity": data["activity"],
        "theme": user.theme if user else None,
        "enable_task_expense_link": user.enable_task_expense_link if user else False,
        "enable_task_templates": user.enable_task_templates if user else False,
        "enable_task_reschedule_reasons": user.enable_task_reschedule_reasons if user else False,
        "digest_morning": user.digest_morning if user else True,
        "digest_evening": user.digest_evening if user else True,
    }
