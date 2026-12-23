"""Переименование категории дел в занятое название.

Раньше событие записывалось в журнал до проверки, проектор падал на
уникальном (account_id, title), а застрявшее событие ломало все следующие
правки категорий этого пользователя — даже смену эмодзи.
"""
import pytest

from app.application.work_categories import (
    CreateWorkCategoryUseCase, UpdateWorkCategoryUseCase, WorkCategoryValidationError,
)
from app.domain.work_category import WorkCategory as WorkCategoryDomain
from app.infrastructure.db.models import EventLog, WorkCategory
from app.infrastructure.eventlog.repository import EventLogRepository

ACC = 7


def _titles(db) -> list[tuple[str, str | None]]:
    rows = db.query(WorkCategory.title, WorkCategory.emoji).filter(
        WorkCategory.account_id == ACC).order_by(WorkCategory.category_id).all()
    return [tuple(r) for r in rows]


def _events(db) -> int:
    return db.query(EventLog).filter(EventLog.account_id == ACC).count()


@pytest.fixture
def two_categories(db_session):
    create = CreateWorkCategoryUseCase(db_session)
    return create.execute(account_id=ACC, title="Дом"), create.execute(account_id=ACC, title="Работа")


def test_rename_to_taken_title_is_refused_before_journal(db_session, two_categories):
    _home, work = two_categories
    before = _events(db_session)

    with pytest.raises(WorkCategoryValidationError, match="уже существует"):
        UpdateWorkCategoryUseCase(db_session).execute(category_id=work, account_id=ACC, title=" Дом ")

    assert _events(db_session) == before  # в журнал ничего не попало
    UpdateWorkCategoryUseCase(db_session).execute(category_id=work, account_id=ACC, emoji="💼")
    assert _titles(db_session) == [("Дом", None), ("Работа", "💼")]


def test_rename_to_own_title_is_fine(db_session, two_categories):
    home, _work = two_categories
    UpdateWorkCategoryUseCase(db_session).execute(category_id=home, account_id=ACC, title="Дом")
    assert _titles(db_session) == [("Дом", None), ("Работа", None)]


def test_stuck_rename_in_journal_no_longer_blocks_categories(db_session, two_categories):
    # Так журнал выглядел после старой ошибки: переименование в занятое имя
    _home, work = two_categories
    EventLogRepository(db_session).append_event(
        account_id=ACC, event_type="work_category_updated",
        payload=WorkCategoryDomain.update(work, title="Дом"))
    db_session.commit()

    UpdateWorkCategoryUseCase(db_session).execute(category_id=work, account_id=ACC, emoji="💼")
    CreateWorkCategoryUseCase(db_session).execute(account_id=ACC, title="Дача")

    assert _titles(db_session) == [("Дом", None), ("Работа", "💼"), ("Дача", None)]
