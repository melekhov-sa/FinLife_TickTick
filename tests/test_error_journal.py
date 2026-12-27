"""Журнал ошибок и медленных запросов (блок 6, наблюдаемость).

До этого ошибки на iPhone не видел никто, сбои фоновых задач уходили в
docker logs, а что тормозит — было неизвестно. Теперь всё это пишется в
базу и видно в Настройках.
"""
import logging
import threading
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import JSON, create_engine, event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker

from app.infrastructure import error_journal
from app.infrastructure.db.models import ErrorEventModel, SlowRequestModel, User
from app.infrastructure.db.session import Base, get_db
from app.main import app


@pytest.fixture()
def factory(tmp_path):
    # Файл, а не SQLite в памяти: журнал пишет фоновый поток своим
    # соединением, как на проде. С базой в памяти пришлось бы делить одно
    # соединение (StaticPool) с запросом, и откат его сессии стирал
    # незакоммиченную запись журнала — тест падал через раз.
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'journal.db').as_posix()}", connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _no_fsync(dbapi_conn, _record):
        # Временный файл: без сброса на диск, иначе create_all (сотни
        # таблиц и индексов, каждая — своя транзакция) идёт секундами.
        dbapi_conn.execute("PRAGMA synchronous=OFF")
        dbapi_conn.execute("PRAGMA journal_mode=MEMORY")

    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, JSONB):
                col.type = JSON()
    Base.metadata.create_all(engine)
    error_journal._reset_for_tests()
    yield sessionmaker(bind=engine)
    error_journal._reset_for_tests()
    engine.dispose()


def _errors(factory):
    with factory() as db:
        return db.query(ErrorEventModel).order_by(ErrorEventModel.id).all()


# ── record_error ──────────────────────────────────────────────────────────

def test_error_is_written_with_its_source(factory):
    assert error_journal.record_error("frontend", "JS", "/plan", "TypeError: x", session_factory=factory)
    [row] = _errors(factory)
    assert (row.source, row.method, row.path, row.message) == ("frontend", "JS", "/plan", "TypeError: x")


def test_same_error_in_a_row_is_written_once(factory):
    for _ in range(3):
        error_journal.record_error("job", "JOB", "reminders", "boom", session_factory=factory)
    error_journal.record_error("job", "JOB", "reminders", "другая ошибка", session_factory=factory)
    assert [r.message for r in _errors(factory)] == ["boom", "другая ошибка"]


def test_journal_failure_does_not_raise():
    def broken():
        raise RuntimeError("база недоступна")
    error_journal._reset_for_tests()
    assert error_journal.record_error("backend", "GET", "/x", "e", session_factory=broken) is False


# ── сбои фоновых задач ────────────────────────────────────────────────────

def test_failed_job_lands_in_journal_and_alerts_once(factory):
    alerts = []
    log = logging.getLogger("test.scheduler.journal")
    handler = error_journal.JournalHandler(session_factory=factory, alert=lambda t, x: alerts.append(x))
    log.addHandler(handler)
    try:
        def _run_reminders(exc):
            try:
                raise exc
            except Exception:
                log.exception("Reminder dispatch job failed")

        _run_reminders(ValueError("нет связи"))
        _run_reminders(ValueError("нет связи"))  # тот же сбой — без новой строки и оповещения
        _run_reminders(KeyError("другое"))       # новый сбой той же задачи — строка, но не оповещение
    finally:
        log.removeHandler(handler)

    rows = _errors(factory)
    assert [r.source for r in rows] == ["job", "job"]
    assert rows[0].path == "reminders"
    assert "ValueError: нет связи" in rows[0].message
    assert len(alerts) == 1  # оповещение — раз в сутки на задачу


def test_warnings_are_not_journaled(factory):
    log = logging.getLogger("test.scheduler.warn")
    handler = error_journal.JournalHandler(session_factory=factory, alert=lambda t, x: None)
    log.addHandler(handler)
    try:
        log.warning("просто предупреждение")
    finally:
        log.removeHandler(handler)
    assert _errors(factory) == []


# ── медленные запросы ─────────────────────────────────────────────────────

def test_slow_request_is_written(factory):
    assert error_journal.record_slow_request("GET", "/api/v2/plan", 812, 200, session_factory=factory)
    with factory() as db:
        [row] = db.query(SlowRequestModel).all()
    assert (row.path, row.duration_ms, row.status) == ("/api/v2/plan", 812, 200)


def test_slow_request_keeps_its_breakdown(factory):
    error_journal.record_slow_request("GET", "/api/v2/dashboard", 900, 200,
                                      detail="БД 59 запр. 120 мс · прочее 780 мс",
                                      session_factory=factory)
    with factory() as db:
        [row] = db.query(SlowRequestModel).all()
    assert row.detail == "БД 59 запр. 120 мс · прочее 780 мс"


