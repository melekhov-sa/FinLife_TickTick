"""Каждая фоновая задача отрабатывает без ошибки — на пустой и на заполненной базе.

habit_streak_reminders падала с первого запуска (искала User.is_active,
а такого поля нет), и это заметили только по журналу ошибок на проде:
задачи планировщика ловят исключения сами, и ни один тест их не запускал.

Здесь задачи запускаются теми же обёртками `_run_*`, что и в планировщике,
на базе теста; ошибка — это любая запись уровня ERROR от кода приложения
(обёртки и сервисы пишут logger.exception вместо падения). Новая задача
попадает сюда сама, по имени `_run_*`.
"""
import inspect
import logging
from unittest.mock import patch

import pytest
from sqlalchemy.orm import Session

from app.application import scheduler
from tests.api_sweep import ADMIN, ApiClient, seed_account

# Ходит в интернет за производственным календарём — сети в тестах нет.
NETWORK_ONLY = {"_run_calendar_refresh"}

JOBS = sorted(
    name for name, fn in inspect.getmembers(scheduler, inspect.isfunction)
    if name.startswith("_run_") and name not in NETWORK_ONLY
)


@pytest.fixture
def api(db_session):
    with ApiClient(db_session) as client:  # без сети, с пользователями
        yield client.as_user(ADMIN)


def _run(job: str, db_session, caplog) -> list[str]:
    bind = db_session.get_bind()

    def session_factory():
        return Session(bind=bind, join_transaction_mode="create_savepoint")

    caplog.clear()
    caplog.set_level(logging.ERROR)
    with patch("app.infrastructure.db.session.get_session_factory", return_value=session_factory):
        getattr(scheduler, job)()
    return [
        f"{r.name}: {r.getMessage()} — {r.exc_info[1]!r}" if r.exc_info else f"{r.name}: {r.getMessage()}"
        for r in caplog.records
        if r.levelno >= logging.ERROR and r.name.startswith("app")
    ]


def test_jobs_are_found():
    """Поиск задач по имени не сломался тихо."""
    assert len(JOBS) >= 10, JOBS
    assert "_run_habit_streak_reminders" in JOBS


@pytest.mark.parametrize("job", JOBS)
def test_job_runs_on_empty_base(job, api, db_session, caplog):
    errors = _run(job, db_session, caplog)
    assert not errors, "\n".join(errors)


@pytest.mark.parametrize("job", JOBS)
def test_job_runs_on_filled_base(job, api, db_session, caplog):
    seed_account(api, "Задачи")
    errors = _run(job, db_session, caplog)
    assert not errors, "\n".join(errors)
