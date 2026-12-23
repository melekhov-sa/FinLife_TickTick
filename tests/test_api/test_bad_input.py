"""Кривой ввод — понятный отказ (4xx), а не падение сервера (500).

Каждая ручка /api/v2 получает запросы, где испорчено одно поле тела или
один параметр: пустая строка, текст вместо числа, 5000 символов, −1,
число за пределами integer, мусор вместо всего тела. Основа запроса —
правдоподобная, на заполненном аккаунте. Часть ошибок (длина строки,
переполнение integer) бывает только на Postgres — их ловит CI-джоб
«Тесты бэкенда на Postgres».
"""
import logging

import pytest

from tests.api_sweep import ApiClient, bad_requests, seed_account, server_error_text


@pytest.fixture
def api(db_session):
    with ApiClient(db_session) as client:
        yield client


def test_bad_input_gets_clear_refusal_not_crash(api, caplog):
    caplog.set_level(logging.ERROR, logger="app.main")
    ids = seed_account(api, "Проверка")
    requests = bad_requests(ids)
    assert len(requests) > 500, f"проверять почти нечего: {len(requests)} запросов"

    crashed = {}
    for method, template, url, params, body, what in requests:
        caplog.clear()
        r = api.client.request(method, url, params=params, json=body)
        if r.status_code >= 500:
            error = server_error_text(caplog, url, method)
            crashed.setdefault((method, template, error), []).append(what)

    lines = [f"{m} {t} [{', '.join(w[:4])}{' …' if len(w) > 4 else ''}] — {e}"
             for (m, t, e), w in sorted(crashed.items())]
    assert not lines, f"упали на кривом вводе ({len(lines)}):\n" + "\n".join(lines)
