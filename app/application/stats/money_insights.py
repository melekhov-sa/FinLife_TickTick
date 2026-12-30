"""Наблюдения вкладки «Деньги» (Д-13) — правила, без ИИ.

Пороги (Д-13.1):
  • денежное изменение потока (доходы, расходы, статья, регулярные) —
    одновременно от 10 % и от 1 000 ₽; при нуле в прошлом процент не
    считается, и наблюдения об изменении нет;
  • доля — от 5 процентных пунктов;
  • тенденция — три завершённых периода подряд в одну сторону (нужно
    четыре значения: каждое следующее сравнивается с предыдущим);
  • рекорд — среди сопоставимых периодов того же типа, не больше 12 назад;
    нужно хотя бы 3 прошлых периода с данными;
  • бюджет — отклонение от плана от 10 %.

Капитал — состояние, а не поток: изменение капитала показывается от
1 000 ₽ без процентного порога (рост на 5 % капитала — уже заметные деньги),
и объясняется составляющими: деньги на кошельках, коллекция, долги.

Цвет (СТ-07, решение В-14): расходы и их статьи — нейтрально; доходы ↑
зелёный, ↓ красный; сбережения ↑ зелёный; дефицит красный; перерасход
бюджета красный; капитал ↑ зелёный; кредитный долг ↓ зелёный.

Возвращаются все наблюдения по убыванию веса; сайт показывает первые шесть
и остальные — по кнопке «Все наблюдения».
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.application.capital_history import CapitalParts
from app.application.stats.common import Insights, plural, than_before
from app.application.stats.period import Period, fmt_day, fmt_rub, pct_change

MIN_ABS = 1000.0
MIN_PCT = 10.0
MIN_PP = 5.0
RECORD_WINDOW = 12
RECORD_MIN = 3

# «за N месяцев», «три месяца подряд»
_FORMS = {
    "week": ("неделю", "недели", "недель"),
    "month": ("месяц", "месяца", "месяцев"),
    "quarter": ("квартал", "квартала", "кварталов"),
    "year": ("год", "года", "лет"),
}
_SINCE = {"week": "недели", "month": "месяца", "quarter": "квартала", "year": "года"}


@dataclass
class Snapshot:
    """Итоги одного периода для тенденций и рекордов."""

    income: float
    expense: float
    complete: bool
    capital: float | None = None     # на конец периода
    credit: float | None = None      # кредитный долг на конец периода

    @property
    def has_data(self) -> bool:
        return bool(self.income or self.expense)

    @property
    def rate(self) -> float | None:
        return (self.income - self.expense) / self.income * 100 if self.income > 0 else None


def material(cur: float, prev: float) -> bool:
    """Заметное изменение потока: от 10 % и от 1 000 ₽ одновременно."""
    pct = pct_change(cur, prev)
    return pct is not None and abs(pct) >= MIN_PCT and abs(cur - prev) >= MIN_ABS


def _n(kind: str, n: int) -> str:
    return f"{n} {plural(n, *_FORMS[kind])}"


def _three(kind: str) -> str:
    return f"три {plural(3, *_FORMS[kind])} подряд"


def _span(period: Period) -> str:
    """«за месяц» / «с начала месяца»."""
    if period.is_current and period.to < period.end:
        return f"с начала {_SINCE[period.kind]}"
    word = {"week": "неделю", "month": "месяц", "quarter": "квартал", "year": "год"}[period.kind]
    return f"за {word}"


def _signed(x: float) -> str:
    return ("+" if x > 0 else "−") + fmt_rub(abs(x))


def _completed(cur: Snapshot, history: list[Snapshot]) -> list[Snapshot]:
    """Завершённые периоды, от последнего к раннему."""
    return ([cur] if cur.complete else []) + [h for h in history if h.complete]


def _trend(values: list[float | None]) -> int:
    """+1 — рост три периода подряд, −1 — снижение, 0 — нет тенденции.

    values — от последнего к раннему; нужно четыре значения подряд.
    """
    if len(values) < 4 or any(v is None for v in values[:4]):
        return 0
    v = list(reversed(values[:4]))   # хронологически
    steps = [b - a for a, b in zip(v, v[1:], strict=False)]
    if all(s > 0 for s in steps):
        return 1
    if all(s < 0 for s in steps):
        return -1
    return 0


def _record(cur: float | None, past: list[float | None]) -> tuple[int, int]:
    """(+1 максимум / −1 минимум / 0, сколько периодов сравнили вместе с текущим)."""
    vals = [v for v in past[:RECORD_WINDOW] if v is not None]
    if cur is None or len(vals) < RECORD_MIN:
        return 0, 0
    if cur > max(vals):
        return 1, len(vals) + 1
    if cur < min(vals):
        return -1, len(vals) + 1
    return 0, 0


def _driver(rows: list[dict], sign: int) -> dict | None:
    """Статья с наибольшим изменением в ту же сторону, от 1 000 ₽."""
    moved = [r for r in rows if r["change"] * sign >= MIN_ABS]
    return max(moved, key=lambda r: r["change"] * sign) if moved else None


def money_insights(
    *,
    period: Period,
    cur: Snapshot,
    history: list[Snapshot],
    totals: dict,
    capital: dict,
    capital_start: CapitalParts | None,
    capital_end: CapitalParts | None,
    credit: dict | None,
    budget: dict | None,
    budget_fact: float | None,
    budget_plan_to_date: float | None,
    forecast: dict | None,
    avg_expense: float | None,
    categories: list[dict],
    income_sources: list[dict],
    behaviour: dict,
    mandatory: dict | None,
    regular: dict,
    top_summary: dict,
    calendar_summary: dict,
) -> list[dict]:
    ins = Insights()
    kind = period.kind
    cmp = than_before(period)
    income, expense = totals["income"], totals["expense"]
    prev_income, prev_expense = totals["prev_income"], totals["prev_expense"]
    net = income - expense
    completed = _completed(cur, history)
    prior = [h for h in history if h.complete and h.has_data]

    # ── Капитал ──────────────────────────────────────────────────────────────
    change = capital.get("change")
    if change is not None and abs(change) >= MIN_ABS:
        parts = []
        if capital_start is not None and capital_end is not None:
            def money(p: CapitalParts) -> Decimal:
                return p.regular + p.savings + p.credit_overpay - p.credit_debt

            pieces = [
                ("деньги на кошельках", float(money(capital_end) - money(capital_start))),
                ("коллекция", float(capital_end.collection - capital_start.collection)),
                ("долги людям и от людей", float(
                    (capital_end.lent - capital_end.borrowed)
                    - (capital_start.lent - capital_start.borrowed)
                )),
            ]
            pieces = [p for p in pieces if abs(p[1]) >= MIN_ABS]
            if len(pieces) > 1:
                pieces.sort(key=lambda p: -abs(p[1]))
                parts = [f"{name} {_signed(v)}" for name, v in pieces]
        verb = "вырос" if change > 0 else "снизился"
        text = f"Капитал {verb} на {fmt_rub(abs(change))} {_span(period)}"
        if parts:
            text += ": " + ", ".join(parts)
        ins.add("good" if change > 0 else "bad", text, 92)

    caps = [h.capital for h in history]
    sign, n = _record(capital.get("end"), caps)
    if sign:
        word = "высокий" if sign > 0 else "низкий"
        ins.add("good" if sign > 0 else "bad", f"Капитал — самый {word} за {_n(kind, n)}", 84)
    t = _trend([h.capital for h in completed])
    if t:
        ins.add("good" if t > 0 else "bad",
                f"Капитал {'растёт' if t > 0 else 'снижается'} {_three(kind)}", 80)

    # ── Кредитный долг ───────────────────────────────────────────────────────
    if credit is not None and credit.get("start") is not None:
        start, end = credit["start"], credit["end"]
        if start > 0 and end == 0:
            ins.add("good", f"Кредитный долг погашен полностью: было {fmt_rub(start)}", 93)
        elif material(end, start):
            pct = pct_change(end, start)
            if end < start:
                ins.add("good", f"Кредитный долг снизился на {fmt_rub(start - end)} ({pct:+.0f} %)", 88)
            else:
                ins.add("bad", f"Кредитный долг вырос на {fmt_rub(end - start)} ({pct:+.0f} %)", 88)
    t = _trend([h.credit for h in completed])
    if t and any((h.credit or 0) > 0 for h in completed[:4]):
        ins.add("bad" if t > 0 else "good",
                f"Кредитный долг {'растёт' if t > 0 else 'снижается'} {_three(kind)}", 79)

    # ── Сбережения ───────────────────────────────────────────────────────────
    if income > 0 and net < 0:
        ins.add("bad", f"Расходы превысили доходы на {fmt_rub(-net)}", 96)
    elif income == 0 and expense > 0:
        ins.add("neutral", "Доходов за период пока нет — долю сбережений не посчитать", 40)
    rate, prev_rate = totals.get("savings_rate"), totals.get("prev_savings_rate")
    if rate is not None and prev_rate is not None and abs(rate - prev_rate) >= MIN_PP:
        up = rate > prev_rate
        ins.add("good" if up else "bad",
                f"Доля сбережений {'выросла' if up else 'снизилась'}: {rate:.0f} % дохода, "
                f"было {prev_rate:.0f} %", 78)
    if cur.complete:
        sign, n = _record(cur.rate, [h.rate for h in prior])
        if sign > 0:
            ins.add("good", f"Самая высокая доля сбережений за {_n(kind, n)}: {cur.rate:.0f} %", 76)
    t = _trend([h.rate for h in completed if h.has_data])
    if t:
        ins.add("good" if t > 0 else "bad",
                f"Доля сбережений {'растёт' if t > 0 else 'снижается'} {_three(kind)}", 74)

    # ── Бюджет ───────────────────────────────────────────────────────────────
    if budget is not None:
        if forecast and forecast.get("vs_budget_pct") is not None and budget.get("months_with_plan") == budget.get("months_total"):
            diff = forecast["vs_budget_pct"]
            gap = forecast["expense"] - budget["total"]
            if abs(diff) >= MIN_PCT and abs(gap) >= MIN_ABS:
                if diff > 0:
                    ins.add("bad", f"При таком темпе расходы к концу {_SINCE[kind]} превысят план "
                                   f"на {fmt_rub(gap)} ({diff:+.0f} %)", 90)
                else:
                    ins.add("good", f"При таком темпе расходы к концу {_SINCE[kind]} будут "
                                    f"на {fmt_rub(-gap)} ниже плана ({diff:+.0f} %)", 86)
        elif budget_fact is not None and budget_plan_to_date:
            diff = (budget_fact - budget_plan_to_date) / budget_plan_to_date * 100
            gap = budget_fact - budget_plan_to_date
            if abs(diff) >= MIN_PCT and abs(gap) >= MIN_ABS:
                if diff > 0:
                    ins.add("bad", f"Расходы на {diff:.0f} % выше бюджетного плана: +{fmt_rub(gap)}", 90)
                else:
                    ins.add("good", f"Расходы на {-diff:.0f} % ниже бюджетного плана: {fmt_rub(-gap)} в запасе", 86)

    # ── Расходы и статьи ─────────────────────────────────────────────────────
    mentioned: set = set()
    if prev_expense > 0 and material(expense, prev_expense):
        pct = pct_change(expense, prev_expense)
        more = pct > 0
        text = f"Расходы на {abs(pct):.0f} % {'больше' if more else 'меньше'}, {cmp}"
        d = _driver(categories, 1 if more else -1)
        if d is not None:
            text += (f"; больше всего {'выросли' if more else 'снизились'} траты "
                     f"на «{d['title']}»: {_signed(d['change'])}")
            mentioned.add(d["id"])
        ins.add("neutral", text, 82)
    if prev_expense > 0:
        movers = [
            c for c in categories
            if c["id"] not in mentioned and c["prev_amount"] > 0 and material(c["amount"], c["prev_amount"])
        ]
        movers.sort(key=lambda c: -abs(c["change"]))
        for c in movers[:2]:
            verb = "выросли" if c["change"] > 0 else "снизились"
            ins.add("neutral",
                    f"Траты на «{c['title']}» {verb} на {fmt_rub(abs(c['change']))} "
                    f"({c['change_pct']:+.0f} %)", 70)
        if categories and categories[0]["amount"] > 0 and prev_expense > 0:
            c = categories[0]
            prev_share = c["prev_amount"] / prev_expense * 100
            if abs(c["share"] - prev_share) >= MIN_PP:
                ins.add("neutral",
                        f"Доля «{c['title']}» в расходах — {c['share']:.0f} %, было {prev_share:.0f} %", 55)
    if cur.complete:
        sign, n = _record(cur.expense, [h.expense for h in prior])
        if sign:
            word = "высокие" if sign > 0 else "низкие"
            ins.add("neutral", f"Самые {word} расходы за {_n(kind, n)}: {fmt_rub(cur.expense)}", 73)
    t = _trend([h.expense for h in completed if h.has_data])
    if t:
        ins.add("neutral", f"Расходы {'растут' if t > 0 else 'снижаются'} {_three(kind)}", 72)
    if budget is None and forecast and avg_expense:
        diff = forecast.get("vs_avg_pct")
        if diff is not None and abs(diff) >= MIN_PCT and abs(forecast["expense"] - avg_expense) >= MIN_ABS:
            ins.add("neutral",
                    f"При таком темпе расходы к концу {_SINCE[kind]} — около {fmt_rub(forecast['expense'])}, "
                    f"на {abs(diff):.0f} % {'больше' if diff > 0 else 'меньше'} среднего", 68)

    # ── Доходы ───────────────────────────────────────────────────────────────
    if prev_income > 0 and material(income, prev_income):
        pct = pct_change(income, prev_income)
        more = pct > 0
        text = f"Доходы на {abs(pct):.0f} % {'больше' if more else 'меньше'}, {cmp}"
        d = _driver(income_sources, 1 if more else -1)
        if d is not None:
            text += f"; главное изменение — «{d['title']}»: {_signed(d['change'])}"
        ins.add("good" if more else "bad", text, 84)
    if income_sources and income > 0 and prev_income > 0:
        s = income_sources[0]
        prev_share = s["prev_amount"] / prev_income * 100
        if s["amount"] > 0 and abs(s["share"] - prev_share) >= MIN_PP:
            ins.add("neutral",
                    f"Крупнейший источник дохода — «{s['title']}»: {s['share']:.0f} %, было {prev_share:.0f} %", 50)
    if cur.complete:
        sign, n = _record(cur.income, [h.income for h in prior])
        if sign > 0:
            ins.add("good", f"Самые высокие доходы за {_n(kind, n)}: {fmt_rub(cur.income)}", 75)
    t = _trend([h.income for h in completed if h.has_data])
    if t:
        ins.add("good" if t > 0 else "bad", f"Доходы {'растут' if t > 0 else 'снижаются'} {_three(kind)}", 71)

    # ── Финансовое поведение ─────────────────────────────────────────────────
    avg_op, prev_avg_op = behaviour.get("avg_op"), behaviour.get("prev_avg_op")
    if avg_op and prev_avg_op and material(avg_op, prev_avg_op):
        ins.add("neutral",
                f"Средняя расходная операция — {fmt_rub(avg_op)}, было {fmt_rub(prev_avg_op)}", 45)
    nsd, prev_nsd = behaviour.get("no_spend_days"), behaviour.get("prev_no_spend_days")
    if nsd is not None and prev_nsd is not None and abs(nsd - prev_nsd) >= 3:
        diff = nsd - prev_nsd
        ins.add("neutral",
                f"Дней без расходов — {nsd}, на {abs(diff)} {'больше' if diff > 0 else 'меньше'}, {cmp}", 50)
    if mandatory and mandatory.get("share") is not None and mandatory.get("prev_share") is not None:
        if abs(mandatory["share"] - mandatory["prev_share"]) >= MIN_PP:
            ins.add("neutral",
                    f"Обязательные расходы — {mandatory['share']:.0f} % трат, было {mandatory['prev_share']:.0f} %", 52)

    # ── Регулярные платежи ───────────────────────────────────────────────────
    if regular.get("configured"):
        overdue = regular["counts"]["overdue"]
        if overdue:
            text = f"Просрочено регулярных платежей: {overdue}"
            if regular.get("overdue_amount"):
                text += f" на {fmt_rub(regular['overdue_amount'])}"
            ins.add("bad", text, 89)
        if regular["prev_fact"] > 0 and material(regular["fact"], regular["prev_fact"]):
            verb = "выросли" if regular["change"] > 0 else "снизились"
            ins.add("neutral",
                    f"Регулярные платежи {verb} на {fmt_rub(abs(regular['change']))} "
                    f"({regular['change_pct']:+.0f} %)", 60)

    # ── Крупнейшие расходы и календарь ───────────────────────────────────────
    if behaviour.get("ops_count", 0) > 5 and (top_summary.get("share") or 0) >= 30:
        ins.add("neutral",
                f"Пять крупнейших расходов — {top_summary['share']:.0f} % всех трат; "
                f"без них в день уходило {fmt_rub(top_summary['rest_per_day'])}", 58)
    mx = calendar_summary.get("max_day")
    if kind != "week" and mx and (mx.get("share") or 0) >= 15 and calendar_summary.get("spend_days", 0) >= 3:
        ins.add("neutral",
                f"На {fmt_day(mx['date'])} пришлось {mx['share']:.0f} % расходов: {fmt_rub(mx['amount'])}", 56)

    return ins.all()
