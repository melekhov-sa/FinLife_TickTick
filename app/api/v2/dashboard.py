"""GET /api/v2/dashboard — aggregated dashboard data."""
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, field_serializer
from sqlalchemy.orm import Session

from app.infrastructure.db.session import get_db
from app.api.v2.deps import get_user_id
from app.application.dashboard import DashboardService
from app.config import get_settings

router = APIRouter()

_JUBILEE_AGES = {30, 40, 50, 60, 70, 75, 80, 90, 100}

# ── Pydantic response models ──────────────────────────────────────────────────

class ProgressBlock(BaseModel):
    total: int
    done: int
    left: int


class DashboardItem(BaseModel):
    kind: str
    id: int
    title: str
    date: date | None
    time: str | None = None
    is_done: bool
    is_overdue: bool
    category_emoji: str | None
    category_name: str | None = None
    meta: dict[str, Any]

    @field_serializer("date")
    def serialize_date(self, v: date | None) -> str | None:
        return v.isoformat() if v else None


class TodayBlock(BaseModel):
    overdue: list[DashboardItem]
    active: list[DashboardItem]
    done: list[DashboardItem]
    events: list[DashboardItem]
    progress: ProgressBlock
    vacation: bool = False
    vacation_end: str | None = None


class UpcomingPayment(BaseModel):
    occurrence_id: int
    template_id: int
    title: str
    scheduled_date: date
    kind: str
    kind_label: str
    amount: Decimal | None = None
    amount_formatted: str
    days_until: int
    wallet_id: int | None = None
    destination_wallet_id: int | None = None
    category_id: int | None = None

    @field_serializer("scheduled_date")
    def serialize_date(self, v: date) -> str:
        return v.isoformat()

    @field_serializer("amount")
    def serialize_amount(self, v: Decimal | None) -> float | None:
        return float(v) if v is not None else None


class HeatmapCell(BaseModel):
    date: date
    done_count: int
    due_count: int
    ratio: float
    level: int

    @field_serializer("date")
    def serialize_date(self, v: date) -> str:
        return v.isoformat()


class FinancialCurrencyBlock(BaseModel):
    income: float
    expense: float
    difference: float


class FinStateBlock(BaseModel):
    regular_total: int
    credit_total: int
    savings_total: int
    collection_total: int
    # Оценка коллекции — именно она входит в активы (кошелёк COLLECTION
    # держит то же число, поэтому в сумму он больше не добавляется).
    collection_value: int = 0
    # Сколько вложено: справочная строка карточки, в итог не входит.
    collection_cost: int
    # Активы и пассивы целиком, включая долги людям и от людей.
    # Фин. результат — их разница.
    assets_total: int = 0
    liabilities_total: int = 0
    financial_result: int
    debt_load_pct: int | None
    capital_delta_30: int | None


class FeedEvent(BaseModel):
    icon: str
    title: str
    subtitle: str
    occurred_at: datetime
    time_str: str
    amount_label: str | None
    amount_css: str | None

    @field_serializer("occurred_at")
    def serialize_dt(self, v: datetime) -> str:
        return v.isoformat()


class FeedGroup(BaseModel):
    label: str
    date: date
    events: list[FeedEvent]

    @field_serializer("date")
    def serialize_date(self, v: date) -> str:
        return v.isoformat()


class LevelBlock(BaseModel):
    level: int
    total_xp: int
    current_level_xp: int
    xp_to_next_level: int
    percent_progress: float
    xp_this_month: int


class EfficiencyBlock(BaseModel):
    score: int
    snapshot_date: date | None

    @field_serializer("snapshot_date")
    def serialize_date(self, v: date | None) -> str | None:
        return v.isoformat() if v else None


class WeekEvent(BaseModel):
    event_id: int
    occurrence_id: int
    title: str
    start_date: date
    start_time: str | None
    category_emoji: str | None
    is_today: bool
    person_age: int | None = None
    is_jubilee: bool = False
    completion_mode: str = "end_of_day"
    is_completed: bool = False

    @field_serializer("start_date")
    def serialize_date(self, v: date) -> str:
        return v.isoformat()


class ExpiringSub(BaseModel):
    subscription_id: int
    # None — своя часть подписки (paid_until_self), иначе конкретный участник.
    # Раньше для своей части слали member_id=0, и две такие подписки
    # получали на фронте одинаковый React-ключ.
    member_id: int | None
    contact_name: str
    subscription_title: str
    paid_until: date
    days_left: int

    @field_serializer("paid_until")
    def serialize_date(self, v: date) -> str:
        return v.isoformat()


