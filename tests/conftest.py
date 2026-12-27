"""
Pytest fixtures for testing
"""
import os
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")  # tests override via db_session fixture anyway
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-prod-" + "x" * 32)

import sqlite3

import pytest
from sqlalchemy import (
    JSON, Boolean, CheckConstraint, DefaultClause, Enum, Float, Integer, Numeric, String,
    create_engine, event, text,
)
from sqlalchemy.exc import DataError
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.pool import StaticPool
from app.infrastructure.db.session import Base


# ── Прогон на Postgres (CI-джоб «Тесты бэкенда на Postgres») ─────────────
# Обычно тесты идут на SQLite в памяти. С TEST_DATABASE_URL тесты, которые
# берут базу из db_session/db_engine, идут на настоящем Postgres: схема — из
# миграций (alembic upgrade head до запуска, как на проде: там же
# последовательности вроде task_id_seq), каждый тест — в своей транзакции,
# которая откатывается. commit() в коде лишь закрывает точку сохранения.
# Тесты со своими SQLite-движками в этом прогоне не нужны — их отбрасываем.
PG_URL = os.environ.get("TEST_DATABASE_URL", "")


def pytest_collection_modifyitems(config, items):
    if not PG_URL:
        return
    keep, drop = [], []
    for item in items:
        uses_db = {"db_session", "db_engine"} & set(getattr(item, "fixturenames", ()))
        (keep if uses_db else drop).append(item)
    if drop:
        config.hook.pytest_deselected(items=drop)
        items[:] = keep


@pytest.fixture(scope="session")
def _pg_engine():
    engine = create_engine(PG_URL)
    yield engine
    engine.dispose()


def _sqlite_bool_default(col) -> None:
    """server_default="false"/"true" у логической колонки — как в Postgres.

    Postgres читает DEFAULT 'false' как ложь, а SQLite сохраняет строку, и
    при чтении непустая строка 'false' становится True: созданный через
    ручку счётчик оказывался в архиве, пользователь — админом. Таких
    колонок в моделях больше полусотни.
    """
    default = col.server_default
    arg = getattr(default, "arg", None)
    if isinstance(col.type, Boolean) and isinstance(arg, str) and arg.lower() in ("false", "true"):
        col.server_default = DefaultClause(text("1" if arg.lower() == "true" else "0"))


# Диапазоны целых в Postgres; SQLite хранит любые
_PG_INT_RANGE = {"SmallInteger": 2**15, "Integer": 2**31, "BigInteger": 2**63}


def _pg_limit_checks(table) -> list[CheckConstraint]:
    """Ограничения Postgres, которых SQLite не знает, — проверками CHECK.

    Строка длиннее VARCHAR(N), число вне integer, сумма вне NUMERIC(p, s)
    на проде — ошибка базы и 500, а в SQLite проходили молча. С проверками
    такие ошибки видны в обычном прогоне, а не только в CI на Postgres.
    """
    checks = []
    for col in table.columns:
        kind, q = col.type, f'"{col.name}"'
        if isinstance(kind, Enum):
            continue
        if isinstance(kind, String) and kind.length:
            expr = f"length({q}) <= {kind.length}"
        elif isinstance(kind, Integer) and not isinstance(kind, Boolean):
            bound = next((v for k, v in _PG_INT_RANGE.items()
                          if type(kind).__name__ == k), _PG_INT_RANGE["Integer"])
            expr = f"{q} >= {-bound} AND {q} < {bound}"
        elif isinstance(kind, Numeric) and not isinstance(kind, Float) and kind.precision:
            expr = f"abs({q}) < 1e{kind.precision - (kind.scale or 0)}"
        else:
            continue
        checks.append(CheckConstraint(expr, name=f"pg_limit_{table.name}_{col.name}"))
    return checks


_sqlite_like_pg_done = False


def _sqlite_like_pg() -> None:
    """Схема моделей → как в Postgres; один раз: метаданные общие для всех тестов."""
    global _sqlite_like_pg_done
    if _sqlite_like_pg_done:
        return
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()  # SQLite не знает JSONB
            _sqlite_bool_default(col)
        for check in _pg_limit_checks(table):
            table.append_constraint(check)
    _sqlite_like_pg_done = True


@pytest.fixture
def db_engine(request):
    """In-memory SQLite (JSONB→JSON) — или Postgres при TEST_DATABASE_URL."""
    if PG_URL:
        yield request.getfixturevalue("_pg_engine")
        return
    # StaticPool + check_same_thread=False: одна база на тест и для ручек
    # через TestClient — они работают в другом потоке, а у SQLite в памяти
    # на каждое новое соединение своя пустая база.
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    @event.listens_for(engine, "handle_error")
    def _limit_as_data_error(context):
        # Нарушение pg_limit_* — то, на что Postgres ответил бы DataError
        orig = context.original_exception
        if isinstance(orig, sqlite3.IntegrityError) and "CHECK constraint failed: pg_limit_" in str(orig):
            return DataError(context.statement, context.parameters, orig)
        return None

    _sqlite_like_pg()
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine) -> Session:
    """Create database session for tests"""
    if PG_URL:
        conn = db_engine.connect()
        outer = conn.begin()
        session = Session(bind=conn, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            outer.rollback()
            conn.close()
        return
    SessionLocal = sessionmaker(bind=db_engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def pg_like_datetimes(monkeypatch):
    """SQLite отдаёт время с поясом UTC — как Postgres для timestamptz.

    Обычно SQLite возвращает naive, и код, который смешивает naive и aware
    (`utcnow() - occurred_at`, `completed_at or datetime.min`), в тестах
    проходит, а на проде падает с TypeError. Подключать до создания движка.
    """
    from datetime import timezone
    from sqlalchemy.dialects.sqlite import DATETIME

    original = DATETIME.result_processor

    def result_processor(self, dialect, coltype):
        inner = original(self, dialect, coltype)

        def process(value):
            value = inner(value) if inner else value
            if value is not None and value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            return value
        return process

    monkeypatch.setattr(DATETIME, "result_processor", result_processor)


@pytest.fixture
def sample_account_id():
    """Sample account ID for tests"""
    return 1


@pytest.fixture(autouse=True)
def _reset_in_memory_counters():
    """Лимиты частоты и защита журнала от дублей живут в памяти процесса —
    между тестами их сбрасываем, иначе вызовы из разных тестов копились бы
    и упирались в лимит (429) или прятали ошибку как «дубль»."""
    from app.api.v2 import rate_limit, system
    from app.application.auth import throttle
    from app.infrastructure import error_journal

    rate_limit._reset_for_tests()
    throttle._reset_for_tests()
    error_journal._reset_for_tests()
    system._client_hits.clear()
    yield
    error_journal.drain()  # фоновые записи журнала не перетекают в следующий тест