def test_breakdown_text():
    from app.infrastructure import request_stats
    assert request_stats.describe({"db_n": 59, "db_ms": 120.4}, 900) == \
        "БД 59 запр. 120 мс · прочее 780 мс"
    # База дольше общего замера (округление) — «прочее» не уходит в минус
    assert request_stats.describe({"db_n": 3, "db_ms": 601}, 600) == \
        "БД 3 запр. 601 мс · прочее 0 мс"


def test_slow_requests_have_an_hourly_cap(factory):
    with patch.object(error_journal, "SLOW_PER_HOUR_MAX", 3):
        results = [error_journal.record_slow_request("GET", "/a", 600, 200, session_factory=factory)
                   for _ in range(5)]
    assert results == [True, True, True, False, False]


# ── API ───────────────────────────────────────────────────────────────────

@pytest.fixture()
def client(factory):
    with factory() as db:
        db.add(User(id=1, email="me@example.com", is_admin=True))
        db.commit()

    def _db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    from app.api.v2 import system as system_api
    from app.api.v2.deps import get_user_id
    system_api._client_hits.clear()
    saved = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_user_id] = lambda: 1
    with patch.object(error_journal, "_default_session_factory", return_value=factory):
        yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()
    app.dependency_overrides.update(saved)


def test_client_error_is_journaled_as_frontend(client, factory):
    r = client.post("/api/v2/system/client-errors", json={
        "kind": "unhandledrejection",
        "message": "TypeError: undefined is not an object",
        "stack": "at Plan (page.tsx:10)",
        "url": "/plan?tab=today",
        "version": "abc1234",
    })
    assert r.status_code == 204
    [row] = _errors(factory)
    assert row.source == "frontend"
    assert row.method == "REJECT"
    assert row.path == "/plan?tab=today"
    assert "TypeError: undefined is not an object" in row.message
    assert "page.tsx:10" in row.message
    assert "abc1234" in row.message


def test_client_errors_are_rate_limited(client, factory):
    for i in range(40):
        client.post("/api/v2/system/client-errors", json={"kind": "error", "message": f"e{i}", "url": "/"})
    assert len(_errors(factory)) == 30


def test_client_errors_require_login(factory):
    saved = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    try:
        r = TestClient(app, raise_server_exceptions=False).post(
            "/api/v2/system/client-errors", json={"kind": "error", "message": "x"})
    finally:
        app.dependency_overrides.update(saved)
    assert r.status_code in (401, 403)


def test_errors_summary_splits_sources_and_shows_slow_paths(client, factory):
    error_journal.record_error("backend", "GET", "/api/v2/plan", "ZeroDivisionError", session_factory=factory)
    error_journal.record_error("frontend", "JS", "/plan", "TypeError", session_factory=factory)
    error_journal.record_error("job", "JOB", "reminders", "boom", session_factory=factory)
    for ms in (600, 900, 1500):
        error_journal.record_slow_request("GET", "/api/v2/plan", ms, 200, session_factory=factory)
    error_journal.record_slow_request("GET", "/api/v2/dashboard", 700, 200, session_factory=factory)

    data = client.get("/api/v2/system/errors").json()
    assert data["count_24h"] == 3
    assert data["by_source"] == {"backend": 1, "frontend": 1, "job": 1}
    assert {e["source"] for e in data["recent"]} == {"backend", "frontend", "job"}
    slow = data["slow_24h"]
    assert slow["count"] == 4
    assert slow["top"][0] == {"method": "GET", "path": "/api/v2/plan", "count": 3, "max_ms": 1500, "avg_ms": 1000}


def test_errors_summary_groups_repeated_errors(client, factory):
    # Карточка показывала три последние записи из 27 — остальные (и сбои
    # фоновых задач) было не увидеть. Теперь — все виды ошибок за сутки.
    with patch.object(error_journal, "DEDUPE_SECONDS", 0):
        for _ in range(3):
            error_journal.record_error("csp", "CSP", "/budget", "script-src ← eval", session_factory=factory)
        error_journal.record_error("job", "JOB", "reminders", "boom", session_factory=factory)
    data = client.get("/api/v2/system/errors").json()
    groups = {(g["source"], g["path"]): g for g in data["groups"]}
    assert groups[("csp", "/budget")]["count"] == 3
    assert groups[("csp", "/budget")]["message"] == "script-src ← eval"
    assert groups[("job", "reminders")]["count"] == 1
    assert all(g["last_at"] for g in data["groups"])


def test_errors_summary_lists_slowest_with_breakdown(client, factory):
    error_journal.record_slow_request("GET", "/api/v2/plan", 600, 200, session_factory=factory)
    error_journal.record_slow_request("GET", "/api/v2/dashboard", 7600, 200,
                                      detail="БД 59 запр. 300 мс · вход 7000 мс", session_factory=factory)
    data = client.get("/api/v2/system/errors").json()
    first = data["slowest"][0]
    assert (first["path"], first["duration_ms"]) == ("/api/v2/dashboard", 7600)
    assert first["detail"] == "БД 59 запр. 300 мс · вход 7000 мс"
    assert first["occurred_at"]


