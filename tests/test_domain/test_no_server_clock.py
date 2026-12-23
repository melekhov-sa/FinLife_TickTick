"""
Страж: время берётся только через app/utils/clock.py.

Сервер живёт в UTC, пользователь — в Москве. date.today(), datetime.now()
без пояса и func.date(timestamptz) дают дату по часам сервера, и с 00:00
до 03:00 по Москве экраны расходятся на сутки. Чтобы это не вернулось,
тест падает на любом новом таком вызове.

Если тест упал на твоей правке — бери:
- today_local()        вместо date.today()
- now_local()          вместо datetime.now(), datetime.now(ZoneInfo(...)), datetime.now(MSK)
- now_utc()            для момента, который пишется в базу
- on_local_day(col, d) вместо func.date(col) == d
- local_date_of(dt)    вместо dt.date() для значения timestamptz из базы
- app_tz()             вместо timezone(timedelta(hours=3))
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

BACKEND_RULES = [
    # и псевдонимы: _date.today(), date_type.today(), datetime.today()
    (r"\b\w*date\w*\.today\(\)", "date.today() → today_local()"),
    (r"datetime\.now\(\s*\)", "datetime.now() без пояса → now_local() / now_utc()"),
    # datetime.now(timezone.utc) — честный UTC-момент, его не трогаем
    (r"datetime\.now\((?:tz=)?(?:ZoneInfo|MSK\b|tz\)|timezone\(timedelta)", "datetime.now(<пояс>) → now_local()"),
    (r"timezone\(\s*timedelta\(\s*hours\s*=\s*3\s*\)\s*\)", "зашитый +3 → app_tz()"),
    (r"func\.date\(", "func.date(timestamptz) — дата по UTC → on_local_day() / local_date()"),
    (r"completed_at\.date\(\)", "completed_at.date() — дата по UTC → local_date_of()"),
]

# Файлы, которые не проверяем, — с причиной.
BACKEND_SKIP = {
    "app/utils/clock.py": "сам модуль часов",
}
BACKEND_SKIP_DIRS: tuple[str, ...] = ()

# Время операций (TransactionFeed.occurred_at) чинится отдельно, вместе с
# исправлением уже сохранённых данных (шаг 2б): в базе сейчас две разные
# записи времени, и перевод отчётов на московские сутки без правки данных
# сдвинул бы часть операций. Здесь — точные строки, которые ждут 2б.
PENDING_2B = {
    ("app/application/analytics.py", "func.date(TransactionFeed.occurred_at)"),
}

FRONTEND_RULES = [
    (r"toISOString\(\)\s*\.\s*(slice\(\s*0\s*,\s*10\s*\)|split\(\s*['\"]T['\"]\s*\)|substring\(\s*0\s*,\s*10\s*\))",
     "toISOString().slice(0, 10) — дата по UTC → todayISO() / toISODate()"),
]
FRONTEND_DIRS = ("frontend/app", "frontend/components", "frontend/hooks", "frontend/lib")


def _violations(files, rules, skip_line=lambda rel, line: False):
    found = []
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if path.suffix == ".py":
                code = line.split("#", 1)[0]
            else:
                # комментарии TS: строки блока /** … */ и хвост после //
                stripped = line.lstrip()
                if stripped.startswith(("*", "/*")):
                    continue
                code = line.split("//", 1)[0]
            for pattern, hint in rules:
                if re.search(pattern, code) and not skip_line(rel, code):
                    found.append(f"{rel}:{no}: {hint}\n    {line.strip()}")
    return found


def test_backend_takes_time_only_from_clock():
    files = [
        p for p in (ROOT / "app").rglob("*.py")
        if p.relative_to(ROOT).as_posix() not in BACKEND_SKIP
        and not p.relative_to(ROOT).as_posix().startswith(BACKEND_SKIP_DIRS)
    ]

    def pending(rel, code):
        return any(rel == f and frag in code for f, frag in PENDING_2B)

    found = _violations(files, BACKEND_RULES, pending)
    assert not found, "Время в обход app/utils/clock.py:\n" + "\n".join(found)


def test_frontend_does_not_take_date_from_utc():
    files = [
        p for d in FRONTEND_DIRS for p in (ROOT / d).rglob("*")
        if p.suffix in (".ts", ".tsx") and "node_modules" not in p.parts
    ]
    found = _violations(files, FRONTEND_RULES)
    assert not found, "Дата по UTC во фронте:\n" + "\n".join(found)


# Тесты, сравнивающие «сегодня» приложения с date.today() машины, падают
# всякий раз, когда часы машины и Москва живут в разных сутках: каждый
# вечер в CI (UTC, с 21:00) и днём на машине с поясом западнее Москвы.
# Так 23.12.2026 разом упали 9 тестов. В тестах «сегодня» — тоже today_local().
TESTS_RULES = [
    (r"\b\w*date\w*\.today\(\)", "date.today() в тесте → today_local() (как в приложении)"),
]
TESTS_SKIP = {"tests/test_domain/test_clock.py", "tests/test_domain/test_no_server_clock.py"}


def test_tests_take_today_from_clock_too():
    files = [
        p for p in (ROOT / "tests").rglob("*.py")
        if p.relative_to(ROOT).as_posix() not in TESTS_SKIP
    ]
    found = _violations(files, TESTS_RULES)
    assert not found, "«Сегодня» по часам машины в тестах:\n" + "\n".join(found)
