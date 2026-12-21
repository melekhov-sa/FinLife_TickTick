"""Дашборд не считает то, чего не показывает.

Карта привычек и оценка эффективности считались на каждом открытии
приложения, а на экран не попадали — виджеты под них давно отключены.
XP-уровень остался: карточки нет, но на нём держится поздравление с новым
уровнем (LevelUpOverlay в layout), поэтому его из ответа убирать нельзя.
"""
from app.api.v2.dashboard import DashboardResponse


class TestDashboardPayload:
    def test_the_invisible_blocks_are_gone(self):
        fields = DashboardResponse.model_fields
        assert "habit_heatmap" not in fields
        assert "efficiency" not in fields

    def test_the_level_stays_for_the_level_up_overlay(self):
        assert "level" in DashboardResponse.model_fields

    def test_the_visible_blocks_are_all_there(self):
        fields = DashboardResponse.model_fields
        for name in (
            "today", "upcoming_payments", "financial_summary", "fin_state",
            "feed", "week_events", "expiring_subs", "expiring_docs",
            "shopping_list_id", "shopping_items",
        ):
            assert name in fields, name
