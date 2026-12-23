"""
Единые часы приложения.

«Сегодня» и «сейчас» для пользователя считаются в его часовом поясе
(settings.TIMEZONE), а не по часам сервера. Контейнер живёт в UTC, и
date.today() с 00:00 до 03:00 по Москве возвращает вчерашний день — так
разные экраны оказывались в разных сутках.

Правила:
- календарная дата пользователя — today_local();
- момент времени для записи в базу — now_utc() (aware);
- «всё, что случилось в такой-то день» по колонке timestamptz —
  local_day_bounds(day): полуоткрытый интервал [start, end) в UTC.

Тесты подменяют now_utc — остальные функции берут время только через неё.
"""
import re
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

from sqlalchemy import Date
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.functions import FunctionElement

from app.config import get_settings

_TZ_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_+\-]*(/[A-Za-z0-9_+\-]+)*")


@lru_cache(maxsize=4)
def _zone(name: str) -> ZoneInfo:
    return ZoneInfo(name)


def app_tz() -> ZoneInfo:
    """Часовой пояс пользователя из настроек."""
    return _zone(get_settings().TIMEZONE)


def now_utc() -> datetime:
    """Текущий момент, aware, UTC. Единственный источник времени."""
    return datetime.now(timezone.utc)


def now_local() -> datetime:
    """Текущий момент в часовом поясе пользователя, aware."""
    return now_utc().astimezone(app_tz())


def today_local() -> date:
    """Сегодняшняя дата для пользователя."""
    return now_local().date()


def as_utc(moment: datetime) -> datetime:
    """Момент из базы как aware UTC — чтобы сравнивать и вычитать с now_utc().

    naive считаем UTC (SQLite, старые записи), aware переводим в UTC.
    """
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def from_user_input(moment: datetime) -> datetime:
    """Время, которое ввёл человек («19:28» в форме), как aware.

    Без пояса — это часы пользователя (пояс приложения), а не UTC: иначе
    операция встаёт на 3 часа позже, а 31.12 в 23:30 уезжает в январь.
    С поясом — как есть. Не путать с as_utc: там naive — из базы, это UTC.
    """
    if moment.tzinfo is None:
        return moment.replace(tzinfo=app_tz())
    return moment


def local_date_of(moment: datetime | None) -> date | None:
    """Календарная дата пользователя для момента из базы.

    naive считаем UTC: так их отдаёт SQLite и так писались старые записи
    (datetime.utcnow()). Postgres для timestamptz отдаёт aware.
    """
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(app_tz()).date()


def local_midnight(day: date) -> datetime:
    """Полночь пользователя в день day, aware UTC — граница периода в запросе.

    Не datetime(y, m, d): время без пояса база читает как UTC, и «1 января»
    начиналось в 03:00 по Москве — первые три часа месяца уходили в прошлый.
    """
    return datetime.combine(day, time.min, tzinfo=app_tz()).astimezone(timezone.utc)


def local_day_bounds(day: date) -> tuple[datetime, datetime]:
    """Границы суток пользователя в UTC: [полночь day, полночь day+1)."""
    return local_midnight(day), local_midnight(day + timedelta(days=1))


class local_date(FunctionElement):
    """SQL: календарная дата пользователя для timestamptz-колонки.

    Замена func.date(column) для группировки по дням: та берёт дату по
    поясу сессии БД (UTC). Postgres: date(timezone('<пояс>', column)).
    SQLite (только тесты): date(column, '+N hours') — значения там naive UTC.
    """
    type = Date()
    inherit_cache = True
    name = "local_date"


def _tz_literal() -> str:
    name = get_settings().TIMEZONE
    # имя пояса вставляется в SQL литералом (параметр сломал бы GROUP BY:
    # у SELECT и GROUP BY оказались бы разные $n) — пропускаем только
    # то, что может быть именем пояса IANA
    if not _TZ_NAME.fullmatch(name):
        raise ValueError(f"Недопустимое имя часового пояса: {name!r}")
    return name


@compiles(local_date, "postgresql")
def _local_date_pg(element, compiler, **kw):
    (column,) = element.clauses
    return f"date(timezone('{_tz_literal()}', {compiler.process(column, **kw)}))"


@compiles(local_date)
def _local_date_default(element, compiler, **kw):
    (column,) = element.clauses
    offset = now_utc().astimezone(app_tz()).utcoffset() or timedelta(0)
    hours = int(offset.total_seconds() // 3600)
    return f"date({compiler.process(column, **kw)}, '{hours:+d} hours')"


def on_local_day(column, day: date):
    """SQL-условие: значение timestamptz-колонки попадает в сутки day.

    Замена func.date(column) == day — та брала дату по поясу сессии БД
    (UTC), и ночные записи уезжали во вчера. Диапазон к тому же может
    использовать индекс по колонке.
    """
    from sqlalchemy import and_

    start, end = local_day_bounds(day)
    return and_(column >= start, column < end)
