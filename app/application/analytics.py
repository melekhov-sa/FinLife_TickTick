"""
Analytics service — read-only aggregations over transactions_feed.
"""
from datetime import date

from sqlalchemy import extract, func
from sqlalchemy.orm import Session

from app.infrastructure.db.models import TransactionFeed, CategoryInfo
from app.utils.clock import local_date, local_midnight, today_local


class AnalyticsService:
    def __init__(self, db: Session):
        self.db = db

    # ── Monthly trend (last N months) ────────────────────────────────────────

    def get_monthly_trend(
        self, account_id: int, currency: str, months: int = 12, today: date | None = None,
    ) -> list[dict]:
        """Return [{month: 'YYYY-MM', income: float, expense: float, net: float}, ...]"""
        if today is None:
            today = today_local()

        # Build start date: first day N months ago
        y, m = today.year, today.month
        for _ in range(months - 1):
            m -= 1
            if m == 0:
                m, y = 12, y - 1
        start = local_midnight(date(y, m, 1))

        # Месяц — по дню операции в Москве (to_char брал месяц по UTC)
        day = local_date(TransactionFeed.occurred_at)
        yr, mo = extract("year", day), extract("month", day)
        rows = (
            self.db.query(
                yr.label("yr"), mo.label("mo"),
                TransactionFeed.operation_type,
                func.sum(TransactionFeed.amount).label("total"),
            )
            .filter(
                TransactionFeed.account_id == account_id,
                TransactionFeed.currency == currency,
                TransactionFeed.operation_type.in_(["INCOME", "EXPENSE"]),
                TransactionFeed.occurred_at >= start,
            )
            .group_by(yr, mo, TransactionFeed.operation_type)
            .all()
        )

        # Build month list
        month_keys = []
        cy, cm = y, m
        for _ in range(months):
            month_keys.append(f"{cy:04d}-{cm:02d}")
            cm += 1
            if cm > 12:
                cm, cy = 1, cy + 1

        data_map: dict[str, dict] = {mk: {"income": 0, "expense": 0} for mk in month_keys}
        for row in rows:
            mk = f"{int(row.yr):04d}-{int(row.mo):02d}"
            if mk in data_map:
                if row.operation_type == "INCOME":
                    data_map[mk]["income"] = float(row.total or 0)
                else:
                    data_map[mk]["expense"] = float(row.total or 0)

        return [
            {
                "month": mk,
                "income": d["income"],
                "expense": d["expense"],
                "net": round(d["income"] - d["expense"], 2),
            }
            for mk, d in data_map.items()
        ]

    # ── Category breakdown for a period ──────────────────────────────────────

    def get_category_breakdown(
        self, account_id: int, currency: str, op_type: str, period: str,
    ) -> list[dict]:
        """
        Return [{category_id, category_name, parent_name, amount, percent}, ...] sorted by amount DESC.
        period = 'YYYY-MM'
        """
        year, month = int(period[:4]), int(period[5:7])
        start = local_midnight(date(year, month, 1))
        if month == 12:
            end = local_midnight(date(year + 1, 1, 1))
        else:
            end = local_midnight(date(year, month + 1, 1))

        rows = (
            self.db.query(
                TransactionFeed.category_id,
                func.sum(TransactionFeed.amount).label("total"),
            )
            .filter(
                TransactionFeed.account_id == account_id,
                TransactionFeed.currency == currency,
                TransactionFeed.operation_type == op_type,
                TransactionFeed.occurred_at >= start,
                TransactionFeed.occurred_at < end,
            )
            .group_by(TransactionFeed.category_id)
            .all()
        )

        if not rows:
            return []

        # Load categories for this account
        cats = {
            c.category_id: c
            for c in self.db.query(CategoryInfo).filter(CategoryInfo.account_id == account_id).all()
        }

        grand_total = sum(float(r.total or 0) for r in rows)
        items = []
        # Aggregate by parent category
        parent_totals: dict[str, float] = {}
        parent_ids: dict[str, int | None] = {}

        for r in rows:
            amount = float(r.total or 0)
            cat = cats.get(r.category_id)
            if cat and cat.parent_id:
                parent = cats.get(cat.parent_id)
                parent_name = parent.title if parent else "Другое"
                pid = cat.parent_id
            elif cat:
                parent_name = cat.title
                pid = cat.category_id
            else:
                parent_name = "Без категории"
                pid = None

            parent_totals[parent_name] = parent_totals.get(parent_name, 0) + amount
            parent_ids[parent_name] = pid

        for name, total in sorted(parent_totals.items(), key=lambda x: -x[1]):
            items.append({
                "category_name": name,
                "category_id": parent_ids.get(name),
                "amount": round(total, 2),
                "percent": round(total / grand_total * 100, 1) if grand_total else 0,
            })

        return items

