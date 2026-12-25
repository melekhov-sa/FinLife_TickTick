"""Таблицы, удалённые миграцией dr0p1e2g3a4c, не возвращаются моделью.

SQLite-тесты создают таблицы из моделей, поэтому модель для удалённой
таблицы прошла бы их, а на проде (схема из миграций) запрос к ней упал бы
с «relation does not exist». Нужна таблица снова — новой миграцией.
"""
import importlib.util
from pathlib import Path

import app.infrastructure.db.models  # noqa: F401 — регистрирует модели в Base
from app.infrastructure.db.session import Base

MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "migrations" / "versions" / "dr0p1e2g3a4c_drop_legacy_tables.py"
)


def _dropped_tables() -> set[str]:
    spec = importlib.util.spec_from_file_location("drop_legacy_tables", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return set(module.LEGACY_TABLES)


def test_dropped_tables_have_no_models():
    dropped = _dropped_tables()
    assert len(dropped) == 28
    assert not dropped & set(Base.metadata.tables)
