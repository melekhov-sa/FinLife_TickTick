"""Общее для разделов статистики: подписи сравнения и наблюдения."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from app.application.stats.period import Period

Tone = Literal["good", "bad", "neutral"]

_EARLIER = {
    "week": "неделей раньше",
    "month": "месяцем раньше",
    "quarter": "кварталом раньше",
    "year": "годом раньше",
}


def than_before(period: Period) -> str:
    """«чем месяцем раньше» / «чем за тот же срок месяцем раньше»."""
    if period.is_current and period.to < period.end:
        return f"чем за тот же срок {_EARLIER[period.kind]}"
    return f"чем {_EARLIER[period.kind]}"


def period_dict(period: Period) -> dict:
    return {
        "kind": period.kind,
        "offset": period.offset,
        "label": period.label,
        "prev_label": period.prev_label,
        "start": period.start,
        "end": period.end,
        "to": period.to,
        "prev_start": period.prev_start,
        "prev_to": period.prev_to,
        "is_current": period.is_current,
        "days_elapsed": period.days_elapsed,
        "days_total": period.days_total,
    }


@dataclass
class Insights:
    """Короткие наблюдения: что заметно изменилось. Порядок — по важности."""

    items: list[dict] = field(default_factory=list)

    def add(self, tone: Tone, text: str, weight: float = 0.0) -> None:
        self.items.append({"tone": tone, "text": text, "_w": weight})

    def top(self, n: int = 6) -> list[dict]:
        return self.all()[:n]

    def all(self) -> list[dict]:
        """Все наблюдения по убыванию важности, без повторов."""
        seen: set[str] = set()
        out = []
        for i in sorted(self.items, key=lambda x: -x["_w"]):
            if i["text"] in seen:
                continue
            seen.add(i["text"])
            out.append({"tone": i["tone"], "text": i["text"]})
        return out


def plural(n: int, one: str, few: str, many: str) -> str:
    n = abs(n)
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many