class ShoppingItem(BaseModel):
    id: int
    title: str
    status: str
    sort_order: int
    price: Decimal | None = None
    currency: str = "RUB"
    # Дата, к которой хочется купить; в этот день заводится задача «Купить …»
    want_by: date | None = None

    @field_serializer("want_by")
    def serialize_want_by(self, v: date | None) -> str | None:
        return v.isoformat() if v else None


class ExpiringDoc(BaseModel):
    id: int
    title: str
    doc_type: str | None
    expiry_date: date
    days_left: int

    @field_serializer("expiry_date")
    def serialize_date(self, v: date) -> str:
        return v.isoformat()


class DashboardResponse(BaseModel):
    today: TodayBlock
    upcoming_payments: list[UpcomingPayment]
    habit_heatmap: list[HeatmapCell]
    financial_summary: dict[str, FinancialCurrencyBlock]
    fin_state: FinStateBlock
    feed: list[FeedGroup]
    level: LevelBlock | None
    efficiency: EfficiencyBlock | None
    week_events: list[WeekEvent]
    expiring_subs: list[ExpiringSub]
    expiring_docs: list[ExpiringDoc] = []
    shopping_list_id: int | None = None
    shopping_items: list[ShoppingItem] = []


# ── Route ─────────────────────────────────────────────────────────────────────

