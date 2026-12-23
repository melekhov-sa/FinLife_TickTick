"""Подставной Supabase Auth для сквозной проверки в CI. НЕ для прода.

Отвечает «да, это smoke-пользователь» на любой токен: GET /auth/v1/user —
так проверку сессии делают и бэкенд (supabase-py auth.get_user), и фронт
(getClaims для токена HS256 спрашивает тот же адрес). Набора открытых
ключей нет — токены HS256 проверяются запросом сюда, локальной проверки
не будет. Слушает только 127.0.0.1.

Запуск: python scripts/ci_fake_supabase.py [порт=54321]
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

USER = {
    "id": "00000000-0000-4000-8000-0000000000aa",
    "aud": "authenticated",
    "role": "authenticated",
    "email": "smoke@ci.local",
    "app_metadata": {"provider": "email"},
    "user_metadata": {},
    "created_at": "2026-01-01T00:00:00Z",
}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Methods", "*")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):  # noqa: N802 — имя задаёт http.server
        self._send(204, {})

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/auth/v1/user"):
            return self._send(200, USER)
        if "jwks" in self.path:
            return self._send(200, {"keys": []})
        return self._send(404, {"msg": "not found"})

    def do_POST(self):  # noqa: N802 — выход и прочее: просто «ок»
        self._send(200, {})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 54321
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
