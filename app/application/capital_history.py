"""История чистого капитала и его состава по дням.

Чистый капитал — тот же «Фин. результат», что на дашборде
(DashboardService.get_fin_state_summary): рублёвые кошельки (обычные,
накопительные; кредитки — долг по каждой карте в пассивах, переплата в
активах), оценка коллекции, «мне должны» минус «я должен».

Снимков по дням в базе нет, поэтому прошлое восстанавливается:

  • кошельки — от сегодняшних остатков назад по операциям, каждый отдельно.
    В прошлом считаются и архивные кошельки — до дня, когда их убрали в
    архив: раньше деньги, лежавшие на таком кошельке, выпадали из прошлого
    капитала. С дня архивации кошелёк не считается, как и на главной;
  • долги — по датам открытия, платежей и закрытия;
  • коллекция — предмет входит с даты покупки (если её нет — с даты, когда
    его завели); стоит последнюю оценку из истории не позже дня, до первой
    оценки — цену покупки.

Сегодня — ровно цифры дашборда. Если оценку коллекции поменяли без записи в
историю (правкой предмета), прошлое этого не знает, и разница видна как
изменение сегодняшнего дня.

Начало учёта — день самой ранней операции или создания первого кошелька
(accounting_start): Статистика раньше него капитал не показывает. Здесь дни
до него не отбрасываются — карточка цели капитала спрашивает любые дни.

Всё считается несколькими запросами независимо от числа дней.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from itertools import accumulate

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.infrastructure.db.models import (
    CollectionItem,
    CollectionPriceHistory,
    DebtModel,
    DebtPaymentModel,
    EventLog,
    TransactionFeed,
    WalletBalance,
)
from app.utils.clock import as_utc, local_date_of, local_midnight, today_local

ZERO = Decimal("0")


def current_capital(db: Session, account_id: int, today: date | None = None) -> Decimal:
    """Сегодняшний «Фин. результат» — ровно цифра дашборда."""
    from app.application.dashboard import DashboardService

    state = DashboardService(db).get_fin_state_summary(account_id, today or today_local())
    return Decimal(str(state["financial_result"]))


def accounting_start(db: Session, account_id: int) -> date | None:
    """Начало учёта: день самой ранней операции или создания первого кошелька."""
    first_op = (
        db.query(func.min(TransactionFeed.occurred_at))
        .filter(TransactionFeed.account_id == account_id)
        .scalar()
    )
    first_wallet = (
        db.query(func.min(WalletBalance.created_at))
        .filter(WalletBalance.account_id == account_id)
        .scalar()
    )
    days = [local_date_of(as_utc(x)) for x in (first_op, first_wallet) if x is not None]
    return min(days) if days else None


def _wallet_delta(op: TransactionFeed, wallet_ids: set[int]) -> Decimal:
    """На сколько операция изменила сумму кошельков из набора."""
    amt = Decimal(str(op.amount))
    if op.operation_type == "INCOME":
        return amt if op.wallet_id in wallet_ids else ZERO
    if op.operation_type == "EXPENSE":
        return -amt if op.wallet_id in wallet_ids else ZERO
    if op.operation_type == "TRANSFER":
        d = ZERO
        if op.to_wallet_id in wallet_ids:
            d += amt
        if op.from_wallet_id in wallet_ids:
            d -= amt
        return d
    return ZERO


class _Debts:
    """Долги людям и от людей на начало любого дня.

    Спрашивают их для ~90 дней подряд (цель капитала), поэтому всё, что не
    зависит от дня, готовится один раз: день закрытия, накопленные суммы
    платежей по датам.
    """

    def __init__(self, db: Session, account_id: int):
        debts = (
            db.query(DebtModel)
            .filter(DebtModel.account_id == account_id, DebtModel.currency == "RUB")
            .all()
        )
        payments: dict[int, list[DebtPaymentModel]] = {}
        if debts:
            for pay in db.query(DebtPaymentModel).filter(
                DebtPaymentModel.account_id == account_id,
                DebtPaymentModel.debt_id.in_([d.debt_id for d in debts]),
            ).all():
                payments.setdefault(pay.debt_id, []).append(pay)

        # (id, открыт, день закрытия, сумма, знак, даты платежей, накопленные суммы)
        self._items: list[tuple[int, date, date | None, Decimal, int, list[date], list[Decimal]]] = []
        for d in debts:
            pays = sorted(payments.get(d.debt_id, ()), key=lambda p: p.paid_date)
            self._items.append((
                d.debt_id,
                d.opened_date,
                # Закрытый (прощённый) долг после закрытия не считается
                local_date_of(d.closed_at) if d.closed_at is not None else None,
                Decimal(str(d.amount)),
                1 if d.direction == "LENT" else -1,
                [p.paid_date for p in pays],
                list(accumulate((Decimal(str(p.amount)) for p in pays), initial=ZERO)),
            ))

    def open_before(self, day: date) -> list[tuple[int, int, Decimal]]:
        """(id долга, знак, остаток) по долгам, открытым на начало дня `day`."""
        out = []
        for debt_id, opened, closed, amount, sign, pay_dates, paid_upto in self._items:
            if opened >= day:
                continue
            if closed is not None and closed < day:
                continue
            # Платежи строго до дня: их число — позиция дня среди дат.
            remaining = amount - paid_upto[bisect_left(pay_dates, day)]
            if remaining > 0:
                out.append((debt_id, sign, remaining))
        return out

    def split_before(self, day: date) -> tuple[Decimal, Decimal]:
        """(мне должны, я должен) на начало дня `day`."""
        lent = borrowed = ZERO
        for _, sign, remaining in self.open_before(day):
            if sign > 0:
                lent += remaining
            else:
                borrowed += remaining
        return lent, borrowed

    def net_before(self, day: date) -> Decimal:
        """Мне должны − я должен на начало дня `day` (всё, что было до него)."""
        lent, borrowed = self.split_before(day)
        return lent - borrowed


class _Collection:
    """Оценка коллекции на конец любого дня — по истории оценок."""

    def __init__(self, db: Session, account_id: int):
        history: dict[int, list[tuple[date, Decimal]]] = {}
        for item_id, valued_at, value in db.query(
            CollectionPriceHistory.item_id,
            CollectionPriceHistory.valued_at,
            CollectionPriceHistory.value,
        ).filter(CollectionPriceHistory.account_id == account_id).all():
            history.setdefault(item_id, []).append((valued_at, Decimal(str(value or 0))))

        # (id, с какого дня, цена покупки, сегодняшняя оценка, даты оценок, оценки)
        self.items: list[tuple[int, date, Decimal, Decimal, list[date], list[Decimal]]] = []
        self.names: dict[int, str] = {}
        for item_id, name, acquired, created, price, current in db.query(
            CollectionItem.id, CollectionItem.name, CollectionItem.acquisition_date,
            CollectionItem.created_at, CollectionItem.acquisition_price,
            CollectionItem.current_value,
        ).filter(CollectionItem.account_id == account_id).all():
            since = acquired or (local_date_of(created) if created else date.min)
            marks = sorted(history.get(item_id, ()), key=lambda x: x[0])
            self.items.append((
                item_id, since, Decimal(str(price or 0)), Decimal(str(current or 0)),
                [d for d, _ in marks], [v for _, v in marks],
            ))
            self.names[item_id] = name or ""

    def item_values_now(self) -> dict[int, Decimal]:
        """Сегодняшняя стоимость предметов — как на дашборде: оценка, а без
        неё цена покупки."""
        return {
            item_id: (current if current > 0 else price)
            for item_id, _, price, current, _, _ in self.items
        }

    def item_values_on(self, day: date) -> dict[int, Decimal]:
        """Стоимость каждого предмета на конец прошлого дня `day`."""
        out: dict[int, Decimal] = {}
        for item_id, since, price, current, dates, values in self.items:
            if since > day:
                continue
            k = bisect_right(dates, day)
            value = values[k - 1] if k else ZERO
            if value <= 0:
                # До первой оценки — цена покупки; нет и её — сегодняшняя оценка.
                value = price if price > 0 else current
            out[item_id] = value
        return out


def _archive_days(db: Session, account_id: int, archived_ids: set[int]) -> dict[int, date]:
    """День последней архивации каждого из архивных кошельков."""
    if not archived_ids:
        return {}
    out: dict[int, date] = {}
    for occurred_at, payload in db.query(EventLog.occurred_at, EventLog.payload_json).filter(
        EventLog.account_id == account_id,
        EventLog.event_type == "wallet_archived",
    ).order_by(EventLog.occurred_at, EventLog.id).all():
        wid = (payload or {}).get("wallet_id")
        if wid in archived_ids:
            out[wid] = local_date_of(as_utc(occurred_at))
    return out


@dataclass
class CapitalParts:
    """Состав капитала на конец дня (рубли)."""

    regular: Decimal = ZERO
    savings: Decimal = ZERO
    credit_debt: Decimal = ZERO       # сумма минусов по кредиткам, ≥ 0
    credit_overpay: Decimal = ZERO    # сумма плюсов по кредиткам, ≥ 0
    collection: Decimal = ZERO
    lent: Decimal = ZERO              # мне должны
    borrowed: Decimal = ZERO          # я должен
    # Остатки кошельков, которые в этот день входят в капитал.
    wallets: dict[int, Decimal] = field(default_factory=dict)
    # Остатки долгов: id → (знак, остаток); стоимость предметов коллекции.
    debts: dict[int, tuple[int, Decimal]] = field(default_factory=dict)
    items: dict[int, Decimal] = field(default_factory=dict)

    @property
    def assets(self) -> Decimal:
        return self.regular + self.savings + self.credit_overpay + self.collection + self.lent

    @property
    def liabilities(self) -> Decimal:
        return self.credit_debt + self.borrowed

    @property
    def net(self) -> Decimal:
        return self.assets - self.liabilities


@dataclass
class WalletInfo:
    wallet_id: int
    title: str
    wallet_type: str
    is_archived: bool


def capital_parts_on_days(
    db: Session, account_id: int, days: Iterable[date], today: date | None = None,
) -> tuple[dict[date, CapitalParts], dict[int, WalletInfo], dict[int, str]]:
    """Состав капитала на конец каждого из дней. Будущие дни пропускаются.

    Возвращает (день → состав, кошельки, названия предметов коллекции).
    На сегодня суммы — ровно цифры дашборда.
    """
    today = today or today_local()
    wanted = sorted({d for d in days if d <= today})

    wallets = db.query(WalletBalance).filter(
        WalletBalance.account_id == account_id,
        WalletBalance.currency == "RUB",
        WalletBalance.wallet_type != "COLLECTION",
    ).all()
    info = {
        w.wallet_id: WalletInfo(w.wallet_id, w.title, w.wallet_type, bool(w.is_archived))
        for w in wallets
    }
    if not wanted:
        return {}, info, {}

    balance = {w.wallet_id: Decimal(str(w.balance)) for w in wallets}
    archived_on = _archive_days(db, account_id, {w.wallet_id for w in wallets if w.is_archived})
    ids = set(balance)

    ops: list[TransactionFeed] = []
    if ids and wanted[0] < today:
        ops = (
            db.query(TransactionFeed)
            .filter(
                TransactionFeed.account_id == account_id,
                or_(
                    TransactionFeed.wallet_id.in_(ids),
                    TransactionFeed.from_wallet_id.in_(ids),
                    TransactionFeed.to_wallet_id.in_(ids),
                ),
                TransactionFeed.occurred_at >= local_midnight(wanted[0] + timedelta(days=1)),
            )
            .order_by(TransactionFeed.occurred_at.desc())
            .all()
        )

    debts = _Debts(db, account_id)
    collection = _Collection(db, account_id)

    def counted(wid: int, day: date) -> bool:
        if not info[wid].is_archived:
            return True
        # Архивный — до дня архивации. Если события архивации нет (кошелёк
        # заведён в обход журнала), считаем его во всём прошлом, но не сегодня.
        return day < archived_on.get(wid, today)

    def parts_for(day: date) -> CapitalParts:
        p = CapitalParts()
        for wid, b in balance.items():
            if not counted(wid, day):
                continue
            p.wallets[wid] = b
            kind = info[wid].wallet_type
            if kind == "CREDIT":
                if b < 0:
                    p.credit_debt -= b
                else:
                    p.credit_overpay += b
            elif kind == "SAVINGS":
                p.savings += b
            else:
                p.regular += b
        for debt_id, sign, remaining in debts.open_before(day + timedelta(days=1)):
            p.debts[debt_id] = (sign, remaining)
            if sign > 0:
                p.lent += remaining
            else:
                p.borrowed += remaining
        p.items = collection.item_values_now() if day == today else collection.item_values_on(day)
        p.collection = sum(p.items.values(), ZERO)
        return p

    result: dict[date, CapitalParts] = {}
    if wanted[-1] == today:
        result[today] = parts_for(today)

    # Идём от сегодня в прошлое и откатываем операции после конца дня.
    i = 0
    for day in reversed([d for d in wanted if d < today]):
        boundary = local_midnight(day + timedelta(days=1))
        while i < len(ops) and as_utc(ops[i].occurred_at) >= boundary:
            op = ops[i]
            for wid in {op.wallet_id, op.from_wallet_id, op.to_wallet_id} & ids:
                balance[wid] -= _wallet_delta(op, {wid})
            i += 1
        result[day] = parts_for(day)
    return result, info, collection.names


def capital_on_days(
    db: Session, account_id: int, days: Iterable[date], today: date | None = None,
) -> dict[date, Decimal]:
    """Капитал на конец каждого из дней. Будущие дни пропускаются.

    Значение на сегодня — текущий «Фин. результат».
    """
    today = today or today_local()
    parts, _, _ = capital_parts_on_days(db, account_id, days, today)
    out = {d: p.net for d, p in parts.items()}
    if today in out:
        out[today] = current_capital(db, account_id, today)
    return out


def credit_debt_on_days(
    db: Session, account_id: int, days: Iterable[date], today: date | None = None,
) -> dict[date, Decimal]:
    """Долг по кредитным кошелькам на конец каждого из дней (≥ 0, рубли).

    Только кошельки типа CREDIT; «Я должен» из Долгов сюда не входит.
    Долг — сумма минусов по картам: переплата по одной карте долг по другой
    не гасит. Архивные кошельки — до дня архивации, как у капитала: так
    выплаченный и убранный в архив кредит остаётся в истории.
    Будущие дни пропускаются.
    """
    parts, _, _ = capital_parts_on_days(db, account_id, days, today)
    return {d: p.credit_debt for d, p in parts.items()}