def test_slow_request_breakdown_counts_db_queries(client, factory):
    with patch.object(error_journal, "SLOW_REQUEST_MS", -1):
        client.get("/api/v2/system/errors")
    error_journal.drain()
    with factory() as db:
        rows = db.query(SlowRequestModel).filter(SlowRequestModel.path == "/api/v2/system/errors").all()
    assert rows and rows[0].detail and rows[0].detail.startswith("БД ")
    n = int(rows[0].detail.split()[1])
    assert n >= 3  # ручка журнала сама делает несколько запросов


def test_slow_request_is_recorded_by_route_template(client, factory):
    # Путь — шаблон маршрута, а не конкретный адрес: иначе /share/abc и
    # /share/xyz считались бы разными «медленными местами».
    with patch.object(error_journal, "SLOW_REQUEST_MS", -1):
        client.get("/api/v2/share/some-slug")
    error_journal.drain()
    with factory() as db:
        paths = [r.path for r in db.query(SlowRequestModel).all()]
    assert paths == ["/api/v2/share/{slug}"]


def test_response_does_not_wait_for_the_journal(client, factory):
    # Журнал пишется своим соединением с базой, а запрос держит своё, пока
    # ответ не отправлен. Если ответ ждёт журнал — у запроса два соединения
    # сразу, и пачка запросов при открытии приложения выбирала весь пул:
    # 15 держали по соединению и ждали шестнадцатое (27.12, «QueuePool limit
    # of size 5 overflow 10 reached»). Ответ уходит, не дожидаясь записи.
    gate = threading.Event()
    real = error_journal.record_slow_request

    def blocked_record(*args, **kwargs):
        gate.wait(10)
        return real(*args, **kwargs)

    answered = threading.Event()
    with patch.object(error_journal, "SLOW_REQUEST_MS", -1), \
         patch.object(error_journal, "record_slow_request", side_effect=blocked_record):
        worker = threading.Thread(target=lambda: (client.get("/api/v2/system/version"), answered.set()))
        worker.start()
        in_time = answered.wait(5)
        gate.set()
        worker.join(10)
        error_journal.drain()
    assert in_time, "ответ ждал записи в журнал"
    with factory() as db:
        assert db.query(SlowRequestModel).filter(SlowRequestModel.path == "/api/v2/system/version").count() == 1


def test_unhandled_backend_error_is_journaled(client, factory):
    with patch("app.api.v2.system.get_settings", side_effect=ZeroDivisionError("boom")):
        r = client.get("/api/v2/system/version")
    assert r.status_code == 500
    error_journal.drain()
    [row] = _errors(factory)
    assert (row.source, row.method, row.path) == ("backend", "GET", "/api/v2/system/version")
    assert "ZeroDivisionError: boom" in row.message


@pytest.mark.parametrize("url, rel, expected", [
    ("/api/v2/share/abc", "/share/{slug}", "/api/v2/share/{slug}"),          # вложенный роутер
    ("/api/v2/share/abc", "/api/v2/share/{slug}", "/api/v2/share/{slug}"),   # плоский (старый FastAPI)
    ("/health", "/health", "/health"),
    ("/api/v2/tasks", "", "/api/v2/tasks"),                                  # @router.get("")
    ("/api/v2/nope", None, "/api/v2/nope"),                                  # 404 — маршрута нет
])
def test_route_template(url, rel, expected):
    class R:
        path = rel
    scope = {"path": url, "route": R() if rel is not None else None}
    assert error_journal.route_template(scope) == expected


# ── отчёты CSP ────────────────────────────────────────────────────────────

def test_csp_report_is_journaled_without_login(factory):
    from app.api.v2 import rate_limit
    rate_limit._reset_for_tests()
    saved = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    try:
        with patch.object(error_journal, "_default_session_factory", return_value=factory):
            r = TestClient(app).post(
                "/api/v2/system/csp-report",
                content=b'{"csp-report": {"document-uri": "https://centricore.ru/plan?x=1",'
                        b' "effective-directive": "script-src-elem",'
                        b' "blocked-uri": "https://evil.example/x.js",'
                        b' "source-file": "https://centricore.ru/plan", "line-number": 3}}',
                headers={"Content-Type": "application/csp-report"},
            )
    finally:
        app.dependency_overrides.update(saved)
    assert r.status_code == 204
    [row] = _errors(factory)
    assert (row.source, row.method, row.path) == ("csp", "CSP", "/plan")
    assert row.message == "script-src-elem ← https://evil.example/x.js (https://centricore.ru/plan:3)"


def test_garbage_csp_report_is_ignored(factory):
    saved = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    try:
        with patch.object(error_journal, "_default_session_factory", return_value=factory):
            r = TestClient(app).post("/api/v2/system/csp-report", content=b"not json",
                                     headers={"Content-Type": "application/csp-report"})
    finally:
        app.dependency_overrides.update(saved)
    assert r.status_code == 204
    assert _errors(factory) == []
