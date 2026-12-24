from datetime import date, datetime, timedelta, timezone
from typing import Literal
from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends, Request, Query, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.infrastructure.db.session import get_db
from app.api.v2.deps import get_user_id
from app.api.v2.ownership import own_fin_category, own_wallets
from app.api.v2.parsing import bad_input, parse_amount, parse_date
from app.application.id_sequence import next_entity_id
from app.infrastructure.db.models import (
    OperationOccurrence, OperationTemplateAmount, OperationTemplateModel, RecurrenceRuleModel, WalletBalance,
)
from app.application.occurrence_dates import OP_OCC_DATE, effective_date
from app.application.occurrence_amount import next_amount_change, occurrence_amount, series_amount
from app.utils.clock import today_local

router = APIRouter()


# ── Schemas ───────────────────────────────────────────────────────────────────

class AmountChangeOut(BaseModel):
    effective_from: str
    amount: str


class AmountChangeIn(BaseModel):
    """Строка графика сумм: с даты effective_from (ГГГГ-ММ-ДД) — сумма amount."""
    effective_from: str
    amount: str


class PlannedOpItem(BaseModel):
    template_id: int
    title: str
    kind: str
    amount: str | None = Field(description="Сумма шаблона — до первой строки графика (её правит поле «Сумма»).")
    amount_now: str | None = Field(None, description="Сумма, которая действует сегодня, с учётом графика.")
    next_change: AmountChangeOut | None = Field(None, description="Ближайшее изменение суммы по графику.")
    amount_changes: list[AmountChangeOut] = Field(default_factory=list, description="График сумм по возрастанию даты.")
    wallet_id: int | None
    wallet_title: str | None
    destination_wallet_id: int | None
    destination_wallet_title: str | None
    category_id: int | None
    from_goal_id: int | None
    to_goal_id: int | None
    freq: str | None
    interval: int = 1
    active_from: str
    active_until: str | None
    is_archived: bool


class UpcomingOccurrence(BaseModel):
    id: int
    template_id: int
    title: str
    kind: str
    amount: str | None
    scheduled_date: str
    status: str
    is_overdue: bool
    wallet_id: int | None = None
    destination_wallet_id: int | None = None
    category_id: int | None = None
    from_goal_id: int | None = None
    to_goal_id: int | None = None


class PlannedOpUpdate(BaseModel):
    title: str | None = None
    amount: str | None = None
    # График сумм целиком: пришёл — заменяет прежний ([] — очистить),
    # не пришёл — не трогается.
    amount_changes: list[AmountChangeIn] | None = None
    active_until: str | None = None
    wallet_id: int | None = None
    destination_wallet_id: int | None = None
    category_id: int | None = None
    from_goal_id: int | None = None
    to_goal_id: int | None = None


class PlannedOpCreate(BaseModel):
    kind: str
    title: str
    amount: str | None = None
    freq: str = "MONTHLY"
    # Каждые N периодов: freq задаёт единицу, interval — сколько их.
    # «Каждые 6 месяцев» это MONTHLY + 6.
    interval: int = 1
    wallet_id: int | None = None
    destination_wallet_id: int | None = None
    category_id: int | None = None
    from_goal_id: int | None = None
    to_goal_id: int | None = None
    active_from: str | None = None
    active_until: str | None = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_template_or_404(template_id: int, user_id: int, db: Session) -> OperationTemplateModel:
    t = db.query(OperationTemplateModel).filter(
        OperationTemplateModel.template_id == template_id,
        OperationTemplateModel.account_id == user_id,
    ).first()
    if not t:
        raise HTTPException(404, "Template not found")
    return t


