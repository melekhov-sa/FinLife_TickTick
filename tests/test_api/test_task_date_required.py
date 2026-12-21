"""
PATCH /api/v2/tasks/{id} — дату можно поменять, но не снять.

Без этого запрет на создание задач без даты обходился бы в два клика:
создал с датой, стёр дату. Задачи, заведённые до правила, под запрет не
попадают — у них снимать уже нечего, и правка названия не должна
упираться в 400.
"""
import pytest
from datetime import date
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, JSON
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import JSONB
from unittest.mock import patch

from app.main import app
from app.infrastructure.db.session import Base, get_db
from app.infrastructure.db.models import TaskModel

ACCT = 1


@pytest.fixture(scope="module")
def engine():
    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine):
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()


@pytest.fixture()
def client(db):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.tasks.get_user_id", return_value=ACCT):
        yield TestClient(app)
    app.dependency_overrides.clear()


def _make_task(db, title: str, due: date | None) -> TaskModel:
    t = TaskModel(
        account_id=ACCT,
        title=title,
        status="ACTIVE",
        due_kind="DATE" if due else "NONE",
        due_date=due,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


class TestDateCannotBeCleared:
    def test_clearing_a_date_is_refused(self, client, db):
        t = _make_task(db, "С датой", date(2027, 3, 15))

        res = client.patch(f"/api/v2/tasks/{t.task_id}", json={"due_date": None})

        assert res.status_code == 400
        assert "дата" in res.json()["detail"].lower()

    def test_refused_request_leaves_the_date_in_place(self, client, db):
        t = _make_task(db, "С датой", date(2027, 3, 15))

        client.patch(f"/api/v2/tasks/{t.task_id}", json={"due_date": None})

        db.refresh(t)
        assert t.due_date == date(2027, 3, 15)
        assert t.due_kind == "DATE"

    def test_empty_string_is_refused_too(self, client, db):
        """Фронт может прислать пустую строку вместо null — та же дыра."""
        t = _make_task(db, "С датой", date(2027, 3, 15))

        res = client.patch(f"/api/v2/tasks/{t.task_id}", json={"due_date": ""})

        assert res.status_code == 400
        db.refresh(t)
        assert t.due_date == date(2027, 3, 15)


class TestDateCanStillBeChanged:
    def test_moving_the_date_works(self, client, db):
        t = _make_task(db, "С датой", date(2027, 3, 15))

        res = client.patch(f"/api/v2/tasks/{t.task_id}", json={"due_date": "2027-04-01"})

        assert res.status_code == 200
        db.refresh(t)
        assert t.due_date == date(2027, 4, 1)

    def test_editing_other_fields_is_unaffected(self, client, db):
        t = _make_task(db, "С датой", date(2027, 3, 15))

        res = client.patch(f"/api/v2/tasks/{t.task_id}", json={"title": "Новое название"})

        assert res.status_code == 200
        db.refresh(t)
        assert t.title == "Новое название"
        assert t.due_date == date(2027, 3, 15)


class TestOldUndatedTasksStayEditable:
    def test_undated_task_accepts_a_null_date_without_error(self, client, db):
        """Старая задача без даты: снимать нечего, 400 был бы на пустом месте."""
        t = _make_task(db, "Старая без даты", None)

        res = client.patch(f"/api/v2/tasks/{t.task_id}", json={"due_date": None})

        assert res.status_code == 200
        db.refresh(t)
        assert t.due_date is None

    def test_undated_task_can_be_given_a_date(self, client, db):
        t = _make_task(db, "Старая без даты", None)

        res = client.patch(f"/api/v2/tasks/{t.task_id}", json={"due_date": "2027-04-01"})

        assert res.status_code == 200
        db.refresh(t)
        assert t.due_date == date(2027, 4, 1)
        assert t.due_kind == "DATE"
