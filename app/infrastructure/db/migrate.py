"""Миграции при старте контейнера — с поправкой на откат.

Запуск: `python -m app.infrastructure.db.migrate` (см. docker-compose.prod.yml).

Обычный случай — `alembic upgrade head`. Особый — откат кода на версию
до последней миграции: база тогда «новее» кода, файла её ревизии в
старом коде нет, и голый `alembic upgrade head` падает с «Can't locate
revision», а вместе с ним не стартует и приложение. Здесь такая база
распознаётся, миграции пропускаются с предупреждением, приложение
поднимается. Старый код работает с новой схемой, если миграции
«вперёд-совместимые» (сначала добавить, потом использовать, удалять
старое — отдельным релизом), см. CLAUDE.md.
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

logger = logging.getLogger("migrate")

ROOT = Path(__file__).resolve().parents[3]


def _config() -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    # В alembic.ini путь относительный — от текущей папки. Фиксируем
    # абсолютный, чтобы запуск не зависел от того, откуда вызвали.
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    return cfg


def known_revisions() -> set[str]:
    """Все ревизии, о которых знает этот код (файлы в migrations/versions)."""
    script = ScriptDirectory.from_config(_config())
    return {rev.revision for rev in script.walk_revisions()}


def db_revisions(url: str) -> set[str]:
    """Ревизии, записанные в базе (пусто — база свежая)."""
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            return set(MigrationContext.configure(conn).get_current_heads())
    finally:
        engine.dispose()


def plan_migration(db_heads: set[str], known: set[str]) -> str:
    """'upgrade' — накатить до head; 'skip' — база новее кода (откат)."""
    return "skip" if db_heads - known else "upgrade"


def run(url: str) -> str:
    db_heads = db_revisions(url)
    plan = plan_migration(db_heads, known_revisions())
    if plan == "skip":
        logger.warning(
            "База новее кода (ревизия %s неизвестна этой версии) — похоже на "
            "откат. Миграции пропущены, приложение стартует со схемой как есть.",
            ", ".join(sorted(db_heads)),
        )
        return plan
    command.upgrade(_config(), "head")
    return plan


def _sqlalchemy_url() -> str:
    url = os.getenv("DATABASE_URL", "")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    run(_sqlalchemy_url())
    sys.exit(0)