def _get_occurrence_or_404(occurrence_id: int, user_id: int, db: Session) -> OperationOccurrence:
    occ = db.query(OperationOccurrence).filter(
        OperationOccurrence.id == occurrence_id,
        OperationOccurrence.account_id == user_id,
    ).first()
    if not occ:
        raise HTTPException(404, "Occurrence not found")
    return occ


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/planned-ops", response_model=list[PlannedOpItem])
def list_planned_ops(
    request: Request,
    db: Session = Depends(get_db),
    archived: bool = Query(False),
):
    user_id = get_user_id(request, db)
    q = db.query(OperationTemplateModel).filter(
        OperationTemplateModel.account_id == user_id,
        OperationTemplateModel.is_archived == archived,
    )
    templates = q.order_by(OperationTemplateModel.template_id.desc()).all()

    all_wallet_ids = set()
    for t in templates:
        if t.wallet_id:
            all_wallet_ids.add(t.wallet_id)
        if t.destination_wallet_id:
            all_wallet_ids.add(t.destination_wallet_id)

    wallet_map = {}
    if all_wallet_ids:
        wallets = db.query(WalletBalance).filter(
            WalletBalance.wallet_id.in_(all_wallet_ids), WalletBalance.account_id == user_id,
        ).all()
        wallet_map = {w.wallet_id: w.title for w in wallets}

    rule_ids = [t.rule_id for t in templates if t.rule_id]
    rule_map = {}
    if rule_ids:
        rules = db.query(RecurrenceRuleModel).filter(RecurrenceRuleModel.rule_id.in_(rule_ids)).all()
        rule_map = {r.rule_id: r for r in rules}

    today = today_local()

    def _change(c) -> AmountChangeOut | None:
        return AmountChangeOut(effective_from=c.effective_from.isoformat(), amount=str(c.amount)) if c else None

    def _str(v) -> str | None:
        return str(v) if v is not None else None

    return [
        PlannedOpItem(
            template_id=t.template_id,
            title=t.title,
            kind=t.kind,
            amount=_str(t.amount),
            amount_now=_str(series_amount(t, today)),
            next_change=_change(next_amount_change(t, today)),
            amount_changes=[_change(c) for c in t.amount_changes],
            wallet_id=t.wallet_id,
            wallet_title=wallet_map.get(t.wallet_id) if t.wallet_id else None,
            destination_wallet_id=t.destination_wallet_id,
            destination_wallet_title=wallet_map.get(t.destination_wallet_id) if t.destination_wallet_id else None,
            category_id=t.category_id,
            from_goal_id=t.from_goal_id,
            to_goal_id=t.to_goal_id,
            freq=rule_map[t.rule_id].freq if t.rule_id and t.rule_id in rule_map else None,
            interval=rule_map[t.rule_id].interval if t.rule_id and t.rule_id in rule_map else 1,
            active_from=t.active_from.isoformat(),
            active_until=t.active_until.isoformat() if t.active_until else None,
            is_archived=t.is_archived,
        )
        for t in templates
    ]


@router.get("/planned-ops/upcoming", response_model=list[UpcomingOccurrence])
def list_upcoming(request: Request, db: Session = Depends(get_db)):
    from app.application.occurrence_generator import OccurrenceGenerator
    user_id = get_user_id(request, db)
    # Lazy generation: create missing occurrences for all active templates.
    # Ensures templates created while the id sequence was broken still get
    # their occurrences on the next page load.
    OccurrenceGenerator(db).generate_operation_occurrences(user_id)

    today = today_local()
    horizon = today + timedelta(days=90)

    rows = (
        db.query(OperationOccurrence, OperationTemplateModel)
        .join(OperationTemplateModel, OperationOccurrence.template_id == OperationTemplateModel.template_id)
        .filter(
            OperationOccurrence.account_id == user_id,
            OperationOccurrence.status == "ACTIVE",
            OP_OCC_DATE <= horizon,
            OperationTemplateModel.is_archived == False,
        )
        .order_by(OP_OCC_DATE.asc())
        .limit(50)
        .all()
    )

    return [
        UpcomingOccurrence(
            id=occ.id,
            template_id=tmpl.template_id,
            title=tmpl.title,
            kind=tmpl.kind,
            amount=str(occurrence_amount(occ, tmpl)) if occurrence_amount(occ, tmpl) is not None else None,
            # В поле отдаём перенесённую дату: клиент показывает её как
            # срок, а исходная ему не нужна (она лишь ключ вхождения).
            scheduled_date=effective_date(occ).isoformat(),
            status=occ.status,
            is_overdue=effective_date(occ) < today,
            wallet_id=tmpl.wallet_id,
            destination_wallet_id=tmpl.destination_wallet_id,
            category_id=tmpl.category_id,
            from_goal_id=tmpl.from_goal_id,
            to_goal_id=tmpl.to_goal_id,
        )
        for occ, tmpl in rows
    ]


