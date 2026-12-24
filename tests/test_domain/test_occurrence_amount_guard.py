"""Страж: сумму экземпляра плановой операции берут через общее правило.

У экземпляра может быть своя сумма (operation_occurrences.amount_override),
поэтому «сумма шаблона» и «сумма экземпляра» — разные вещи. Всё, что
показывает или считает экземпляры (бюджет, план, главная, напоминания,
проведение), берёт сумму через OP_OCC_AMOUNT (SQL) или occurrence_amount()
(Python) из app/application/occurrence_amount.py. Иначе правка одного
платежа молча не дошла бы до какого-то экрана — как когда-то перенос даты.

Эвристика: в файле, где есть экземпляры (OperationOccurrence), нельзя
читать OperationTemplateModel.amount и tmpl.amount. Исключения — код
самого шаблона (создание, правка, версии) и генератор экземпляров.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "app"

# Файлы, где сумма шаблона — это именно сумма шаблона.
ALLOWED = {
    "infrastructure/db/models.py",
    "application/occurrence_amount.py",       # само правило
    "application/occurrence_generator.py",    # создаёт экземпляры, сумму не трогает
    "readmodels/projectors/operation_templates.py",  # проектор шаблона
}
# В этих файлах есть и шаблон, и экземпляры: правку шаблона (версии,
# список шаблонов) не трогаем, но экземпляры — только через правило.
TEMPLATE_LINES = {
    # новая версия шаблона наследует сумму прежней
    "application/operation_templates.py": re.compile(r'amount=str\(actual_money_changes\.get\("amount", tmpl\.amount\)\)'),
}
FORBIDDEN = re.compile(r"OperationTemplateModel\.amount|\btmpl\.amount\b")


def offenders() -> list[str]:
    found = []
    for path in ROOT.rglob("*.py"):
        rel = path.relative_to(ROOT).as_posix()
        if rel in ALLOWED or "__pycache__" in rel:
            continue
        text = path.read_text(encoding="utf-8")
        if "OperationOccurrence" not in text:
            continue
        allowed_line = TEMPLATE_LINES.get(rel)
        for no, line in enumerate(text.splitlines(), 1):
            if FORBIDDEN.search(line) and not (allowed_line and allowed_line.search(line)):
                found.append(f"app/{rel}:{no}: {line.strip()}")
    return found


def test_occurrence_amount_goes_through_the_rule():
    assert offenders() == [], (
        "Сумма экземпляра — через OP_OCC_AMOUNT / occurrence_amount() "
        "(app/application/occurrence_amount.py), не сумма шаблона"
    )
