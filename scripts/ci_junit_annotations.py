"""Упавшие тесты из JUnit-отчёта pytest — в аннотации GitHub Actions.

Логи CI доступны только администраторам репозитория, а аннотации видны
всем: на странице запуска и через открытый API (check-runs/annotations).
GitHub показывает не больше 10 ошибок на шаг, поэтому падения
группируются по нескольку в одной аннотации — видны все.

Запуск: python scripts/ci_junit_annotations.py report.xml [заголовок]
        python scripts/ci_junit_annotations.py --log server.log [заголовок]
        (хвост лога одной аннотацией — что ответил сервер, когда упало)
"""
import sys
import xml.etree.ElementTree as ET

MAX_ANNOTATIONS = 10
MSG_LIMIT = 600  # символов на одно падение


def _escape(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_prop(text: str) -> str:
    """Значение свойства (title=): ещё и двоеточие с запятой."""
    return _escape(text).replace(":", "%3A").replace(",", "%2C")


LOG_TAIL_LINES = 60


def log_tail(path: str, title: str) -> int:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            tail = f.readlines()[-LOG_TAIL_LINES:]
    except OSError as exc:
        tail = [f"лог не прочитан: {exc}"]
    text = "".join(tail).strip()[-6000:] or "(пусто)"
    print(f"::error title={_escape_prop(title)}::{_escape(text)}")
    return 0


def main() -> int:
    if sys.argv[1] == "--log":
        return log_tail(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else sys.argv[2])
    path = sys.argv[1]
    title = sys.argv[2] if len(sys.argv) > 2 else "pytest"
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as exc:
        print(f"::error title={_escape_prop(title)}::Отчёт {path} не прочитан: {exc}")
        return 0

    failures = []
    for case in root.iter("testcase"):
        for kind in ("failure", "error"):
            node = case.find(kind)
            if node is None:
                continue
            test_id = f"{case.get('classname', '')}::{case.get('name', '')}"
            message = (node.get("message") or "").strip()
            text = (node.text or "").strip()
            # pytest: в message — суть, в тексте — длинный traceback.
            # Playwright: в message — «Test timeout…», а на каком локаторе
            # застряло — только в тексте (Call log). Берём оба.
            detail = message if not text else (text if message in text else f"{message}\n{text}")
            out = (case.findtext("system-out") or "").strip()
            if out:
                detail += f"\n--- вывод теста ---\n{out}"
            failures.append((test_id, detail))

    if not failures:
        return 0
    # Мало падений — больше места каждому (смоук: одно падение — весь Call log).
    limit = max(MSG_LIMIT, 6000 // len(failures))
    failures = [f"{tid}\n{d[:limit]}" for tid, d in failures]
    per = -(-len(failures) // MAX_ANNOTATIONS)  # округление вверх
    for i in range(0, len(failures), per):
        chunk = failures[i:i + per]
        head = f"{title}: упало {len(failures)}, показаны {i + 1}–{i + len(chunk)}"
        print(f"::error title={_escape_prop(head)}::{_escape((chr(10) * 2).join(chunk))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