class UpdateOccurrenceRequest(BaseModel):
    """Правка одного экземпляра — остальные повторы и шаблон не меняются.

    scheduled_date — перенос (YYYY-MM-DD); amount — своя сумма этого
    экземпляра, null или "" — снова сумма шаблона.
    apply_to="following" — сумма для этого и следующих платежей: строка
    графика шаблона с даты этого платежа (его scheduled_date).
    """
    scheduled_date: str | None = None
    amount: str | None = None
    apply_to: Literal["this", "following"] = "this"


_MAX_OCC_AMOUNT = Decimal("1000000000000")


def _money(raw) -> Decimal:
    """Сумма платежа или строки графика: > 0, до копеек; иначе 400."""
    value = parse_amount(raw).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if value <= 0:
        raise bad_input("Сумма должна быть больше нуля")
    if value >= _MAX_OCC_AMOUNT:
        raise bad_input("Слишком большая сумма")
    return value


def _parse_amount_changes(items: list[AmountChangeIn]) -> list[tuple[date, Decimal]]:
    """График сумм из запроса: даты без повторов, суммы > 0. Кривое — 400."""
    parsed: list[tuple[date, Decimal]] = []
    seen: set[date] = set()
    for item in items:
        day = parse_date(item.effective_from, "дата изменения суммы")
        if day is None:
            raise bad_input("Укажите дату изменения суммы")
        if day in seen:
            raise bad_input(f"Дата {day.strftime('%d.%m.%Y')} в графике сумм указана дважды")
        seen.add(day)
        parsed.append((day, _money(item.amount)))
    return sorted(parsed)


