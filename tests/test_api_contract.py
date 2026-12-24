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
