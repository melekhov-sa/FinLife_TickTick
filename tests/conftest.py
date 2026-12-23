"""
Pytest fixtures for testing
"""
import os
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")  # tests override via db_session fixture anyway
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-prod-" + "x" * 32)

import pytest
from sqlalchemy import create_engine, event, JSON
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.dialects.postgresql import JSONB
from app.infrastructure.db.session import Base


@pytest.fixture
def db_engine():
    """Create in-memory SQLite engine for tests, with JSONB→JSON mapping."""
    engine = create_engine("sqlite:///:memory:")
    # SQLite doesn't support JSONB — remap to JSON for tests
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, connection_record):
        pass

    # Monkey-patch JSONB columns to JSON for SQLite compatibility
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine) -> Session:
    """Create database session for tests"""
    SessionLocal = sessionmaker(bind=db_engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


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
