from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config
import os

from alembic import context

def get_url() -> str:
    url = os.getenv("DATABASE_URL", "")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url

config = context.config
config.set_main_option("sqlalchemy.url", get_url())

def _get_sqlalchemy_url() -> str:
    raw = os.getenv("DATABASE_URL", "")
    if not raw:
        raise RuntimeError("DATABASE_URL is not set")
    # SQLAlchemy expects driver name; we accept plain postgresql:// too
    if raw.startswith("postgresql://"):
        return raw.replace("postgresql://", "postgresql+psycopg://", 1)
    return raw

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
from app.infrastructure.db.session import Base
import app.infrastructure.db.models  # noqa: F401 - импорт для autogenerate

target_metadata = Base.metadata

# Таблицы удалённых разделов (футбол, меню, флеш-карты, теги статей,
# стратегия, эффективность и др.): код и модели убраны, а сами таблицы с
# данными в базе остались. Без этого списка `alembic revision --autogenerate`
# предложил бы их снести. Удалять — только осознанно, отдельной миграцией
# (после бэкапа), и тогда же вычеркнуть отсюда.
LEGACY_TABLES = frozenset({
    "article_links", "article_tags", "budget_plan_templates", "check_answers",
    "checks", "digests", "dish_ingredients", "dishes", "efficiency_settings",
    "efficiency_snapshot", "efficiency_snapshot_items", "email_settings",
    "event_task_templates", "flashcard_categories", "flashcards",
    "football_matches", "handles", "meal_plan_entries",
    "project_analytics_snapshot", "strategic_daily_snapshot",
    "strategic_month_snapshot", "strategic_score_breakdown",
    "strategic_weekly_review", "strategy_targets", "tags",
    "user_flashcard_progress", "wallet_folders", "wishes",
})


def include_object(obj, name, type_, reflected, compare_to):
    """autogenerate не трогает таблицы удалённых разделов (и их индексы)."""
    table = name if type_ == "table" else getattr(getattr(obj, "table", None), "name", None)
    return not (reflected and compare_to is None and table in LEGACY_TABLES)

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata,
            include_object=include_object,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()


