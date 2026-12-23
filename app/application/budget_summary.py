"""Бюджет месяца одной сводкой — для страницы «Бюджет», виджетов и Telegram-бота.

Считается матрицей (BudgetMatrixService) на один месяц. Расчёт один на всё
приложение: раньше бот считал бюджет своим кодом, и цифры в боте и в
приложении расходились.
"""
from typing import Any, Dict

from sqlalchemy.orm import Session

from app.application.budget import MONTH_NAMES


def build_month_summary(db: Session, account_id: int, year: int, month: int) -> Dict[str, Any]:
    """План и факт месяца по статьям, итоги и накопления. Суммы — float."""
    from app.application.budget_matrix import BudgetMatrixService

    matrix = BudgetMatrixService(db).build(
        account_id=account_id,
        grain="month",
        range_count=1,
        anchor_year=year,
        anchor_month=month,
    )

    def _cell(cells):
        if not cells:
            return {"plan": 0.0, "fact": 0.0}
        c = cells[0]
        return {"plan": float(c["plan"]), "fact": float(c["fact"])}

    def _row(r):
        c = _cell(r.get("cells", []))
        return {
            "category_id": r["category_id"],
            "title": r["title"],
            "depth": r.get("depth", 0),
            "parent_id": r.get("parent_id"),
            "plan": c["plan"],
            "fact": c["fact"],
        }

    income_rows = [_row(r) for r in matrix["income_rows"] if r.get("category_id") is not None]
    expense_rows = [_row(r) for r in matrix["expense_rows"] if r.get("category_id") is not None]

    # "other" uncategorised rows
    other_inc = matrix.get("other_income")
    other_exp = matrix.get("other_expense")
    if other_inc:
        c = _cell(other_inc.get("cells", []))
        if c["plan"] or c["fact"]:
            income_rows.append({"category_id": None, "title": "Прочие доходы", "depth": 0,
                                "parent_id": None, "plan": c["plan"], "fact": c["fact"]})
    if other_exp:
        c = _cell(other_exp.get("cells", []))
        if c["plan"] or c["fact"]:
            expense_rows.append({"category_id": None, "title": "Прочие расходы", "depth": 0,
                                 "parent_id": None, "plan": c["plan"], "fact": c["fact"]})

    inc_tot = _cell(matrix["income_totals"].get("cells", []))
    exp_tot = _cell(matrix["expense_totals"].get("cells", []))

    # Накопления. Матрица их считала всегда, но обычный бюджет брал только
    # доходы и расходы — и снятие с цели пропадало бесследно: деньги в
    # месяце появились, а откуда, по этому экрану понять было нельзя.
    # В «результат» они намеренно не входят: он остаётся операционным
    # балансом (доходы минус расходы), накопления показываются отдельно.
    def _goal_row(r):
        cells = r.get("cells", [])
        c = _cell(cells)
        return {
            "goal_id": r["goal_id"],
            "title": r["title"],
            "plan": c["plan"],
            "fact": c["fact"],
            # План посчитан накопительным планом, а не вписан руками —
            # в интерфейсе это показывается отдельно, чтобы было видно,
            # откуда взялась сумма.
            "is_computed": bool(cells and cells[0].get("is_computed")),
        }

    saving_rows = [_goal_row(r) for r in matrix.get("goal_rows", [])]
    withdrawal_rows = [_goal_row(r) for r in matrix.get("withdrawal_rows", [])]

    return {
        "year": year,
        "month": month,
        "period_label": f"{MONTH_NAMES[month]} {year}",
        "income_total": inc_tot,
        "expense_total": exp_tot,
        "income_rows": income_rows,
        "expense_rows": expense_rows,
        "saving_total": _cell(matrix.get("goal_totals", {}).get("cells", [])),
        "saving_rows": saving_rows,
        "withdrawal_total": _cell(matrix.get("withdrawal_totals", {}).get("cells", [])),
        "withdrawal_rows": withdrawal_rows,
    }
