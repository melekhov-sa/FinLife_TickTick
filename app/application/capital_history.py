"""История чистого капитала по дням.

Чистый капитал — тот же «Фин. результат», что на дашборде
(DashboardService.get_fin_state_summary): рублёвые кошельки (обычные,
накопительные, кредитные со знаком минус), оценка коллекции, «мне должны»
минус «я должен».

Снимков капитала по дням в базе нет, поэтому прошлое восстанавливается
от сегодняшней цифры назад:

    капитал(день) = сейчас − всё, что изменило капитал после конца этого дня

Что меняет капитал:
  • операции по тем же кошелькам, что входят в сегодняшнюю цифру
    (перевод между двумя такими кошельками капитал не меняет — плюс и минус
    сокращаются);
  • долги: открытие, платежи, закрытие — по их датам;
  • коллекция: предмет входит с даты покупки (если она не указана — с даты,
    когда его завели) по сегодняшней оценке.

Так история сходится с дашбордом день в день: значение на сегодня — ровно
сегодняшний «Фин. результат», а не отдельный расчёт, который мог бы
разойтись с ним на копейки.

Всё считается тремя-четырьмя запросами независимо от числа дней.
"""
from __future__ import annotations

from bisect import bisect_left
from collections.abc import Iterable
from datetime import date, timedelta
from itertools import accumulate
from decimal import Decimal

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.infrastructure.db.models import (
    CollectionItem,
    DebtModel,
    DebtPaymentModel,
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
    """Чистый долг (мне должны − я должен) на начало любого дня.

    Спрашивают его для ~90 дней подряд (цель капитала), поэтому всё, что не
    зависит от дня, готовится один раз: день закрытия, накопленные суммы
    платежей по датам. Раньше на каждый день заново складывались все платежи
    каждого долга и пересчитывался день закрытия — на десятках долгов это
    были секунды на сервере.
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

        # (открыт, день закрытия, сумма, знак, даты платежей, накопленные суммы)
        self._items: list[tuple[date, date | None, Decimal, int, list[date], list[Decimal]]] = []
        for d in debts:
            pays = sorted(payments.get(d.debt_id, ()), key=lambda p: p.paid_date)
            self._items.append((
                d.opened_date,
                # Закрытый (прощённый) долг после закрытия не считается
                local_date_of(d.closed_at) if d.closed_at is not None else None,
                Decimal(str(d.amount)),
                1 if d.direction == "LENT" else -1,
                [p.paid_date for p in pays],
                list(accumulate((Decimal(str(p.amount)) for p in pays), initial=ZERO)),
            ))

    def net_before(self, day: date) -> Decimal:
        """Мне должны − я должен на начало дня `day` (всё, что было до него)."""
        net = ZERO
        for opened, closed, amount, sign, pay_dates, paid_upto in self._items:
            if opened >= day:
                continue
            if closed is not None and closed < day:
                continue
            # Платежи строго до дня: их число — позиция дня среди дат.
            remaining = amount - paid_upto[bisect_left(pay_dates, day)]
            if remaining <= 0:
                continue
            net += remaining * sign
        return net


class _Collection:
    """Оценка коллекции на начало любого дня."""

    def __init__(self, db: Session, account_id: int):
        value = func.coalesce(
            func.nullif(CollectionItem.current_value, 0),
            CollectionItem.acquisition_price,
        )
        self.items: list[tuple[date, Decimal]] = []
        for acquired, created, val in db.query(
            CollectionItem.acquisition_date, CollectionItem.created_at, value,
        ).filter(CollectionItem.account_id == account_id).all():
            since = acquired or (local_date_of(created) if created else date.min)
            self.items.append((since, Decimal(str(val or 0))))
        self.total = sum((v for _, v in self.items), ZERO)

    def before(self, day: date) -> Decimal:
        return sum((v for since, v in self.items if since < day), ZERO)


def capital_on_days(
    db: Session, account_id: int, days: Iterable[date], today: date | None = None,
) -> dict[date, Decimal]:
    """Капитал на конец каждого из дней. Будущие дни пропускаются.

    Значение на сегодня — текущий «Фин. результат».
    """
    today = today or today_local()
    wanted = sorted({d for d in days if d <= today})
    if not wanted:
        return {}

    now = current_capital(db, account_id, today)
    result: dict[date, Decimal] = {}
    if wanted[-1] == today:
        result[today] = now
    past = [d for d in wanted if d < today]
    if not past:
        return result

    # Кошельки — те же, что в сегодняшней цифре дашборда.
    wallet_ids = {
        w.wallet_id for w in db.query(WalletBalance).filter(
            WalletBalance.account_id == account_id,
            WalletBalance.is_archived == False,  # noqa: E712
            WalletBalance.currency == "RUB",
            WalletBalance.wallet_type != "COLLECTION",
        ).all()
    }
    ops: list[TransactionFeed] = []
    if wallet_ids:
        ops = (
            db.query(TransactionFeed)
            .filter(
                TransactionFeed.account_id == account_id,
                or_(
                    TransactionFeed.wallet_id.in_(wallet_ids),
                    TransactionFeed.from_wallet_id.in_(wallet_ids),
                    TransactionFeed.to_wallet_id.in_(wallet_ids),
                ),
                TransactionFeed.occurred_at >= local_midnight(past[0] + timedelta(days=1)),
            )
            .order_by(TransactionFeed.occurred_at.desc())
            .all()
        )

    debts = _Debts(db, account_id)
    collection = _Collection(db, account_id)
    tomorrow = today + timedelta(days=1)
    debts_now = debts.net_before(tomorrow)
    collection_now = collection.total

    # Идём от сегодня в прошлое и копим всё, что случилось после конца дня.
    wallets_after = ZERO
    i = 0
    for day in reversed(past):
        boundary = local_midnight(day + timedelta(days=1))
        while i < len(ops) and as_utc(ops[i].occurred_at) >= boundary:
            wallets_after += _wallet_delta(ops[i], wallet_ids)
            i += 1
        next_day = day + timedelta(days=1)
        result[day] = (
            now
            - wallets_after
            - (debts_now - debts.net_before(next_day))
            - (collection_now - collection.before(next_day))
        )
    return result




def credit_debt_on_days(
    db: Session, account_id: int, days: Iterable[date], today: date | None = None,
) -> dict[date, Decimal]:
    """Долг по кредитным кошелькам на конец каждого из дней (≥ 0, рубли).

    Только кошельки типа CREDIT; «Я должен» из Долгов сюда не входит.
    Баланс кредитного кошелька отрицательный — долг это минус баланс; переплата
    (баланс выше нуля) долг не уменьшает, поэтому считается по кошельку.

    Кроме действующих берутся архивные кошельки с нулевым остатком: так
    выплаченный и убранный в архив кредит остаётся в истории (на 1 января
    долг по нему был), а сегодня даёт ноль. Архивный кошелёк с остатком не
    берётся — на главной его тоже нет.

    Прошлое — от сегодняшних балансов назад по операциям, как у капитала.
    Будущие дни пропускаются.
    """
    today = today or today_local()
    wanted = sorted({d for d in days if d <= today})
    if not wanted:
        return {}

    wallets = [
        w for w in db.query(WalletBalance).filter(
            WalletBalance.account_id == account_id,
            WalletBalance.currency == "RUB",
            WalletBalance.wallet_type == "CREDIT",
        ).all()
        if not w.is_archived or Decimal(str(w.balance)) == ZERO
    ]
    if not wallets:
        return dict.fromkeys(wanted, ZERO)

    ids = {w.wallet_id for w in wallets}
    balance = {w.wallet_id: Decimal(str(w.balance)) for w in wallets}
    ops: list[TransactionFeed] = []
    if wanted[0] < today:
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

    def debt() -> Decimal:
        return sum((-b for b in balance.values() if b < 0), ZERO)

    result: dict[date, Decimal] = {}
    if wanted[-1] == today:
        result[today] = debt()
    # Идём от сегодня в прошлое и откатываем операции после конца дня.
    i = 0
    for day in reversed([d for d in wanted if d < today]):
        boundary = local_midnight(day + timedelta(days=1))
        while i < len(ops) and as_utc(ops[i].occurred_at) >= boundary:
            op = ops[i]
            for wid in {op.wallet_id, op.from_wallet_id, op.to_wallet_id} & ids:
                balance[wid] -= _wallet_delta(op, {wid})
            i += 1
        result[day] = debt()
    return result
