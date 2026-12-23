"""Системные категории дел получают номер тем же генератором, что и обычные.

Обычные категории нумеруются вручную (номер в событии), а «Кино», «Отпуск»
и «День рождения» создавались последовательностью Postgres. Она не знает
номеров из журнала и выдавала занятый: премьера в медиалоге падала с 500,
а «Отпуск» молча не создавался. На SQLite не воспроизводится (там номер —
максимум + 1) — ловит прогон на Postgres в CI.
"""
from app.application.media_schedule import CINEMA_TITLE, get_or_create_cinema_category
from app.application.work_categories import CreateWorkCategoryUseCase
from app.infrastructure.db.models import WorkCategory

ACC = 9


def test_cinema_category_after_journal_categories(db_session):
    first = CreateWorkCategoryUseCase(db_session).execute(account_id=ACC, title="Дом")

    cinema = get_or_create_cinema_category(db_session, ACC)
    after = CreateWorkCategoryUseCase(db_session).execute(account_id=ACC, title="Работа")

    assert len({first, cinema, after}) == 3
    assert get_or_create_cinema_category(db_session, ACC) == cinema  # повторно — та же
    titles = {c.title for c in db_session.query(WorkCategory).filter(WorkCategory.account_id == ACC)}
    assert titles == {"Дом", "Работа", CINEMA_TITLE}
