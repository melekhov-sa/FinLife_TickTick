"""
XpService — query XP profile and rebuild XP projection.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infrastructure.db.models import UserXpState, XpEvent
from app.readmodels.projectors.xp import XpProjector
from app.utils.clock import local_date, local_midnight, today_local


class XpService:
    def __init__(self, db: Session):
        self.db = db

    def get_xp_profile(self, user_id: int) -> dict:
        """Return full XP profile for a user."""
        state = self.db.query(UserXpState).filter(UserXpState.user_id == user_id).first()

        if state:
            level = state.level
            total_xp = state.total_xp
            current_level_xp = state.current_level_xp
            xp_to_next_level = state.xp_to_next_level
        else:
            level, current_level_xp, xp_to_next_level = 1, 0, 100
            total_xp = 0

        percent_progress = (
            round(current_level_xp / xp_to_next_level * 100, 1)
            if xp_to_next_level > 0 else 0.0
        )

        # Месяц — московский: с 1-го числа 00:00 по Москве, не по UTC
        month_start = local_midnight(today_local().replace(day=1))

        xp_this_month = (
            self.db.query(func.sum(XpEvent.xp_amount))
            .filter(XpEvent.user_id == user_id, XpEvent.created_at >= month_start)
            .scalar() or 0
        )

        xp_record_month = self._xp_record_month(user_id)

        return {
            "level": level,
            "total_xp": total_xp,
            "current_level_xp": current_level_xp,
            "xp_to_next_level": xp_to_next_level,
            "percent_progress": percent_progress,
            "xp_this_month": int(xp_this_month),
            "xp_record_month": xp_record_month,
        }

    def _xp_record_month(self, user_id: int) -> int:
        """Наибольший XP за один календарный месяц (по Москве)."""
        day = local_date(XpEvent.created_at)
        monthly = (
            select(func.sum(XpEvent.xp_amount).label("xp"))
            .where(XpEvent.user_id == user_id)
            .group_by(func.extract("year", day), func.extract("month", day))
            .subquery()
        )
        result = self.db.execute(select(func.coalesce(func.max(monthly.c.xp), 0))).scalar()
        return int(result or 0)

    def rebuild(self, user_id: int) -> int:
        """
        Rebuild XP state from scratch by replaying all relevant events.

        Returns the number of events processed.
        """
        projector = XpProjector(self.db)
        projector.reset(user_id)
        self.db.flush()
        return projector.run(user_id)
