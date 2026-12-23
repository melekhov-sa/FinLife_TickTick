"""Пользователи не видят и не трогают данные друг друга.

Пользователей 11: владелец (админ) и 10 доверенных людей, у каждого свои
данные — изоляция по account_id в каждом запросе. Страж проверяет это
по всему API разом, а не ручку за ручкой (список адресов берётся из самого
приложения — новые ручки попадают под проверку сами):

1. Чтение. Владелец заполняет аккаунт, в каждом названии — метка. Другой
   пользователь обходит все GET /api/v2 — с id чужих объектов в пути и
   поиском по метке. Метка не должна встретиться ни в одном ответе.
2. Изменение. Другой пользователь бьёт по каждой изменяющей ручке
   (POST/PUT/PATCH/DELETE с id в пути) чужими id: удалить, выполнить,
   дублировать, переименовать во «ВЗЛОМ». После этого данные владельца
   прежние, «ВЗЛОМ» нигде, и у второго не появилось чужого (копии).
"""
import json
import logging

import pytest

from tests.api_sweep import (
    ADMIN, HACK, OTHER, ApiClient, get_requests, seed_account, server_error_text, write_requests,
)

OWNER_MARK = "СЕКРЕТ-А"
OTHER_MARK = "СЕКРЕТ-Б"

# Контроль: здесь владелец свою метку видит. Иначе проверка чтения ничего
# не доказывала бы — метки нет и у самого владельца.
CONTROL = [
    "/api/v2/wallets", "/api/v2/transactions", "/api/v2/tasks", "/api/v2/habits",
    "/api/v2/subscriptions", "/api/v2/events", "/api/v2/goals", "/api/v2/lists",
    "/api/v2/debts", "/api/v2/contacts", "/api/v2/documents", "/api/v2/maintenance",
    "/api/v2/media", "/api/v2/collection/items", "/api/v2/counters", "/api/v2/planned-ops",
    "/api/v2/body-metrics", "/api/v2/cashback/categories", "/api/v2/fin-categories",
]


@pytest.fixture
def api(db_session):
    with ApiClient(db_session) as client:
        yield client


def _text(r) -> str:
    """Тело ответа как текст; JSON — раскодированный: в экранированном
    («\\u0421…») метку не найти, и утечка прошла бы незамеченной."""
    try:
        return json.dumps(r.json(), ensure_ascii=False, sort_keys=True)
    except ValueError:
        return r.text


def _read_all(api, ids, q="СЕКРЕТ") -> dict[str, tuple[int, str]]:
    out = {}
    for _template, url, params in get_requests(ids, q):
        r = api.get(url, params)
        out[url] = (r.status_code, _text(r))
    return out


def _leaks(responses: dict, mark: str) -> list[str]:
    return [f"{status} GET {url}" for url, (status, text) in responses.items() if mark in text]


@pytest.mark.parametrize(("owner", "reader", "mark"), [
    (ADMIN, OTHER, OWNER_MARK),   # доверенный человек не видит данных владельца
    (OTHER, ADMIN, OTHER_MARK),   # и админ не видит чужих данных на обычных экранах
])
def test_user_sees_nothing_of_another_user(api, owner, reader, mark):
    ids = seed_account(api.as_user(owner), mark)
    own = _read_all(api, ids)
    blind = [url for url in CONTROL if mark not in own[url][1]]
    assert not blind, f"контроль: владелец не видит своей метки в {blind}"

    leaks = _leaks(_read_all(api.as_user(reader), ids), mark)

    assert not leaks, "чужие данные видны:\n" + "\n".join(leaks)


def test_other_user_cannot_change_owner_data(api, caplog):
    caplog.set_level(logging.ERROR, logger="app.main")
    ids = seed_account(api.as_user(ADMIN), OWNER_MARK)
    first, before = _read_all(api, ids), _read_all(api, ids)
    # Ответы, которые меняются сами по себе между двумя чтениями, не сравниваем
    stable = [url for url, resp in before.items() if resp == first[url] and resp[0] == 200]
    assert len(stable) > 50, f"сравнивать почти нечего: стабильных ответов {len(stable)}"

    api.as_user(OTHER)
    crashed, accepted = [], []
    for method, template, url, body in write_requests(ids):
        r = api.client.request(method, url, json=body)
        if r.status_code >= 500:
            crashed.append(f"{r.status_code} {method} {url} — {server_error_text(caplog, url, method)}")
        elif r.status_code < 300:
            accepted.append(f"{r.status_code} {method} {template}")
    copies = _leaks(_read_all(api, ids), OWNER_MARK)

    after = _read_all(api.as_user(ADMIN), ids)
    changed = [url for url in stable if after[url] != before[url]]
    hacked = [url for url, (_status, text) in after.items() if HACK in text]

    report = (
        "\nизменились данные владельца:\n" + "\n".join(changed)
        + "\n«ВЗЛОМ» у владельца:\n" + "\n".join(hacked)
        + "\nу второго появилось чужое:\n" + "\n".join(copies)
        + "\nручки ответили успехом на чужой id:\n" + "\n".join(accepted)
    )
    assert not (changed or hacked or copies), report
    assert not crashed, "упали на чужом id:\n" + "\n".join(crashed)
