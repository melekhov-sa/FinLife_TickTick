"""Секреты не попадают в логи.

httpx на уровне INFO пишет полный адрес каждого запроса, а у Telegram Bot
API токен бота — часть адреса (/bot<токен>/getUpdates). Опрос идёт каждые
30 секунд, и токены обоих ботов лежали в `docker logs` открытым текстом.
"""
import logging

import pytest

import app.main  # noqa: F401 — настраивает логирование при импорте


@pytest.fixture
def root_at_info():
    """Корневой логгер — INFO, как на проде (под pytest он WARNING)."""
    root = logging.getLogger()
    old = root.level
    root.setLevel(logging.INFO)
    yield
    root.setLevel(old)


def test_http_client_request_lines_are_not_logged(root_at_info):
    for name in ("httpx", "httpcore"):
        assert not logging.getLogger(name).isEnabledFor(logging.INFO), name


def test_http_client_warnings_still_logged(root_at_info):
    assert logging.getLogger("httpx").isEnabledFor(logging.WARNING)
