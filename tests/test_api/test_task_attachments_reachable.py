"""Вложения к задачам остаются доступными после удаления страницы «Задачи».

Прикрепить файл к задаче можно было только там. Страницу убрали, блок
файлов переехал в окно записи «Плана» — а эндпоинты должны остаться на
месте, иначе окно откроется с пустым разделом «Файлы».
"""
from app.api.v2 import router
from tests.routes_helper import flat_routes


def _paths() -> set[str]:
    paths = {r.path or "" for r in flat_routes(router.routes)}
    assert len(paths) > 200, "сломан обход маршрутов — тест проверял бы пустоту"
    return paths


class TestAttachmentEndpoints:
    def test_task_attachment_routes_are_registered(self):
        paths = _paths()
        assert any("attachments" in p and "tasks" in p for p in paths)

    def test_the_removed_pages_left_no_routes_behind(self):
        """Роутеры удалённых разделов больше не отвечают."""
        paths = _paths()
        for dead in ("/api/v2/projects", "/api/v2/knowledge",
                     "/api/v2/strategy", "/api/v2/efficiency"):
            assert not any(p.startswith(dead) for p in paths), dead
