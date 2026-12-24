"""Общее для тестов application-слоя."""

import pytest

from app.api.v2.budget import BudgetMatrixOut, jsonable_matrix
from app.application.budget_matrix import BudgetMatrixService


def _lost_keys(sent, kept, path="матрица"):
    """Ключи, которые есть в ответе сервиса, но пропадут после модели ответа."""
    lost = []
    if isinstance(sent, dict) and isinstance(kept, dict):
        for key, value in sent.items():
            if key not in kept:
                lost.append(f"{path}.{key}")
            else:
                lost += _lost_keys(value, kept[key], f"{path}.{key}")
    elif isinstance(sent, list) and isinstance(kept, list):
        for i, (a, b) in enumerate(zip(sent, kept, strict=True)):
            lost += _lost_keys(a, b, f"{path}[{i}]")
    return lost


@pytest.fixture(autouse=True)
def _matrix_fits_its_response_model(monkeypatch):
    """Каждая матрица из тестов бюджета должна целиком проходить модель ручки.

    Тестов на сервис матрицы полторы сотни, и в них есть все виды строк:
    группы статей, долги, цели, снятия, «Прочие», плановые без суммы. Страж
    ловит обе беды: форму, которую модель не примет (500 на странице), и поле,
    которое модель молча вырежет из ответа (сайт его просто не увидит).
    """
    original = BudgetMatrixService.build

    def build_and_check(self, *args, **kwargs):
        view = original(self, *args, **kwargs)
        sent = jsonable_matrix(view)
        kept = BudgetMatrixOut.model_validate(sent).model_dump()
        lost = _lost_keys(sent, kept)
        assert not lost, f"Модель ответа матрицы вырезает поля: {lost[:5]}"
        return view

    monkeypatch.setattr(BudgetMatrixService, "build", build_and_check)
