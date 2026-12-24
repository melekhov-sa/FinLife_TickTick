"""
Контракт сайт ↔ сервер: всё, что фронт знает о форматах API, — из сервера.

    python scripts/gen_api.py          # перегенерировать
    python scripts/gen_api.py --check  # только проверить, что файлы свежие

Запускать в окружении из requirements.txt (версии FastAPI/Pydantic влияют
на схему). Пишет:

- frontend/schemas/openapi.json      — описание /api/v2 (OpenAPI);
- frontend/schemas/api.generated.ts  — Zod-схемы форм (gen_frontend_schemas.py);
- frontend/types/openapi.generated.ts — TS-типы из openapi.json
  (node frontend/scripts/gen-api-types.mjs, нужен npm ci во frontend/).

Свежесть стерегут тесты: tests/test_api_contract.py (первые два файла) и
frontend/lib/__tests__/apiContract.test.ts (третий).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

OPENAPI_JSON = ROOT / "frontend" / "schemas" / "openapi.json"
TYPES_TS = ROOT / "frontend" / "types" / "openapi.generated.ts"
PREFIX = "/api/v2"


def openapi_v2() -> dict[str, Any]:
    """Описание только JSON API сайта, без CalDAV и служебных ручек."""
    os.environ.setdefault("SECRET_KEY", "codegen")
    from app.main import app

    spec = app.openapi()
    paths = {p: item for p, item in spec["paths"].items() if p.startswith(PREFIX)}
    all_schemas = spec.get("components", {}).get("schemas", {})
    used = _referenced_schemas(paths, all_schemas)
    schemas = {k: v for k, v in all_schemas.items() if k in used}
    _responses_send_every_field(paths, schemas)
    return {
        "openapi": spec["openapi"],
        "info": {"title": "Centricore API v2", "version": "2"},
        "paths": paths,
        "components": {"schemas": schemas},
    }


def _responses_send_every_field(paths: dict[str, Any], schemas: dict[str, Any]) -> None:
    """Поля ответа со значением по умолчанию — тоже обязательные.

    FastAPI отдаёт модель ответа целиком (exclude_unset нигде не включён),
    а в схеме поле с default выглядит необязательным — сайту пришлось бы
    проверять undefined там, где его не бывает. Схемы, которые входят и в
    запросы, не трогаем: там необязательность настоящая.
    """
    responses, requests = [], []
    for item in paths.values():
        for op in item.values():
            if not isinstance(op, dict):
                continue
            responses.append(op.get("responses", {}))
            requests.extend([op.get("requestBody", {}), op.get("parameters", [])])
    output_only = _referenced_schemas(responses, schemas) - _referenced_schemas(requests, schemas)
    for name in output_only:
        props = schemas[name].get("properties")
        if props:
            schemas[name]["required"] = list(props)


def _referenced_schemas(root: Any, schemas: dict[str, Any]) -> set[str]:
    """Имена схем, на которые ссылаются ручки (и, рекурсивно, сами схемы)."""
    found: set[str] = set()
    stack = [root]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
                name = ref.rsplit("/", 1)[1]
                if name not in found:
                    found.add(name)
                    stack.append(schemas.get(name, {}))
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return found


def render_openapi() -> str:
    return json.dumps(openapi_v2(), ensure_ascii=False, indent=1) + "\n"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    import gen_frontend_schemas

    check = "--check" in sys.argv[1:]
    outputs = {
        OPENAPI_JSON: render_openapi(),
        gen_frontend_schemas.OUTPUT: gen_frontend_schemas.render(),
    }
    stale = [p for p, text in outputs.items() if not p.exists() or p.read_text(encoding="utf-8") != text]
    if check:
        for p in stale:
            print(f"Устарел: {p.relative_to(ROOT)}")
        return 1 if stale else 0

    for path, text in outputs.items():
        _write(path, text)
        print(f"OK {path.relative_to(ROOT)}")

    node = subprocess.run(
        ["node", "scripts/gen-api-types.mjs"],
        cwd=ROOT / "frontend",
        check=False,
    )
    if node.returncode != 0:
        print("Не удалось собрать TS-типы: нужен node и npm ci во frontend/", file=sys.stderr)
        return node.returncode
    print(f"OK {TYPES_TS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
