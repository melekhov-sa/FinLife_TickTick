"""
Пакетная догрузка объектов по id в словарь-кэш.

План и дашборд кэшируют шаблоны, привычки и события по id, но при промахе
ходили в базу за каждым отдельно — по запросу на каждое дело при каждом
открытии экрана. prefetch_into перед циклом догружает все недостающие id
одним IN-запросом.
"""
from sqlalchemy.orm import Session


def prefetch_into(db: Session, cache: dict, model, id_col, ids) -> None:
    """Догрузить в кэш одним запросом все ещё не загруженные объекты по id.

    Отсутствующие в базе id кладём как None — ровно как делал поштучный
    .first(), так что поштучный путь в вызывающем коде остаётся запасным
    и ведёт себя так же.
    """
    missing = {i for i in ids if i is not None and i not in cache}
    if not missing:
        return
    for obj in db.query(model).filter(id_col.in_(missing)).all():
        cache[getattr(obj, id_col.key)] = obj
    for i in missing:
        cache.setdefault(i, None)
