"""
Pytest fixtures for testing
"""
import os
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")  # tests override via db_session fixture anyway
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-prod-" + "x" * 32)

import pytest
from sqlalchemy import Boolean, DefaultClause, JSON, create_engine, event, text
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
    # SQLite doesn't support JSONB — remap to JSON for tests
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, connection_record):
        pass

    # Monkey-patch JSONB columns to JSON for SQLite compatibility
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()
            _sqlite_bool_default(col)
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
    from app.infrastructure import error_journal

    rate_limit._reset_for_tests()
    error_journal._reset_for_tests()
    system._client_hits.clear()
    yield
