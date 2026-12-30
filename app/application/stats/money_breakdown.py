"""Расшифровка показателей вкладки «Деньги» (СТ-04, решение В-17).

Нажал на показатель — видишь записи, из которых он сложен. Отбор тот же,
что в расчёте (money.py): итоги — по дню бюджета, дневная аналитика — по
настоящей дате, только рубли. Только просмотр; ссылка `link` — те же
фильтры для раздела «Операции», где запись можно исправить.

Метрики:
  income, expense            — операции периода (плитки);
  category  key=<id>|none    — статья с подстатьями (kind, own — без подстатьи);
  bucket    key=<from>:<to>  — столбик графика (доходы и расходы);
  day       key=<дата>       — расходы дня календаря (настоящая дата);
  no_spend                   — дни без расходов;
  top                        — пять крупнейших расходов;
  op        key=<id>         — одна операция;
  capital                    — состав капитала на конец периода;
  structure key=<группа>     — что входит в строку структуры;
  credit    key=<кошелёк>?   — кредитки на конец периода / операции карты;
  regular   key=fact|done|pending|overdue|skipped|credit — регулярные платежи.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.application.budget_day import BUDGET_DAY
from app.application.stats.money import TOP_N, _Cats
from app.application.stats.money_capital import (
    ASSETS,
    LIABILITIES,
    load_capital,
    structure_block,
    structure_items,
)
from app.application.stats.money_regular import credit_repayments, regular_occurrences
from app.application.stats.period import Period
from app.infrastructure.db.models import (
    DebtModel,
    RegularCategory,
    TransactionFeed,
    WalletBalance,
)
from app.utils.clock import local_date, local_date_of, local_midnight

MAX_ROWS = 300

# «Итог — сумма строк» (по умолчанию). None — итога нет: у операций карты
# вперемешку покупки и погашения, их сумма ничего не значит.
_SUM = object()


class BreakdownError(ValueError):
    """Непонятный запрос расшифровки — 400 с текстом."""


def _day(value: str | None, what: str = "дата") -> date:
    try:
        return date.fromisoformat(value or "")
    except ValueError as e:
        raise BreakdownError(f"Неверная {what}: {value!r}") from e


def _int(value: str | None, what: str) -> int:
    try:
        return int(value or "")
    except ValueError as e:
        raise BreakdownError(f"Неверный {what}: {value!r}") from e


def money_breakdown(
    db: Session, account_id: int, period: Period, metric: str,
    key: str | None = None, kind: str | None = None, own: bool = False,
) -> dict:
    cats = _Cats(db, account_id)
    wallets = {
        w.wallet_id: w.title
        for w in db.query(WalletBalance).filter(WalletBalance.account_id == account_id).all()
    }
    base = (TransactionFeed.account_id == account_id, TransactionFeed.currency == "RUB")
    in_period = (BUDGET_DAY >= period.start, BUDGET_DAY <= period.to)

    def op_rows(ops: list[TransactionFeed]) -> list[dict]:
        out = []
        for op in ops:
            cat = cats.by_id.get(op.category_id) if op.category_id is not None else None
            wallet = wallets.get(op.wallet_id or op.from_wallet_id or 0)
            if op.operation_type == "TRANSFER":
                wallet = f"{wallets.get(op.from_wallet_id or 0, '?')} → {wallets.get(op.to_wallet_id or 0, '?')}"
            out.append({
                "kind": "operation",
                "id": op.transaction_id,
                "date": local_date_of(op.occurred_at),
                "title": op.description or (cat.title if cat else "Без статьи"),
                "subtitle": " · ".join(x for x in ((cat.title if cat else None), wallet) if x) or None,
                "amount": float(op.amount),
                "operation_type": op.operation_type,
            })
        return out

    def ops(*filters) -> list[TransactionFeed]:
        return (
            db.query(TransactionFeed)
            .filter(*base, *filters)
            .order_by(TransactionFeed.occurred_at.desc(), TransactionFeed.transaction_id.desc())
            .all()
        )

    def budget_link(**kw) -> dict:
        return {"date_from": period.start, "date_to": period.to, "budget_dates": True, **kw}

    def result(title: str, rows: list[dict], total=_SUM, link: dict | None = None) -> dict:
        if total is _SUM:
            total = sum(r["amount"] or 0 for r in rows)
        return {
            "title": title,
            "subtitle": period.label,
            "total": round(total, 2) if total is not None else None,
            "count": len(rows),
            "truncated": len(rows) > MAX_ROWS,
            "rows": rows[:MAX_ROWS],
            "link": link,
        }

    # ── Плитки ────────────────────────────────────────────────────────────────
    if metric in ("income", "expense"):
        t = metric.upper()
        rows = op_rows(ops(TransactionFeed.operation_type == t, *in_period))
        return result("Доходы" if t == "INCOME" else "Расходы", rows,
                      link=budget_link(operation_type=t))

    if metric == "category":
        t = kind or "EXPENSE"
        if t not in ("INCOME", "EXPENSE"):
            raise BreakdownError("kind — INCOME или EXPENSE")
        all_ops = ops(TransactionFeed.operation_type == t, *in_period)
        if key in (None, "", "none"):
            picked = [o for o in all_ops if cats.top_id(o.category_id) is None]
            title, cat_id = "Без статьи", None
        else:
            cid = _int(key, "номер статьи")
            if cid not in cats.by_id:
                raise BreakdownError("Статья не найдена")
            if own:
                picked = [o for o in all_ops if o.category_id == cid]
                title = f"{cats.by_id[cid].title}: без подстатьи"
            else:
                picked = [o for o in all_ops if cats.nearest(o.category_id, {cid}) is not None]
                title = cats.by_id[cid].title
            cat_id = cid
        link = budget_link(operation_type=t, category_id=cat_id) if cat_id is not None and not own else None
        return result(title, op_rows(picked), link=link)

    if metric == "bucket":
        a_s, _, b_s = (key or "").partition(":")
        a, b = _day(a_s), _day(b_s)
        if b < a:
            raise BreakdownError("Конец столбика раньше начала")
        types = (kind,) if kind in ("INCOME", "EXPENSE") else ("INCOME", "EXPENSE")
        rows = op_rows(ops(TransactionFeed.operation_type.in_(types), BUDGET_DAY >= a, BUDGET_DAY <= b))
        net = sum((r["amount"] if r["operation_type"] == "INCOME" else -r["amount"]) for r in rows)
        title = f"{a.strftime('%d.%m')} – {b.strftime('%d.%m.%Y')}" if a != b else a.strftime("%d.%m.%Y")
        return result(title, rows, total=net if len(types) == 2 else _SUM, link={
            "date_from": a, "date_to": b, "budget_dates": True,
            "operation_type": types[0] if len(types) == 1 else None,
        })

    # ── Дневная аналитика — по настоящей дате ─────────────────────────────────
    if metric == "day":
        d = _day(key)
        rows = op_rows(ops(
            TransactionFeed.operation_type == "EXPENSE",
            TransactionFeed.occurred_at >= local_midnight(d),
            TransactionFeed.occurred_at < local_midnight(d + timedelta(days=1)),
        ))
        return result(f"Расходы {d.strftime('%d.%m.%Y')}", rows, link={
            "operation_type": "EXPENSE", "date_from": d, "date_to": d, "budget_dates": False,
        })

    if metric == "no_spend":
        complete = [d for d in period.days() if d < period.today]
        spent_days = {
            r[0] if isinstance(r[0], date) else date.fromisoformat(str(r[0])[:10])
            for r in db.query(local_date(TransactionFeed.occurred_at)).filter(
                *base, TransactionFeed.operation_type == "EXPENSE",
                TransactionFeed.occurred_at >= local_midnight(period.start),
                TransactionFeed.occurred_at < local_midnight(period.to + timedelta(days=1)),
            ).distinct().all()
        }
        rows = [
            {"kind": "day", "id": None, "date": d, "title": d.strftime("%d.%m.%Y"),
             "subtitle": None, "amount": None, "operation_type": None}
            for d in complete if d not in spent_days
        ]
        return result("Дни без расходов", rows, total=float(len(rows)))

    if metric == "top":
        top = (
            db.query(TransactionFeed)
            .filter(*base, TransactionFeed.operation_type == "EXPENSE", *in_period)
            .order_by(TransactionFeed.amount.desc(), TransactionFeed.transaction_id.desc())
            .limit(TOP_N)
            .all()
        )
        return result("Крупнейшие расходы", op_rows(top), link=budget_link(operation_type="EXPENSE"))

    if metric == "op":
        tid = _int(key, "номер операции")
        found = ops(TransactionFeed.transaction_id == tid)
        if not found:
            raise BreakdownError("Операция не найдена")
        d = local_date_of(found[0].occurred_at)
        return result("Операция", op_rows(found), link={
            "operation_type": found[0].operation_type, "date_from": d, "date_to": d,
            "budget_dates": False,
        })

    # ── Капитал и кредиты — состояние на конец периода ────────────────────────
    if metric in ("capital", "structure", "credit"):
        cap = load_capital(db, account_id, period, [])
        if metric == "capital":
            st = structure_block(cap, period)
            rows = []
            for group, sign in ((st["assets"] if st else [], 1), (st["liabilities"] if st else [], -1)):
                for item in group:
                    rows.append({"kind": "group", "id": None, "date": period.to, "title": item["title"],
                                 "subtitle": "актив" if sign > 0 else "обязательство",
                                 "amount": item["amount"] * sign, "operation_type": None})
            return result("Чистый капитал", rows, total=st["net"] if st else None)

        if metric == "structure":
            titles = dict(ASSETS + LIABILITIES)
            if key not in titles:
                raise BreakdownError("Неизвестная строка структуры")
            items = structure_items(cap, period, key)
            names = {}
            if key in ("lent", "borrowed"):
                names = {
                    d.debt_id: d.counterparty
                    for d in db.query(DebtModel).filter(DebtModel.account_id == account_id).all()
                }
            rows = []
            for it in items:
                if "wallet_id" in it:
                    kind_, id_ = "wallet", it["wallet_id"]
                elif "debt_id" in it:
                    kind_, id_ = "debt", it["debt_id"]
                    it["title"] = names.get(id_) or it["title"]
                else:
                    kind_, id_ = "item", None
                rows.append({"kind": kind_, "id": id_, "date": period.to, "title": it["title"],
                             "subtitle": None, "amount": it["amount"], "operation_type": None})
            return result(titles[key], rows)

        # credit
        if key in (None, ""):
            rows = [
                {"kind": "wallet", "id": it["wallet_id"], "date": period.to, "title": it["title"],
                 "subtitle": None, "amount": it["amount"], "operation_type": None}
                for it in structure_items(cap, period, "credit")
            ]
            return result("Кредитный долг", rows)
        wid = _int(key, "номер кошелька")
        info = cap.wallets.get(wid)
        if info is None or info.wallet_type != "CREDIT":
            raise BreakdownError("Кредитный кошелёк не найден")
        rows = op_rows(ops(
            or_(TransactionFeed.wallet_id == wid, TransactionFeed.from_wallet_id == wid,
                TransactionFeed.to_wallet_id == wid),
            TransactionFeed.occurred_at >= local_midnight(period.start),
            TransactionFeed.occurred_at < local_midnight(period.to + timedelta(days=1)),
        ))
        return result(info.title, rows, total=None, link={
            "wallet_id": wid, "date_from": period.start, "date_to": period.to, "budget_dates": False,
        })

    # ── Регулярные платежи ────────────────────────────────────────────────────
    if metric == "regular":
        marked = {
            r[0] for r in db.query(RegularCategory.category_id)
            .filter(RegularCategory.account_id == account_id).all()
        }
        ids = sorted(cid for cid in cats.by_id if cats.nearest(cid, marked) is not None)
        if key in (None, "", "fact"):
            picked = [
                o for o in ops(TransactionFeed.operation_type == "EXPENSE", *in_period)
                if cats.nearest(o.category_id, marked) is not None
            ]
            return result("Регулярные платежи", op_rows(picked))
        if key == "credit":
            cap_wallets = load_capital(db, account_id, period, []).wallets
            repay = credit_repayments(db, account_id, cap_wallets, period.start, period.to)
            regular_ids = [w for w, i in cap_wallets.items() if i.wallet_type == "REGULAR"]
            credit_ids = [w for w, i in cap_wallets.items() if i.wallet_type == "CREDIT"]
            rows = op_rows(ops(
                TransactionFeed.operation_type == "TRANSFER",
                TransactionFeed.from_wallet_id.in_(regular_ids or [-1]),
                TransactionFeed.to_wallet_id.in_(credit_ids or [-1]),
                *in_period,
            )) if repay else []
            return result("Погашение кредитов", rows)
        labels = {"done": "Проведено", "pending": "Ожидает", "overdue": "Просрочено",
                  "skipped": "Пропущено"}
        if key not in labels:
            raise BreakdownError("Неизвестный счётчик регулярных платежей")
        rows = []
        for occ in regular_occurrences(db, account_id, period, ids):
            if occ["status"] != key:
                continue
            cat = cats.by_id.get(occ["category_id"])
            note = "без операции" if key == "done" and occ["transaction_id"] is None else None
            rows.append({
                "kind": "payment", "id": occ["id"], "date": occ["date"], "title": occ["title"],
                "subtitle": " · ".join(x for x in ((cat.title if cat else None), note) if x) or None,
                "amount": occ["amount"], "operation_type": "EXPENSE",
            })
        return result(f"Регулярные платежи: {labels[key].lower()}", rows)

    raise BreakdownError(f"Неизвестный показатель: {metric}")
