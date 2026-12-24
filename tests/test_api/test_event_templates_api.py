"""Шаблоны событий, карточка события и его повторение — через модели ответа.

Список шаблонов раньше искал ближайшую дату отдельным запросом на каждое
событие; теперь одним запросом — проверяем и цифры, и что число запросов не
растёт с числом событий.
"""

from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.infrastructure.db.models import WorkCategory
from app.infrastructure.db.session import get_db
from app.main import app
from app.utils import clock

ACCT = 1
NOW = datetime(2027, 3, 10, 9, 0, tzinfo=timezone.utc)  # среда, 12:00 по Москве


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    with patch("app.api.v2.events.get_user_id", return_value=ACCT), \
            patch.object(clock, "now_utc", return_value=NOW):
        yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def category(db_session):
    cat = WorkCategory(account_id=ACCT, title="Спорт", emoji="🏓", is_archived=False)
    db_session.add(cat)
    db_session.flush()
    return cat.category_id


def _create(client, **body):
    resp = client.post("/api/v2/events", json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()["event_id"] if "event_id" in resp.json() else resp.json()["id"]


def test_templates_page(client, category):
    weekly = _create(client, title="Теннис", start_date="2027-03-08", start_time="19:00",
                     category_id=category, freq="weekly", rec_weekdays="MO,TH")
    once = _create(client, title="Врач", start_date="2027-03-20", category_id=category)
    past = _create(client, title="Было", start_date="2027-01-05", category_id=category)

    resp = client.get("/api/v2/event-templates")
    assert resp.status_code == 200, resp.text
    rows = {r["event_id"]: r for r in resp.json()}

    assert rows[weekly]["freq"] == "WEEKLY"
    assert rows[weekly]["freq_label"] == "еженедельно · Пн, Чт"
    assert rows[weekly]["next_date"] == "2027-03-11"   # ближайший четверг
    assert rows[weekly]["category_emoji"] == "🏓"
    assert rows[once]["freq_label"] == "однократно"
    assert rows[once]["next_date"] == "2027-03-20"
    assert rows[past]["next_date"] is None
    assert rows[once]["completion_mode"] in ("end_of_day", "at_event_end", "manual")


def test_event_card_and_recurrence(client, category):
    weekly = _create(client, title="Теннис", start_date="2027-03-08", start_time="19:00",
                     category_id=category, freq="weekly", rec_weekdays="MO,TH")
    once = _create(client, title="Врач", start_date="2027-03-20", category_id=category)

    card = client.get(f"/api/v2/events/{weekly}")
    assert card.status_code == 200, card.text
    assert card.json()["category_title"] == "Спорт"
    assert card.json()["is_active"] is True

    rec = client.get(f"/api/v2/events/{weekly}/recurrence")
    assert rec.status_code == 200, rec.text
    assert rec.json()["freq"] == "weekly"
    assert rec.json()["rec_weekdays"] == "MO,TH"

    none = client.get(f"/api/v2/events/{once}/recurrence").json()
    assert set(none.values()) == {None}

    assert client.get("/api/v2/events/999999").status_code == 404


def test_templates_query_count_does_not_grow(client, category, db_session):
    def selects():
        n = 0

        def before(_c, _cur, statement, *_a, **_kw):
            nonlocal n
            if statement.lstrip().upper().startswith("SELECT"):
                n += 1

        engine = db_session.get_bind()
        event.listen(engine, "before_cursor_execute", before)
        try:
            assert client.get("/api/v2/event-templates").status_code == 200
        finally:
            event.remove(engine, "before_cursor_execute", before)
        return n

    for i in range(2):
        _create(client, title=f"Событие {i}", start_date="2027-03-20", category_id=category)
    few = selects()
    for i in range(15):
        _create(client, title=f"Ещё {i}", start_date="2027-04-01", category_id=category)
    many = selects()
    assert many == few, f"запросов стало {many} вместо {few}"
