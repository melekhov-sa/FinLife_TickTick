"""GET /api/v2/plan — Plan timeline view (tasks + events + habits + planned_ops)."""
from datetime import date, timedelta
from decimal import Decimal

from typing import Any

from fastapi import APIRouter, Depends, Request, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.infrastructure.db.session import get_db
from app.api.v2.deps import get_user_id
from app.application.plan import build_plan_view
from app.application.occurrence_generator import OccurrenceGenerator
from app.utils.clock import today_local

router = APIRouter()


# ── Модель ответа (из неё сайт получает типы — types/openapi.generated.ts) ────

class PlanHoliday(BaseModel):
    name: str
    icon: str
    theme: str


class PlanEntryOut(BaseModel):
    kind: str  # task | task_occ | habit | event | planned_op
    id: int
    title: str
    date: str | None
    time: str | None  # «HH:MM»
    is_done: bool
    is_overdue: bool
    status: str | None
    category_emoji: str | None
    category_title: str | None
    meta: dict[str, Any]


class PlanDayGroupOut(BaseModel):
    date: str | None
    date_label: str
    is_today: bool
    is_overdue_group: bool
    day_type: str
    holiday: PlanHoliday | None
    vacation: bool
    entries: list[PlanEntryOut]


class PlanSummaryOut(BaseModel):
    today_count: int
    week_count: int
    overdue_count: int
    done_today_count: int


class PlanProgressOut(BaseModel):
    total: int
    done: int
    left: int


class PlanOut(BaseModel):
    tab: str
    range_days: int
    today: str
    summary: PlanSummaryOut
    today_progress: PlanProgressOut
    day_groups: list[PlanDayGroupOut]
    done_today: list[PlanEntryOut]


def _serialize_value(v):
    """Convert Python date/time/Decimal to JSON-safe types."""
    if v is None:
        return None
    if isinstance(v, Decimal):
        return float(v)
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v


def _serialize_meta(meta: dict) -> dict:
    return {k: _serialize_value(v) for k, v in (meta or {}).items()}


def _serialize_item(item: dict) -> dict:
    return {
        "kind": item["kind"],
        "id": item["id"],
        "title": item["title"],
        "date": item["date"].isoformat() if item.get("date") else None,
        "time": str(item["time"])[:5] if item.get("time") else None,
        "is_done": item["is_done"],
        "is_overdue": item["is_overdue"],
        "status": item.get("status"),
        "category_emoji": item.get("category_emoji"),
        "category_title": item.get("category_title"),
        "meta": _serialize_meta(item.get("meta", {})),
    }


def _serialize_group(group: dict) -> dict:
    holiday = group.get("holiday")
    return {
        "date": group["date"].isoformat() if group.get("date") else None,
        "date_label": group["date_label"],
        "is_today": group["is_today"],
        "is_overdue_group": group["is_overdue_group"],
        "day_type": group.get("day_type", "work"),
        "holiday": (
            {"name": holiday["name"], "icon": holiday["icon"], "theme": holiday["theme"]}
            if holiday else None
        ),
        "vacation": group.get("vacation", False),
        "entries": [_serialize_item(e) for e in group["entries"]],
    }


@router.get("/plan", response_model=PlanOut)
def get_plan(
    request: Request,
    tab: str = Query("active", pattern="^(active|done|archive)$"),
    range: int = Query(7),
    start_date: str = Query(None),
    db: Session = Depends(get_db),
):
    user_id = get_user_id(request, db)
    today = today_local()
    range_days = max(1, min(range, 90))

    OccurrenceGenerator(db).generate_event_occurrences(user_id)

    # Calendar mode: explicit start_date (may be before today)
    view_from = today
    if start_date:
        try:
            view_from = date.fromisoformat(start_date)
            # Allow up to 31 days in the past for calendar windows
            min_date = today - timedelta(days=31)
            if view_from < min_date:
                view_from = min_date
        except ValueError:
            view_from = today

    view = build_plan_view(db, user_id, today, tab=tab, range_days=range_days, date_from=view_from)

    return {
        "tab": view["tab"],
        "range_days": view["range_days"],
        "today": today.isoformat(),
        "summary": view["summary"],
        "today_progress": view["today_progress"],
        "day_groups": [_serialize_group(g) for g in view["day_groups"]],
        "done_today": [_serialize_item(i) for i in view["done_today"]],
    }
