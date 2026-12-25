"""Удалить таблицы убранных разделов

Код и модели этих разделов уже удалены (21–25.12): теги и связи статей,
проверки к событиям, меню и блюда, эффективность, задачи к событию,
флеш-карты, стратегия, аналитика проектов, шаблоны бюджета, дайджесты,
почтовые настройки, футбол, папки кошельков, желания. Юзер решил удалить
и таблицы (25.12).

Порядок отката: прошлая выложенная версия (36bcf0a, 24.12) к этим таблицам
уже не обращается — проверено поиском по её коду. Деплой снимает бэкап
базы до сборки, так что данные остаются в дампе.

CASCADE: внешние ключи на эти таблицы есть только у них самих (порядок
ниже — сначала зависимые). Если на проде нашёлся бы неизвестный ключ из
живой таблицы, CASCADE снимет только сам ключ, данные живой таблицы не
трогаются; без него миграция упала бы, а с ней и старт приложения.

downgrade пустой: структуру можно вернуть старыми миграциями, а данные —
только из бэкапа.

Revision ID: dr0p1e2g3a4c
Revises: sr4d5e6t7a8l
"""
from alembic import op

revision = "dr0p1e2g3a4c"
down_revision = "sr4d5e6t7a8l"
branch_labels = None
depends_on = None

# Сначала зависимые, потом те, на кого они ссылаются.
LEGACY_TABLES = (
    "article_tags",               # → tags (и живая articles — её не трогаем)
    "article_links",
    "tags",
    "check_answers",              # → checks
    "checks",
    "meal_plan_entries",          # → dishes
    "dish_ingredients",           # → dishes
    "dishes",
    "efficiency_snapshot_items",  # → efficiency_snapshot
    "efficiency_snapshot",
    "efficiency_settings",
    "event_occurrence_tasks",     # → event_task_templates
    "event_task_templates",
    "user_flashcard_progress",    # → flashcards
    "flashcards",                 # → flashcard_categories
    "flashcard_categories",
    "strategic_score_breakdown",  # → strategic_month_snapshot
    "strategic_month_snapshot",
    "strategic_daily_snapshot",
    "strategic_weekly_review",
    "strategy_targets",
    "project_analytics_snapshot",
    "budget_plan_templates",
    "digests",
    "email_settings",
    "football_matches",
    "wallet_folders",
    "wishes",
)


def upgrade() -> None:
    for table in LEGACY_TABLES:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")


def downgrade() -> None:
    pass
