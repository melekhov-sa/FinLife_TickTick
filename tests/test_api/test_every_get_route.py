"""Ни один экран не падает: каждый GET-адрес API — на пустом и на заполненном аккаунте.

23.12 нашлись два экрана аналитики, которые падали на каждом запросе
(HabitModel.id вместо habit_id), — и никто этого не видел. Этот страж
обходит все GET /api/v2 (список берётся из самого приложения, новые адреса
попадают сюда сами) под настоящей авторизацией админа и требует: не 500.

4xx — нормально: 404 на несуществующий объект, 403 на чужое, 422 на кривой
параметр. Ручки внешних сервисов получают закрытую сеть и тоже не должны
падать. На Postgres (CI) тест идёт вместе с остальными на db_session.
"""
import logging

import pytest

from tests.api_sweep import ADMIN, MISSING, ApiClient, get_requests, seed_account, server_error_text


@pytest.fixture
def api(db_session):
    with ApiClient(db_session) as client:
        yield client.as_user(ADMIN)


def _failures(api, ids, caplog) -> list[str]:
    caplog.set_level(logging.ERROR, logger="app.main")
    failed = []
    for _template, url, params in get_requests(ids):
        r = api.get(url, params)
        if r.status_code >= 500:
            failed.append(f"{r.status_code} GET {url} — {server_error_text(caplog, url)}")
    return failed


def test_every_screen_opens_on_empty_account(api, caplog):
    failed = _failures(api, MISSING, caplog)
    assert not failed, "упали адреса:\n" + "\n".join(failed)


def test_every_screen_opens_on_filled_account(api, caplog):
    ids = seed_account(api, "Проверка")
    failed = _failures(api, ids, caplog)
    assert not failed, "упали адреса:\n" + "\n".join(failed)


def test_sweep_sees_the_whole_api():
    """Страж не должен молча проверять ноль адресов (как было бы с app.routes)."""
    assert len(get_requests(MISSING)) > 80
