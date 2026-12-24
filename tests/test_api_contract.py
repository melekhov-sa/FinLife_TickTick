"""Страж контракта сайт ↔ сервер.

Фронт берёт форматы API из frontend/schemas/openapi.json и Zod-схем форм —
оба файла генерирует scripts/gen_api.py из самого сервера. Поменял ручку,
модель ответа или запроса и забыл перегенерировать — этот тест падает, и
расхождение не уедет на прод молча.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import gen_api  # noqa: E402
import gen_frontend_schemas  # noqa: E402

HOW_TO_FIX = "Перегенерируйте: python scripts/gen_api.py (окружение из requirements.txt) и закоммитьте"


def _committed(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def test_openapi_json_is_fresh():
    assert _committed(gen_api.OPENAPI_JSON) == gen_api.render_openapi(), (
        f"frontend/schemas/openapi.json устарел. {HOW_TO_FIX}"
    )


def test_form_schemas_are_fresh():
    assert _committed(gen_frontend_schemas.OUTPUT) == gen_frontend_schemas.render(), (
        f"frontend/schemas/api.generated.ts устарел. {HOW_TO_FIX}"
    )


def test_every_v2_route_is_in_the_contract():
    # Ручки вне /api/v2 (CalDAV, служебные) в контракт сайта не входят.
    paths = gen_api.openapi_v2()["paths"]
    assert paths and all(p.startswith("/api/v2/") for p in paths)


# ── Храповик: новые GET-ручки — только с моделью ответа ──────────────────────
# Ручка без response_model отдаёт «что угодно»: сайт пишет её тип руками, и
# он расходится с сервером молча. Этот список только сокращается: описал
# модель — убери ручку отсюда (тест напомнит), новую без модели не добавить.
FILES = {
    "/api/v2/lists/items/{item_id}/image",
    "/api/v2/tasks/{task_id}/attachments/{attachment_id}/download",
}
UNTYPED_GET = {
    "/api/v2/analytics/activity-feed",
    "/api/v2/analytics/budget-stats",
    "/api/v2/analytics/category-breakdown",
    "/api/v2/analytics/goals-progress",
    "/api/v2/analytics/month-comparison",
    "/api/v2/analytics/monthly-trend",
    "/api/v2/analytics/net-worth",
    "/api/v2/analytics/productivity",
    "/api/v2/analytics/savings",
    "/api/v2/analytics/spending-by-weekday",
    "/api/v2/analytics/subscriptions-analytics",
    "/api/v2/analytics/tasks-overview",
    "/api/v2/analytics/wallet-balances",
    "/api/v2/budget",
    "/api/v2/budget/closures",
    "/api/v2/budget/matrix",
    "/api/v2/budget/other-breakdown",
    "/api/v2/budget/plan-suggestion",
    "/api/v2/debts",
    "/api/v2/event-templates",
    "/api/v2/events/{event_id}",
    "/api/v2/events/{event_id}/recurrence",
    "/api/v2/lists",
    "/api/v2/lists/{list_id}",
    "/api/v2/lists/{list_id}/plan-items",
    "/api/v2/lists/{list_id}/summary",
    "/api/v2/notification-settings",
    "/api/v2/plan-accuracy",
    "/api/v2/plan-accuracy/chronic",
    "/api/v2/plan-accuracy/verdict",
    "/api/v2/profile",
    "/api/v2/profile/ui-prefs",
    "/api/v2/push/status",
    "/api/v2/push/vapid-key",
    "/api/v2/search",
    "/api/v2/share/{slug}",
}


def _untyped_get_routes() -> set[str]:
    result = set()
    for path, item in gen_api.openapi_v2()["paths"].items():
        op = item.get("get")
        if not op:
            continue
        schemas = [
            r.get("content", {}).get("application/json", {}).get("schema")
            for code, r in op.get("responses", {}).items() if code.startswith("2")
        ]
        if not any(schemas):
            result.add(path)
    return result


def test_new_get_routes_have_a_response_model():
    new = _untyped_get_routes() - UNTYPED_GET - FILES
    assert not new, f"GET без response_model: {sorted(new)} — опишите модель ответа (см. CLAUDE.md, «Типы ответов»)"


def test_untyped_list_only_shrinks():
    typed_now = UNTYPED_GET - _untyped_get_routes()
    assert not typed_now, f"У этих ручек уже есть модель — уберите их из UNTYPED_GET: {sorted(typed_now)}"
