"""Миграции при старте контейнера и откат на старую версию.

Контейнер при старте применяет миграции. Если откатить код на версию
до последней миграции, база окажется «новее» кода: в старом коде нет
файла её ревизии, и голый `alembic upgrade head` падает, а с ним и
старт приложения. Откат превращался бы во второй сбой. Поэтому при
незнакомой ревизии миграции пропускаются, а приложение стартует.
"""
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine, text

from app.infrastructure.db import migrate


def test_fresh_db_is_upgraded():
    assert migrate.plan_migration(set(), {"a", "b"}) == "upgrade"


def test_db_behind_code_is_upgraded():
    assert migrate.plan_migration({"a"}, {"a", "b"}) == "upgrade"


def test_db_ahead_of_code_is_skipped():
    """Откат кода после миграции: ревизии базы нет среди файлов кода."""
    assert migrate.plan_migration({"zzz_newer"}, {"a", "b"}) == "skip"


def _db_at(tmp_path: Path, revision: str) -> str:
    url = f"sqlite:///{tmp_path / 'db.sqlite'}"
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
        conn.execute(text("INSERT INTO alembic_version VALUES (:r)"), {"r": revision})
    engine.dispose()
    return url


def test_run_skips_upgrade_when_db_is_newer(tmp_path):
    url = _db_at(tmp_path, "rev_from_the_future")
    with patch.object(migrate.command, "upgrade") as upgrade:
        assert migrate.run(url) == "skip"
    upgrade.assert_not_called()


def test_run_upgrades_when_db_revision_is_known(tmp_path):
    known = next(iter(migrate.known_revisions()))
    url = _db_at(tmp_path, known)
    with patch.object(migrate.command, "upgrade") as upgrade:
        assert migrate.run(url) == "upgrade"
    upgrade.assert_called_once()
    assert upgrade.call_args.args[1] == "head"


def test_known_revisions_come_from_migrations_folder():
    revs = migrate.known_revisions()
    assert len(revs) > 100  # в репозитории ~146 миграций