@router.patch("/planned-ops/occurrences/{occurrence_id}")
def update_planned_op_occurrence(
    occurrence_id: int,
    body: UpdateOccurrenceRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = get_user_id(request, db)
    occ = _get_occurrence_or_404(occurrence_id, user_id, db)
    fields = body.model_fields_set & {"scheduled_date", "amount"}
    if not fields:
        raise HTTPException(status_code=400, detail="Нечего менять: укажите дату или сумму")
    if occ.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Менять можно только активные операции")

    if "scheduled_date" in fields and body.scheduled_date:
        try:
            occ.display_date = date.fromisoformat(body.scheduled_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Некорректная дата")

    if "amount" in fields:
        following = body.apply_to == "following"
        if body.amount in (None, ""):
            if following:
                raise bad_input("Укажите сумму для этого и следующих платежей")
            occ.amount_override = None
        else:
            value = _money(body.amount)
            tmpl = db.query(OperationTemplateModel).filter(
                OperationTemplateModel.template_id == occ.template_id,
                OperationTemplateModel.account_id == user_id,
            ).first()
            in_effect = series_amount(tmpl, occ.scheduled_date)
            if following:
                # «Этот и следующие» — строка графика с даты этого платежа;
                # сам платёж (и все следующие без своей суммы) следуют ей.
                row = db.query(OperationTemplateAmount).filter(
                    OperationTemplateAmount.template_id == occ.template_id,
                    OperationTemplateAmount.effective_from == occ.scheduled_date,
                ).first()
                if row is not None:
                    row.amount = value
                elif value != in_effect:
                    db.add(OperationTemplateAmount(
                        account_id=user_id, template_id=occ.template_id,
                        effective_from=occ.scheduled_date, amount=value,
                    ))
                occ.amount_override = None
            else:
                # Та же сумма, что у повторов на эту дату, — не «своя»:
                # экземпляр снова следует за шаблоном и его графиком.
                occ.amount_override = None if value == in_effect else value

    db.commit()
    return {"ok": True}


@router.post("/planned-ops/occurrences/{occurrence_id}/skip")
def skip_occurrence(occurrence_id: int, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    occ = _get_occurrence_or_404(occurrence_id, user_id, db)
    occ.status = "SKIPPED"
    db.commit()
    return {"ok": True}


@router.post("/planned-ops/occurrences/{occurrence_id}/done")
def mark_occurrence_done(occurrence_id: int, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    occ = _get_occurrence_or_404(occurrence_id, user_id, db)
    occ.status = "DONE"
    occ.completed_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True}


@router.post("/planned-ops", status_code=201)
def create_planned_op(body: PlannedOpCreate, request: Request, db: Session = Depends(get_db)):
    from app.application.occurrence_generator import OccurrenceGenerator
    user_id = get_user_id(request, db)
    own_wallets(db, user_id, [body.wallet_id, body.destination_wallet_id])
    own_fin_category(db, user_id, body.category_id)

    amount: Decimal | None = None
    if body.amount is not None and body.amount != "":
        amount = parse_amount(body.amount)

    active_from = parse_date(body.active_from, "начало") or today_local()
    active_until = parse_date(body.active_until, "действует до")

    _WEEKDAY_NAMES = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
    # Номер берём тем же генератором, что и событийный путь. Если оставить
    # его последовательности Postgres, она не узнает об id, вставленных
    # явно проектором, отстанет от максимума и выдаст занятый номер —
    # ровно так и падало «duplicate key rule_id».
    rule = RecurrenceRuleModel(
        rule_id=next_entity_id(
            db,
            event_type="recurrence_rule_created",
            payload_key="rule_id",
            column=RecurrenceRuleModel.rule_id,
        ),
        account_id=user_id,
        freq=body.freq,
        interval=max(1, body.interval),
        start_date=active_from,
        until_date=active_until,
        by_monthday=active_from.day if body.freq == "MONTHLY" else None,
        by_weekday=_WEEKDAY_NAMES[active_from.weekday()] if body.freq == "WEEKLY" else None,
    )
    db.add(rule)
    db.flush()

    template = OperationTemplateModel(
        template_id=next_entity_id(
            db,
            event_type="operation_template_created",
            payload_key="template_id",
            column=OperationTemplateModel.template_id,
        ),
        account_id=user_id,
        title=body.title,
        kind=body.kind,
        amount=amount,
        wallet_id=body.wallet_id,
        destination_wallet_id=body.destination_wallet_id,
        category_id=body.category_id,
        from_goal_id=body.from_goal_id,
        to_goal_id=body.to_goal_id,
        active_from=active_from,
        active_until=active_until,
        rule_id=rule.rule_id,
        is_archived=False,
    )
    db.add(template)
    db.commit()

    OccurrenceGenerator(db).generate_operation_occurrences(user_id)

    return {"template_id": template.template_id}


@router.patch("/planned-ops/{template_id}")
def update_planned_op(template_id: int, body: PlannedOpUpdate, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    t = _get_template_or_404(template_id, user_id, db)
    fields = body.model_fields_set
    # График проверяется до любых правок: кривая строка — 400 и ничего не меняется.
    changes = (
        _parse_amount_changes(body.amount_changes)
        if "amount_changes" in fields and body.amount_changes is not None else None
    )
    if "title" in fields and body.title is not None:
        t.title = body.title
    if "amount" in fields:
        t.amount = parse_amount(body.amount) if body.amount not in (None, "") else None
    if "active_until" in fields:
        t.active_until = parse_date(body.active_until, "действует до")
    if "wallet_id" in fields:
        own_wallets(db, user_id, [body.wallet_id])
        t.wallet_id = body.wallet_id
    if "destination_wallet_id" in fields:
        own_wallets(db, user_id, [body.destination_wallet_id])
        t.destination_wallet_id = body.destination_wallet_id
    if "category_id" in fields:
        own_fin_category(db, user_id, body.category_id)
        t.category_id = body.category_id
    if "from_goal_id" in fields:
        t.from_goal_id = body.from_goal_id
    if "to_goal_id" in fields:
        t.to_goal_id = body.to_goal_id
    if changes is not None:
        for old_row in db.query(OperationTemplateAmount).filter(
            OperationTemplateAmount.template_id == t.template_id,
            OperationTemplateAmount.account_id == user_id,
        ).all():
            db.delete(old_row)
        db.flush()
        for day, amount in changes:
            db.add(OperationTemplateAmount(
                account_id=user_id, template_id=t.template_id, effective_from=day, amount=amount,
            ))
    db.commit()
    return {"ok": True}


@router.post("/planned-ops/{template_id}/archive")
def archive_planned_op(template_id: int, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    t = _get_template_or_404(template_id, user_id, db)
    t.is_archived = True
    db.commit()
    return {"ok": True}


@router.post("/planned-ops/{template_id}/restore")
def restore_planned_op(template_id: int, request: Request, db: Session = Depends(get_db)):
    user_id = get_user_id(request, db)
    t = _get_template_or_404(template_id, user_id, db)
    t.is_archived = False
    db.commit()
    return {"ok": True}
