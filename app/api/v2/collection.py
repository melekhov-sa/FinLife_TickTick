"""GET/POST/PATCH/DELETE /api/v2/collection — collectibles tracker."""
from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict

from app.infrastructure.db.session import get_db
from app.infrastructure.db.models import (
    CollectionCategory, CollectionItem, CollectionPriceHistory,
    PokemonCard, WalletBalance,
)
from app.api.v2.deps import get_user_id
from app.utils.clock import now_utc, today_local

router = APIRouter(prefix="/collection", tags=["collection"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class CategoryOut(BaseModel):
    id: int
    name: str
    emoji: Optional[str]
    tracking_type: str
    sort_order: int
    item_count: int
    total_value: int

    model_config = ConfigDict(from_attributes=True)


class CategoryCreate(BaseModel):
    name: str
    emoji: Optional[str] = None
    tracking_type: str = "name"   # serial | name | pokemon
    sort_order: int = 0


class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    emoji: Optional[str] = None
    sort_order: Optional[int] = None


class ItemOut(BaseModel):
    id: int
    category_id: int
    name: Optional[str]
    serial_number: Optional[str]
    denomination: Optional[str]
    country: Optional[str]
    issue_year: Optional[int]
    series: Optional[str]
    pokemon_card_id: Optional[str]
    pokemon_set_name: Optional[str]
    pokemon_card_number: Optional[str]
    pokemon_rarity: Optional[str]
    pokemon_image_url: Optional[str]
    acquisition_date: Optional[date]
    acquisition_price: int
    current_value: int
    roi_pct: Optional[float]
    comment: Optional[str]
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


class ItemCreate(BaseModel):
    category_id: int
    name: Optional[str] = None
    serial_number: Optional[str] = None
    denomination: Optional[str] = None
    country: Optional[str] = None
    issue_year: Optional[int] = None
    series: Optional[str] = None
    pokemon_card_id: Optional[str] = None
    pokemon_set_name: Optional[str] = None
    pokemon_card_number: Optional[str] = None
    pokemon_rarity: Optional[str] = None
    pokemon_image_url: Optional[str] = None
    acquisition_date: Optional[date] = None
    acquisition_price: int = 0
    current_value: int = 0
    comment: Optional[str] = None
    sort_order: int = 0


class ItemUpdate(BaseModel):
    name: Optional[str] = None
    serial_number: Optional[str] = None
    denomination: Optional[str] = None
    country: Optional[str] = None
    issue_year: Optional[int] = None
    series: Optional[str] = None
    pokemon_card_id: Optional[str] = None
    pokemon_set_name: Optional[str] = None
    pokemon_card_number: Optional[str] = None
    pokemon_rarity: Optional[str] = None
    pokemon_image_url: Optional[str] = None
    acquisition_date: Optional[date] = None
    acquisition_price: Optional[int] = None
    current_value: Optional[int] = None
    comment: Optional[str] = None
    sort_order: Optional[int] = None


class PriceHistoryOut(BaseModel):
    id: int
    valued_at: date
    value: int
    note: Optional[str]


class ActualizeItem(BaseModel):
    item_id: int
    new_value: int
    note: Optional[str] = None


class ActualizeRequest(BaseModel):
    items: list[ActualizeItem]
    valued_at: Optional[date] = None


class PokemonCardOut(BaseModel):
    id: str
    name: str
    set_id: str
    set_name: str
    number: str
    rarity: Optional[str]
    supertype: Optional[str]
    image_url_small: Optional[str]
    image_url_large: Optional[str]

    model_config = ConfigDict(from_attributes=True)


class CheckMatch(BaseModel):
    """Уже имеющийся предмет, похожий на искомый."""
    item_id: int
    title: str
    subtitle: Optional[str]
    category_id: int
    category_name: str
    image_url: Optional[str] = None


class CheckCard(BaseModel):
    """Карта из каталога: есть ли она уже в коллекции."""
    card_id: str
    name: str
    set_name: str
    number: str
    rarity: Optional[str]
    image_url_small: Optional[str]
    owned_count: int


class CheckResult(BaseModel):
    query: str
    matches: list[CheckMatch]
    cards: list[CheckCard]


class CollectionSummary(BaseModel):
    total_acquisition: int
    total_current_value: int
    total_roi_pct: Optional[float]
    item_count: int
    wallet_id: Optional[int]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _roi(acquisition: int, current: int) -> Optional[float]:
    if acquisition == 0:
        return None
    return round((current - acquisition) / acquisition * 100, 1)


def _item_out(item: CollectionItem) -> ItemOut:
    acq = int(item.acquisition_price)
    cur = int(item.current_value)
    return ItemOut(
        id=item.id,
        category_id=item.category_id,
        name=item.name,
        serial_number=item.serial_number,
        denomination=item.denomination,
        country=item.country,
        issue_year=item.issue_year,
        series=item.series,
        pokemon_card_id=item.pokemon_card_id,
        pokemon_set_name=item.pokemon_set_name,
        pokemon_card_number=item.pokemon_card_number,
        pokemon_rarity=item.pokemon_rarity,
        pokemon_image_url=item.pokemon_image_url,
        acquisition_date=item.acquisition_date,
        acquisition_price=acq,
        current_value=cur,
        roi_pct=_roi(acq, cur),
        comment=item.comment,
        sort_order=item.sort_order,
    )


def _sync_wallet_balance(db: Session, account_id: int) -> None:
    """Пересчитать баланс кошелька COLLECTION по сумме current_value предметов."""
    total = db.query(func.coalesce(func.sum(CollectionItem.current_value), 0)).filter(
        CollectionItem.account_id == account_id
    ).scalar() or Decimal("0")

    wallet = db.query(WalletBalance).filter(
        WalletBalance.account_id == account_id,
        WalletBalance.wallet_type == "COLLECTION",
        WalletBalance.is_archived == False,
    ).first()

    if wallet:
        wallet.balance = total
        wallet.updated_at = now_utc()
        db.flush()


# ── Categories ────────────────────────────────────────────────────────────────

@router.get("/categories", response_model=list[CategoryOut])
def list_categories(user_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    cats = db.query(CollectionCategory).filter(
        CollectionCategory.account_id == user_id
    ).order_by(CollectionCategory.sort_order, CollectionCategory.id).all()

    # Число и стоимость предметов — одним запросом на все категории.
    stats = {
        cat_id: (cnt, total)
        for cat_id, cnt, total in db.query(
            CollectionItem.category_id,
            func.count(CollectionItem.id),
            func.coalesce(func.sum(CollectionItem.current_value), 0),
        ).filter(
            CollectionItem.category_id.in_([c.id for c in cats]),
        ).group_by(CollectionItem.category_id).all()
    } if cats else {}

    result = []
    for cat in cats:
        count, total = stats.get(cat.id, (0, 0))
        result.append(CategoryOut(
            id=cat.id, name=cat.name, emoji=cat.emoji,
            tracking_type=cat.tracking_type, sort_order=cat.sort_order,
            item_count=count or 0, total_value=int(total or 0),
        ))
    return result


@router.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(body: CategoryCreate, user_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    cat = CollectionCategory(
        account_id=user_id, name=body.name, emoji=body.emoji,
        tracking_type=body.tracking_type, sort_order=body.sort_order,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return CategoryOut(id=cat.id, name=cat.name, emoji=cat.emoji,
                       tracking_type=cat.tracking_type, sort_order=cat.sort_order,
                       item_count=0, total_value=0)


@router.patch("/categories/{category_id}", response_model=CategoryOut)
def update_category(category_id: int, body: CategoryUpdate,
                    user_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    cat = db.query(CollectionCategory).filter(
        CollectionCategory.id == category_id,
        CollectionCategory.account_id == user_id,
    ).first()
    if not cat:
        raise HTTPException(404)
    if body.name is not None:
        cat.name = body.name
    # Значок можно убрать: форма шлёт пустой как null.
    if "emoji" in body.model_fields_set:
        cat.emoji = body.emoji or None
    if body.sort_order is not None:
        cat.sort_order = body.sort_order
    db.commit()
    count = db.query(func.count(CollectionItem.id)).filter(CollectionItem.category_id == cat.id).scalar() or 0
    total = db.query(func.coalesce(func.sum(CollectionItem.current_value), 0)).filter(CollectionItem.category_id == cat.id).scalar() or 0
    return CategoryOut(id=cat.id, name=cat.name, emoji=cat.emoji,
                       tracking_type=cat.tracking_type, sort_order=cat.sort_order,
                       item_count=count, total_value=int(total))


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(category_id: int, user_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    cat = db.query(CollectionCategory).filter(
        CollectionCategory.id == category_id,
        CollectionCategory.account_id == user_id,
    ).first()
    if not cat:
        raise HTTPException(404)
    db.delete(cat)
    db.commit()
    _sync_wallet_balance(db, user_id)
    db.commit()


# ── Items ─────────────────────────────────────────────────────────────────────

@router.get("/items", response_model=list[ItemOut])
def list_items(category_id: Optional[int] = None, q: Optional[str] = None,
               user_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    query = db.query(CollectionItem).filter(CollectionItem.account_id == user_id)
    if category_id:
        query = query.filter(CollectionItem.category_id == category_id)
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(
            func.lower(CollectionItem.name).like(like) |
            func.lower(CollectionItem.serial_number).like(like) |
            func.lower(CollectionItem.pokemon_card_number).like(like) |
            func.lower(CollectionItem.denomination).like(like) |
            func.lower(CollectionItem.comment).like(like)
        )
    items = query.order_by(CollectionItem.sort_order, CollectionItem.id).all()
    return [_item_out(i) for i in items]


@router.post("/items", response_model=ItemOut, status_code=201)
def create_item(body: ItemCreate, user_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    cat = db.query(CollectionCategory).filter(
        CollectionCategory.id == body.category_id,
        CollectionCategory.account_id == user_id,
    ).first()
    if not cat:
        raise HTTPException(404, "Category not found")

    item = CollectionItem(
        account_id=user_id,
        category_id=body.category_id,
        name=body.name,
        serial_number=body.serial_number,
        denomination=body.denomination,
        country=body.country,
        issue_year=body.issue_year,
        series=body.series,
        pokemon_card_id=body.pokemon_card_id,
        pokemon_set_name=body.pokemon_set_name,
        pokemon_card_number=body.pokemon_card_number,
        pokemon_rarity=body.pokemon_rarity,
        pokemon_image_url=body.pokemon_image_url,
        acquisition_date=body.acquisition_date,
        acquisition_price=Decimal(body.acquisition_price),
        current_value=Decimal(body.current_value),
        comment=body.comment,
        sort_order=body.sort_order,
    )
    db.add(item)
    db.flush()

    # Save initial price to history if non-zero
    if body.current_value > 0:
        db.add(CollectionPriceHistory(
            item_id=item.id, account_id=user_id,
            valued_at=today_local(), value=Decimal(body.current_value),
        ))

    db.commit()
    db.refresh(item)
    _sync_wallet_balance(db, user_id)
    db.commit()
    return _item_out(item)


_ITEM_NULLABLE_FIELDS = frozenset({
    "name", "serial_number", "denomination", "country", "issue_year", "series",
    "pokemon_card_id", "pokemon_set_name", "pokemon_card_number", "pokemon_rarity",
    "pokemon_image_url", "acquisition_date", "comment",
})


@router.patch("/items/{item_id}", response_model=ItemOut)
def update_item(item_id: int, body: ItemUpdate,
                user_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    item = db.query(CollectionItem).filter(
        CollectionItem.id == item_id,
        CollectionItem.account_id == user_id,
    ).first()
    if not item:
        raise HTTPException(404)

    # Поля, которые могут быть пустыми, меняем, если их прислали — в том числе
    # null: так форма очищает комментарий или дату. Не присланные не трогаем.
    for field in _ITEM_NULLABLE_FIELDS & body.model_fields_set:
        setattr(item, field, getattr(body, field))
    # Порядок и суммы в базе NOT NULL: null для них — «не менять».
    if body.sort_order is not None:
        item.sort_order = body.sort_order
    if body.acquisition_price is not None:
        item.acquisition_price = Decimal(body.acquisition_price)
    if body.current_value is not None:
        item.current_value = Decimal(body.current_value)

    db.commit()
    db.refresh(item)
    _sync_wallet_balance(db, user_id)
    db.commit()
    return _item_out(item)


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int, user_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    item = db.query(CollectionItem).filter(
        CollectionItem.id == item_id,
        CollectionItem.account_id == user_id,
    ).first()
    if not item:
        raise HTTPException(404)
    db.delete(item)
    db.commit()
    _sync_wallet_balance(db, user_id)
    db.commit()


# ── Price history ─────────────────────────────────────────────────────────────

@router.get("/items/{item_id}/price-history", response_model=list[PriceHistoryOut])
def get_price_history(item_id: int, user_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    item = db.query(CollectionItem).filter(
        CollectionItem.id == item_id,
        CollectionItem.account_id == user_id,
    ).first()
    if not item:
        raise HTTPException(404)
    rows = db.query(CollectionPriceHistory).filter(
        CollectionPriceHistory.item_id == item_id
    ).order_by(CollectionPriceHistory.valued_at.desc()).all()
    return [PriceHistoryOut(id=r.id, valued_at=r.valued_at, value=int(r.value), note=r.note) for r in rows]


# ── Bulk price actualization ──────────────────────────────────────────────────

@router.post("/actualize-prices", status_code=200)
def actualize_prices(body: ActualizeRequest,
                     user_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    valued_at = body.valued_at or today_local()
    updated = 0

    # Все предметы — одним запросом, чужие сюда не попадут.
    ids = {entry.item_id for entry in body.items}
    items = {
        it.id: it
        for it in db.query(CollectionItem).filter(
            CollectionItem.id.in_(ids),
            CollectionItem.account_id == user_id,
        ).all()
    } if ids else {}

    for entry in body.items:
        item = items.get(entry.item_id)
        if not item:
            continue

        old_val = int(item.current_value)
        new_val = entry.new_value

        if old_val == new_val:
            continue

        item.current_value = Decimal(new_val)
        db.add(CollectionPriceHistory(
            item_id=item.id, account_id=user_id,
            valued_at=valued_at, value=Decimal(new_val), note=entry.note,
        ))
        updated += 1

    db.flush()
    _sync_wallet_balance(db, user_id)
    db.commit()
    return {"updated": updated}


# ── Summary ───────────────────────────────────────────────────────────────────

@router.get("/summary", response_model=CollectionSummary)
def get_summary(user_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    row = db.query(
        func.coalesce(func.sum(CollectionItem.acquisition_price), 0).label("acq"),
        func.coalesce(func.sum(CollectionItem.current_value), 0).label("cur"),
        func.count(CollectionItem.id).label("cnt"),
    ).filter(CollectionItem.account_id == user_id).first()

    acq = int(row.acq)
    cur = int(row.cur)

    wallet = db.query(WalletBalance).filter(
        WalletBalance.account_id == user_id,
        WalletBalance.wallet_type == "COLLECTION",
        WalletBalance.is_archived == False,
    ).first()

    return CollectionSummary(
        total_acquisition=acq,
        total_current_value=cur,
        total_roi_pct=_roi(acq, cur),
        item_count=row.cnt,
        wallet_id=wallet.wallet_id if wallet else None,
    )


# ── Проверка наличия ──────────────────────────────────────────────────────────

def _match_title(item: CollectionItem) -> tuple[str, Optional[str]]:
    """Как назвать предмет в списке совпадений."""
    if item.pokemon_card_id:
        parts = [p for p in (item.pokemon_set_name, item.pokemon_card_number) if p]
        return item.name or item.pokemon_card_id, " · ".join(parts) or None
    if item.denomination or item.serial_number:
        head = " ".join(p for p in (item.denomination, item.country) if p)
        return head or (item.name or "Без названия"), item.serial_number
    return item.name or "Без названия", item.comment


@router.get("/check", response_model=CheckResult)
def check_presence(
    q: str,
    category_id: Optional[int] = None,
    user_id: int = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    """Есть ли уже такое в коллекции.

    Вопрос возникает в магазине, а не дома: «я это уже покупал или
    путаю?». Поэтому ищем по всему, чем предмет может быть опознан —
    названию, серийному номеру, номеру карты, номиналу, — и в придачу
    показываем карты каталога с пометкой, сколько таких уже есть.
    """
    query = q.strip()
    if len(query) < 2:
        return CheckResult(query=query, matches=[], cards=[])

    cats = {
        c.id: c for c in db.query(CollectionCategory).filter(
            CollectionCategory.account_id == user_id,
        ).all()
    }

    items_q = db.query(CollectionItem).filter(CollectionItem.account_id == user_id)
    if category_id:
        items_q = items_q.filter(CollectionItem.category_id == category_id)
    like = f"%{query.lower()}%"
    items = items_q.filter(
        func.lower(CollectionItem.name).like(like) |
        func.lower(CollectionItem.serial_number).like(like) |
        func.lower(CollectionItem.pokemon_card_number).like(like) |
        func.lower(CollectionItem.pokemon_set_name).like(like) |
        func.lower(CollectionItem.denomination).like(like) |
        func.lower(CollectionItem.comment).like(like)
    ).order_by(CollectionItem.sort_order, CollectionItem.id).limit(30).all()

    matches = []
    for it in items:
        title, subtitle = _match_title(it)
        cat = cats.get(it.category_id)
        matches.append(CheckMatch(
            item_id=it.id,
            title=title,
            subtitle=subtitle,
            category_id=it.category_id,
            category_name=cat.name if cat else "—",
            image_url=it.pokemon_image_url,
        ))

    # Карты каталога — только там, где коллекция ведётся по ним. В папке
    # с банкнотами подсказка из покемонов была бы шумом.
    cards: list[CheckCard] = []
    wants_cards = (
        cats.get(category_id).tracking_type == "pokemon"
        if category_id and cats.get(category_id)
        else any(c.tracking_type == "pokemon" for c in cats.values())
    )
    if wants_cards:
        found = db.query(PokemonCard).filter(
            func.lower(PokemonCard.name).like(like)
        ).order_by(PokemonCard.name).limit(20).all()
        if found:
            owned_rows = db.query(
                CollectionItem.pokemon_card_id, func.count(CollectionItem.id),
            ).filter(
                CollectionItem.account_id == user_id,
                CollectionItem.pokemon_card_id.in_([c.id for c in found]),
            ).group_by(CollectionItem.pokemon_card_id).all()
            owned = {cid: n for cid, n in owned_rows}
            cards = [
                CheckCard(
                    card_id=c.id, name=c.name, set_name=c.set_name,
                    number=c.number, rarity=c.rarity,
                    image_url_small=c.image_url_small,
                    owned_count=owned.get(c.id, 0),
                )
                for c in found
            ]

    return CheckResult(query=query, matches=matches, cards=cards)


# ── Pokemon card search ───────────────────────────────────────────────────────

@router.get("/pokemon-cards/search", response_model=list[PokemonCardOut])
def search_pokemon_cards(q: str, limit: int = 20,
                         user_id: int = Depends(get_user_id), db: Session = Depends(get_db)):
    if len(q) < 2:
        return []
    like = f"%{q.lower()}%"
    cards = db.query(PokemonCard).filter(
        func.lower(PokemonCard.name).like(like)
    ).order_by(PokemonCard.name).limit(limit).all()
    return cards
