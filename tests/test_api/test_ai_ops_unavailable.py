"""ИИ-разбор операций: OpenAI недоступен — понятная причина, а не 500."""
from unittest.mock import patch

import pytest

from tests.api_sweep import ApiClient


@pytest.fixture
def api(db_session):
    with ApiClient(db_session) as client:  # сеть в ApiClient закрыта
        yield client


def test_openai_down_gives_reason_not_crash(api):
    with patch("app.api.v2.ai_ops.get_openai_key", return_value="sk-test"):
        r = api.post("/ai-ops/parse", {"text": "кофе 250"})

    assert r.status_code == 200, r.text
    body = r.json()
    assert body["proposals"] == []
    assert "недоступен" in body["error"]