@router.get("/dashboard", response_model=DashboardResponse)
def get_dashboard(request: Request, db: Session = Depends(get_db)):
    from app.infrastructure.db.models import (
        EfficiencySnapshot, EventOccurrenceModel, CalendarEventModel,
        WorkCategory, SubscriptionMemberModel, SubscriptionModel, ContactModel,
    )
    from app.application.xp import XpService

    user_id = get_user_id(request, db)
    svc = DashboardService(db)
    today = datetime.now(ZoneInfo(get_settings().TIMEZONE)).date()

    # Досоздаём занятия на сегодня при чтении — генерация при создании
    # привычки/задачи ненадёжна (гонка с фоновым планировщиком), поэтому
    # дашборд гарантирует, что сегодняшние вхождения существуют. Идемпотентно.
    from app.application.occurrence_generator import OccurrenceGenerator
    try:
        OccurrenceGenerator(db).generate_all(user_id)
    except Exception:
        pass  # генерация не должна ронять дашборд

    # ── Existing blocks ────────────────────────────────────────────────────────
    today_block_raw = svc.get_today_block(user_id, today)
    upcoming_raw = svc.get_upcoming_payments(user_id, today)
    heatmap_raw = svc.get_habit_heatmap(user_id, today)
    fin_summary_raw = svc.get_financial_summary(user_id, today)
    fin_state_raw = svc.get_fin_state_summary(user_id, today)
    feed_raw = svc.get_dashboard_feed(user_id, today)

    # ── Level ──────────────────────────────────────────────────────────────────
    try:
        xp_data = XpService(db).get_xp_profile(user_id)
        level_block = LevelBlock(
            level=xp_data["level"],
            total_xp=xp_data["total_xp"],
            current_level_xp=xp_data["current_level_xp"],
            xp_to_next_level=xp_data["xp_to_next_level"],
            percent_progress=float(xp_data.get("percent_progress", 0)),
            xp_this_month=xp_data.get("xp_this_month", 0),
        )
    except Exception:
        level_block = None

    # ── Efficiency ─────────────────────────────────────────────────────────────
    try:
        snap = (
            db.query(EfficiencySnapshot)
            .filter(EfficiencySnapshot.account_id == user_id)
            .order_by(EfficiencySnapshot.snapshot_date.desc())
            .first()
        )
        efficiency_block = EfficiencyBlock(
            score=int(snap.efficiency_score) if snap else 0,
            snapshot_date=snap.snapshot_date if snap else None,
        ) if snap else None
    except Exception:
        efficiency_block = None

    # ── Week events ────────────────────────────────────────────────────────────
    week_end = today + timedelta(days=6)
    try:
        # Batch-load category emojis
        wc_rows = db.query(WorkCategory).filter(WorkCategory.account_id == user_id).all()
        wc_emoji_map = {w.category_id: w.emoji for w in wc_rows if w.emoji}

        occ_rows = (
            db.query(EventOccurrenceModel)
            .filter(
                EventOccurrenceModel.account_id == user_id,
                EventOccurrenceModel.is_cancelled == False,  # noqa: E712
                EventOccurrenceModel.start_date >= today,
                EventOccurrenceModel.start_date <= week_end,
            )
            .order_by(
                EventOccurrenceModel.start_date.asc(),
                EventOccurrenceModel.start_time.asc().nullslast(),
            )
            .limit(20)
            .all()
        )

        ev_cache: dict[int, CalendarEventModel] = {}
        week_events: list[WeekEvent] = []
        for occ in occ_rows:
            if occ.event_id not in ev_cache:
                ev = db.query(CalendarEventModel).filter(
                    CalendarEventModel.event_id == occ.event_id
                ).first()
                if ev:
                    ev_cache[occ.event_id] = ev
            ev = ev_cache.get(occ.event_id)
            if ev and ev.is_active:
                person_age: int | None = None
                is_jubilee = False
                if ev.birth_year and occ.start_date:
                    person_age = occ.start_date.year - ev.birth_year
                    is_jubilee = person_age in _JUBILEE_AGES
                week_events.append(WeekEvent(
                    event_id=occ.event_id,
                    occurrence_id=occ.id,
                    title=ev.title,
                    start_date=occ.start_date,
                    start_time=str(occ.start_time) if occ.start_time else None,
                    category_emoji=wc_emoji_map.get(ev.category_id) if ev.category_id else None,
                    is_today=(occ.start_date == today),
                    person_age=person_age,
                    is_jubilee=is_jubilee,
                    completion_mode=ev.completion_mode,
                    is_completed=occ.is_completed,
                ))
    except Exception:
        week_events = []

    # ── Expiring subscriptions ─────────────────────────────────────────────────
    try:
        member_horizon = today + timedelta(days=14)
        self_horizon = today + timedelta(days=14)

        member_rows = (
            db.query(SubscriptionMemberModel)
            .filter(
                SubscriptionMemberModel.account_id == user_id,
                SubscriptionMemberModel.is_archived == False,  # noqa: E712
                SubscriptionMemberModel.paid_until != None,  # noqa: E711
                SubscriptionMemberModel.paid_until <= member_horizon,
            )
            .order_by(SubscriptionMemberModel.paid_until.asc())
            .limit(20)
            .all()
        )

        self_rows = (
            db.query(SubscriptionModel)
            .filter(
                SubscriptionModel.account_id == user_id,
                SubscriptionModel.is_archived == False,  # noqa: E712
                SubscriptionModel.paid_until_self != None,  # noqa: E711
                SubscriptionModel.paid_until_self <= self_horizon,
            )
            .order_by(SubscriptionModel.paid_until_self.asc())
            .limit(20)
            .all()
        )

        contact_cache: dict[int, ContactModel] = {}
        sub_cache: dict[int, SubscriptionModel] = {}
        expiring_subs: list[ExpiringSub] = []

        for m in member_rows:
            if m.contact_id not in contact_cache:
                c = db.query(ContactModel).filter(ContactModel.id == m.contact_id).first()
                if c:
                    contact_cache[m.contact_id] = c
            if m.subscription_id not in sub_cache:
                s = db.query(SubscriptionModel).filter(SubscriptionModel.id == m.subscription_id).first()
                if s:
                    sub_cache[m.subscription_id] = s

            contact = contact_cache.get(m.contact_id)
            sub = sub_cache.get(m.subscription_id)
            if contact and sub:
                expiring_subs.append(ExpiringSub(
                    subscription_id=sub.id,
                    member_id=m.id,
                    contact_name=contact.name,
                    subscription_title=sub.name,
                    paid_until=m.paid_until,
                    days_left=(m.paid_until - today).days,
                ))

        for s in self_rows:
            expiring_subs.append(ExpiringSub(
                subscription_id=s.id,
                member_id=None,
                contact_name="Вы",
                subscription_title=s.name,
                paid_until=s.paid_until_self,
                days_left=(s.paid_until_self - today).days,
            ))

        expiring_subs.sort(key=lambda x: x.paid_until)
    except Exception:
        expiring_subs = []

    # ── Expiring documents ─────────────────────────────────────────────────────
    expiring_docs: list[ExpiringDoc] = []
    try:
        from app.infrastructure.db.models import DocumentModel
        doc_horizon = today + timedelta(days=60)
        doc_rows = (
            db.query(DocumentModel)
            .filter(
                DocumentModel.account_id == user_id,
                DocumentModel.is_archived == False,  # noqa: E712
                DocumentModel.expiry_date <= doc_horizon,
            )
            .order_by(DocumentModel.expiry_date.asc())
            .limit(10)
            .all()
        )
        expiring_docs = [
            ExpiringDoc(
                id=d.id,
                title=d.title,
                doc_type=d.doc_type,
                expiry_date=d.expiry_date,
                days_left=(d.expiry_date - today).days,
            )
            for d in doc_rows
        ]
    except Exception:
        expiring_docs = []

    # ── Assemble response ──────────────────────────────────────────────────────

    def _to_item(d: dict) -> DashboardItem:
        return DashboardItem(
            kind=d["kind"],
            id=d["id"],
            title=d["title"],
            date=d.get("date"),
            time=str(d["time"]) if d.get("time") else None,
            is_done=d["is_done"],
            is_overdue=d["is_overdue"],
            category_emoji=d.get("category_emoji"),
            category_name=d.get("category_name"),
            meta={k: (str(v) if isinstance(v, Decimal) else v) for k, v in d.get("meta", {}).items()},
        )

    today_block = TodayBlock(
        overdue=[_to_item(x) for x in today_block_raw["overdue"]],
        active=[_to_item(x) for x in today_block_raw["active"]],
        done=[_to_item(x) for x in today_block_raw["done"]],
        events=[_to_item(x) for x in today_block_raw["events"]],
        progress=ProgressBlock(**today_block_raw["progress"]),
        vacation=today_block_raw.get("vacation", False),
        vacation_end=today_block_raw.get("vacation_end"),
    )

    upcoming = [
        UpcomingPayment(
            occurrence_id=p["occurrence_id"],
            template_id=p["template_id"],
            title=p["title"],
            scheduled_date=p["scheduled_date"],
            kind=p["kind"],
            kind_label=p["kind_label"],
            amount=p["amount"],
            amount_formatted=p["amount_formatted"],
            days_until=p["days_until"],
            wallet_id=p.get("wallet_id"),
            destination_wallet_id=p.get("destination_wallet_id"),
            category_id=p.get("category_id"),
        )
        for p in upcoming_raw
    ]

    heatmap = [HeatmapCell(**c) for c in heatmap_raw]

    fin_summary = {
        cur: FinancialCurrencyBlock(
            income=float(v["income"]),
            expense=float(v["expense"]),
            difference=float(v["difference"]),
        )
        for cur, v in fin_summary_raw.items()
    }

    fin_state = FinStateBlock(**fin_state_raw)

    feed = []
    for group in feed_raw:
        events = [
            FeedEvent(
                icon=e["icon"],
                title=e["title"],
                subtitle=e["subtitle"],
                occurred_at=e["occurred_at"],
                time_str=e["time_str"],
                amount_label=e.get("amount_label"),
                amount_css=e.get("amount_css"),
            )
            for e in group["events"]
        ]
        feed.append(FeedGroup(label=group["label"], date=group["date"], events=events))

    # ── Shopping list widget ───────────────────────────────────────────────────
    shopping_list_id: int | None = None
    shopping_items: list[ShoppingItem] = []
    try:
        from app.infrastructure.db.models import SharedList, SharedListItem
        shopping_list = (
            db.query(SharedList)
            .filter(SharedList.account_id == user_id, SharedList.list_type == "shopping")
            .order_by(SharedList.id)
            .first()
        )
        if shopping_list:
            shopping_list_id = shopping_list.id
            today_start = datetime.combine(today, datetime.min.time(), tzinfo=ZoneInfo(get_settings().TIMEZONE))
            rows = (
                db.query(SharedListItem)
                .filter(
                    SharedListItem.list_id == shopping_list.id,
                    (SharedListItem.status == "open") |
                    ((SharedListItem.status == "done") & (SharedListItem.completed_at >= today_start)),
                )
                .order_by(SharedListItem.sort_order, SharedListItem.id)
                .all()
            )
            shopping_items = [
                ShoppingItem(
                    id=r.id, title=r.title, status=r.status, sort_order=r.sort_order,
                    price=r.price, currency=r.currency, want_by=r.want_by,
                )
                for r in rows
            ]
    except Exception:
        pass

    return DashboardResponse(
        today=today_block,
        upcoming_payments=upcoming,
        habit_heatmap=heatmap,
        financial_summary=fin_summary,
        fin_state=fin_state,
        feed=feed,
        level=level_block,
        efficiency=efficiency_block,
        week_events=week_events,
        expiring_subs=expiring_subs,
        expiring_docs=expiring_docs,
        shopping_list_id=shopping_list_id,
        shopping_items=shopping_items,
    )
