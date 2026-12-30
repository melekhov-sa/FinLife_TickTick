"""Капитал, его состав и кредитный долг — для вкладки «Деньги».

Прошлое восстанавливает app/application/capital_history.py (архивные
кошельки — до дня архивации, коллекция — по истории оценок). Здесь — что
показывать за период:

  • капитал и кредитный долг на конец периода и изменение за период;
  • состав капитала на конец периода (Д-04);
  • кредитный долг по картам (Д-05).

Раньше начала учёта (первая операция или первый кошелёк, решение В-5)
значений нет: None, а не ноль — придумывать прошлое нельзя.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.application.capital_history import (
    CapitalParts,
    WalletInfo,
    accounting_start,
    capital_parts_on_days,
    current_capital,
)
from app.application.stats.period import Period, pct_change

ZERO = Decimal("0")

ASSETS = (
    ("regular", "Обычные кошельки"),
    ("savings", "Накопительные кошельки"),
    ("collection", "Коллекция"),
    ("lent", "Мне должны"),
    ("credit_overpay", "Переплата по кредиткам"),
)
LIABILITIES = (
    ("credit", "Кредитные карты"),
    ("borrowed", "Я должен"),
)


@dataclass
class CapitalHistory:
    parts: dict[date, CapitalParts]
    net: dict[date, Decimal]
    wallets: dict[int, WalletInfo]
    item_names: dict[int, str]
    start: date | None          # начало учёта

    def known(self, day: date) -> bool:
        """Есть ли значение на конец дня: не раньше начала учёта и не в будущем."""
        return self.start is not None and day >= self.start and day in self.parts


def capital_points(period: Period) -> list[date]:
    """Точки графика: дни (неделя, месяц) или концы недель и месяцев."""
    if period.kind in ("week", "month"):
        return period.days()
    return [min(b, period.to) for _, b, _ in period.buckets(upto=period.to)]


def load_capital(
    db: Session, account_id: int, period: Period, extra_days: list[date],
) -> CapitalHistory:
    """Состав капитала на все нужные дни — одним проходом истории."""
    before = period.start - timedelta(days=1)
    days = {before, period.to, *capital_points(period), *extra_days}
    parts, wallets, names = capital_parts_on_days(db, account_id, days, period.today)
    net = {d: p.net for d, p in parts.items()}
    if period.today in net:
        # Сегодня — ровно «Фин. результат» главной.
        net[period.today] = current_capital(db, account_id, period.today)
    return CapitalHistory(parts, net, wallets, names, accounting_start(db, account_id))


def _f(x: Decimal | None) -> float | None:
    return float(x) if x is not None else None


def capital_block(h: CapitalHistory, period: Period) -> dict:
    before = period.start - timedelta(days=1)
    start = h.net[before] if h.known(before) else None
    end = h.net[period.to] if h.known(period.to) else None
    return {
        "start": _f(start),
        "end": _f(end),
        "change": _f(end - start) if start is not None and end is not None else None,
        "points": [
            {"date": d, "value": float(h.net[d])}
            for d in capital_points(period) if h.known(d)
        ],
    }


def _card_debt(p: CapitalParts | None, wallet_id: int) -> Decimal:
    if p is None:
        return ZERO
    b = p.wallets.get(wallet_id)
    return -b if b is not None and b < 0 else ZERO


def credit_block(h: CapitalHistory, period: Period) -> dict | None:
    """Кредитный долг: начало, конец, изменение, по картам. Нет учёта — None.

    Долга нет — нули, виджет не прячется (Д-05).
    """
    if not h.known(period.to):
        return None
    before = period.start - timedelta(days=1)
    points = [d for d in capital_points(period) if h.known(d)]
    has_start = h.known(before)
    days = ([before] if has_start else []) + points
    cards = sorted(
        (w for w in h.wallets.values() if w.wallet_type == "CREDIT"),
        key=lambda w: (w.is_archived, w.title),
    )
    shown = [w for w in cards if any(_card_debt(h.parts.get(d), w.wallet_id) > 0 for d in days)]

    start = h.parts[before].credit_debt if has_start else None
    end = h.parts[period.to].credit_debt
    return {
        "start": _f(start),
        "end": float(end),
        "change": _f(end - start) if start is not None else None,
        "change_pct": pct_change(float(end), float(start)) if start is not None else None,
        "wallets": [
            {
                "wallet_id": w.wallet_id,
                "title": w.title,
                "is_archived": w.is_archived,
                "start": _f(_card_debt(h.parts.get(before), w.wallet_id)) if has_start else None,
                "end": float(_card_debt(h.parts[period.to], w.wallet_id)),
            }
            for w in shown
        ],
        "points": [
            {
                "date": d,
                "total": float(h.parts[d].credit_debt),
                "values": [float(_card_debt(h.parts[d], w.wallet_id)) for w in shown],
            }
            for d in points
        ],
    }


def structure_block(h: CapitalHistory, period: Period) -> dict | None:
    """Состав капитала на конец периода (Д-04). Нет учёта — None."""
    if not h.known(period.to):
        return None
    p = h.parts[period.to]
    amounts = {
        "regular": p.regular, "savings": p.savings, "collection": p.collection,
        "lent": p.lent, "credit_overpay": p.credit_overpay,
        "credit": p.credit_debt, "borrowed": p.borrowed,
    }

    def group(spec, total: Decimal) -> list[dict]:
        out = []
        for key, title in spec:
            amount = amounts[key]
            # Переплату по кредиткам показываем, только когда она есть.
            if key == "credit_overpay" and amount <= 0:
                continue
            out.append({
                "key": key,
                "title": title,
                "amount": float(amount),
                "share": round(float(amount / total * 100), 1) if total > 0 else None,
            })
        return out

    return {
        "date": period.to,
        "assets_total": float(p.assets),
        "liabilities_total": float(p.liabilities),
        "net": float(p.net),
        "assets": group(ASSETS, p.assets),
        "liabilities": group(LIABILITIES, p.liabilities),
    }


def structure_items(h: CapitalHistory, period: Period, key: str) -> list[dict]:
    """Из чего состоит строка структуры — для расшифровки."""
    if not h.known(period.to):
        return []
    p = h.parts[period.to]
    rows: list[dict] = []
    if key in ("regular", "savings", "credit", "credit_overpay"):
        for wid, b in p.wallets.items():
            w = h.wallets[wid]
            if key == "regular" and w.wallet_type not in ("CREDIT", "SAVINGS"):
                rows.append({"title": w.title, "amount": float(b), "wallet_id": wid})
            elif key == "savings" and w.wallet_type == "SAVINGS":
                rows.append({"title": w.title, "amount": float(b), "wallet_id": wid})
            elif key == "credit" and w.wallet_type == "CREDIT" and b < 0:
                rows.append({"title": w.title, "amount": float(-b), "wallet_id": wid})
            elif key == "credit_overpay" and w.wallet_type == "CREDIT" and b > 0:
                rows.append({"title": w.title, "amount": float(b), "wallet_id": wid})
    elif key == "collection":
        for item_id, value in p.items.items():
            rows.append({"title": h.item_names.get(item_id) or "Предмет", "amount": float(value)})
    elif key in ("lent", "borrowed"):
        sign = 1 if key == "lent" else -1
        for debt_id, (s, remaining) in p.debts.items():
            if s == sign:
                rows.append({"title": f"Долг #{debt_id}", "amount": float(remaining), "debt_id": debt_id})
    rows.sort(key=lambda r: -abs(r["amount"]))
    return rows
