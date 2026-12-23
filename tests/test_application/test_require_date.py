"""
Задачи и события обязаны иметь дату.

Бездатная задача выпадала из планирования целиком: её не было ни в
«Сегодня», ни в неделе, ни в просрочке, напоминание ей поставить нельзя.
Разовое событие без даты было ещё хуже — запись в events создавалась, а
вхождения нет, так что в календаре его не видно и удалить нечем.

Задачи, заведённые до этого правила, под запрет не попадают: проверяется
отдельно (TestOldUndatedTasksAreLeftAlone).
"""
import pytest
from datetime import date

from app.application.tasks_usecases import CreateTaskUseCase
from app.application.events import CreateEventUseCase, EventValidationError
from app.infrastructure.db.models import (
    TaskModel, CalendarEventModel, EventOccurrenceModel, WorkCategory,
)
from app.utils.clock import today_local


def _task(db, task_id: int) -> TaskModel:
    return db.query(TaskModel).filter(TaskModel.task_id == task_id).first()


class TestTaskAlwaysGetsADate:
    def test_task_without_due_kind_lands_on_today(self, db_session, sample_account_id):
        """Умолчание use case — NONE; оно должно превратиться в сегодня."""
        task_id = CreateTaskUseCase(db_session).execute(
            account_id=sample_account_id, title="Купить молоко",
        )
        t = _task(db_session, task_id)
        assert t.due_kind == "DATE"
        assert t.due_date == today_local()

    def test_explicit_none_lands_on_today(self, db_session, sample_account_id):
        task_id = CreateTaskUseCase(db_session).execute(
            account_id=sample_account_id, title="Задача", due_kind="NONE",
        )
        t = _task(db_session, task_id)
        assert t.due_kind == "DATE"
        assert t.due_date == today_local()

    def test_given_date_is_not_overwritten(self, db_session, sample_account_id):
        task_id = CreateTaskUseCase(db_session).execute(
            account_id=sample_account_id, title="Оплатить счёт",
            due_kind="DATE", due_date="2027-03-15",
        )
        t = _task(db_session, task_id)
        assert t.due_date == date(2027, 3, 15)

    def test_datetime_without_date_keeps_its_time(self, db_session, sample_account_id):
        """Подстановка даты не должна ронять время — иначе теряется смысл срока."""
        task_id = CreateTaskUseCase(db_session).execute(
            account_id=sample_account_id, title="Созвон",
            due_kind="DATETIME", due_date=None, due_time="14:00",
        )
        t = _task(db_session, task_id)
        assert t.due_kind == "DATETIME"
        assert t.due_date == today_local()
        assert t.due_time is not None
        assert t.due_time.strftime("%H:%M") == "14:00"

    def test_kanban_task_also_gets_a_date(self, db_session, sample_account_id):
        """Канбан проекта зовёт тот же use case без даты — запрет и там."""
        from app.application.projects import (
            CreateProjectUseCase, CreateTaskInProjectUseCase,
        )

        project_id = CreateProjectUseCase(db_session).execute(
            account_id=sample_account_id, title="Проект",
        )
        task_id = CreateTaskInProjectUseCase(db_session).execute(
            account_id=sample_account_id,
            project_id=project_id,
            title="Задача в бэклоге",
            board_status="backlog",
        )
        t = _task(db_session, task_id)
        assert t.due_date == today_local()


class TestOldUndatedTasksAreLeftAlone:
    def test_existing_undated_task_is_not_touched(self, db_session, sample_account_id):
        """Новое правило не переписывает историю: старая задача как была."""
        old = TaskModel(
            account_id=sample_account_id, title="Старая без даты",
            status="ACTIVE", due_kind="NONE", due_date=None,
        )
        db_session.add(old)
        db_session.commit()

        CreateTaskUseCase(db_session).execute(
            account_id=sample_account_id, title="Новая",
        )

        db_session.refresh(old)
        assert old.due_kind == "NONE"
        assert old.due_date is None


class TestOneTimeEventNeedsADate:
    def _category(self, db, account_id: int) -> int:
        cat = WorkCategory(account_id=account_id, title="Личное")
        db.add(cat)
        db.commit()
        return cat.category_id

    def test_event_without_date_is_refused(self, db_session, sample_account_id):
        cat_id = self._category(db_session, sample_account_id)
        with pytest.raises(EventValidationError, match="дату"):
            CreateEventUseCase(db_session).execute(
                account_id=sample_account_id,
                title="Встреча",
                category_id=cat_id,
                occ_start_date=None,
            )

    def test_refusal_leaves_no_ghost_event(self, db_session, sample_account_id):
        """Отказ должен быть до записи в events, иначе остаётся призрак."""
        cat_id = self._category(db_session, sample_account_id)
        with pytest.raises(EventValidationError):
            CreateEventUseCase(db_session).execute(
                account_id=sample_account_id,
                title="Призрак",
                category_id=cat_id,
                occ_start_date="",
            )
        assert db_session.query(CalendarEventModel).filter(
            CalendarEventModel.title == "Призрак",
        ).count() == 0

    def test_event_with_date_still_creates_an_occurrence(self, db_session, sample_account_id):
        cat_id = self._category(db_session, sample_account_id)
        event_id = CreateEventUseCase(db_session).execute(
            account_id=sample_account_id,
            title="Встреча",
            category_id=cat_id,
            occ_start_date="2027-05-01",
        )
        occ = db_session.query(EventOccurrenceModel).filter(
            EventOccurrenceModel.event_id == event_id,
        ).all()
        assert len(occ) == 1
        assert occ[0].start_date == date(2027, 5, 1)

    def test_recurring_event_needs_no_occurrence_date(self, db_session, sample_account_id):
        """У повторяющегося события дату задаёт правило, а не вхождение."""
        cat_id = self._category(db_session, sample_account_id)
        event_id = CreateEventUseCase(db_session).execute(
            account_id=sample_account_id,
            title="Зарядка",
            category_id=cat_id,
            freq="DAILY",
            start_date="2027-05-01",
        )
        assert event_id > 0
