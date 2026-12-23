"""Упавшие тесты из JUnit-отчёта pytest — в аннотации GitHub Actions.

Логи CI доступны только администраторам репозитория, а аннотации видны
всем: на странице запуска и через открытый API (check-runs/annotations).
GitHub показывает не больше 10 ошибок на шаг, поэтому падения
группируются по нескольку в одной аннотации — видны все.

Запуск: python scripts/ci_junit_annotations.py report.xml [заголовок]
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


def main() -> int:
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
            detail = (node.get("message") or node.text or "").strip()
            failures.append(f"{test_id}\n{detail[:MSG_LIMIT]}")

    if not failures:
        return 0
    per = -(-len(failures) // MAX_ANNOTATIONS)  # округление вверх
    for i in range(0, len(failures), per):
        chunk = failures[i:i + per]
        head = f"{title}: упало {len(failures)}, показаны {i + 1}–{i + len(chunk)}"
        print(f"::error title={_escape_prop(head)}::{_escape((chr(10) * 2).join(chunk))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
