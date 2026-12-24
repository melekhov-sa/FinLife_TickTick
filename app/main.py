"""
FastAPI application factory
"""
import logging
import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse

from app.config import get_settings
from app.infrastructure.db.session import check_db_connection
from app.api.v2 import router as v2_router

logging.basicConfig(level=logging.INFO)
# httpx на INFO пишет полный адрес запроса, а у Telegram Bot API в адресе
# токен бота (/bot<токен>/getUpdates, опрос каждые 30 с) — в логи не пускаем.
for _noisy in ("httpx", "httpcore"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    from app.application.scheduler import start_scheduler, shutdown_scheduler
    start_scheduler()
    yield
    shutdown_scheduler()


def create_app() -> FastAPI:
    """
    Application factory - создаёт и настраивает FastAPI приложение

    Returns:
        Настроенный FastAPI app
    """
    settings = get_settings()

    if "finlife_password_change_me" in settings.DATABASE_URL or settings.SECRET_KEY == "super-secret-key-change-me":
        raise RuntimeError(
            "FATAL: DATABASE_URL or SECRET_KEY is using a known insecure default. "
            "Set both in .env before starting."
        )

    # В проде (DEBUG=False) не отдаём трейсбеки и не публикуем схему API:
    # /docs и /openapi.json раскрывали весь список эндпоинтов. Локально
    # с DEBUG=True всё как раньше.
    app = FastAPI(
        title="FinLife",
        debug=settings.DEBUG,
        lifespan=lifespan,
        redirect_slashes=False,
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
        openapi_url="/openapi.json" if settings.DEBUG else None,
    )

    # Наблюдаемость: необработанные исключения и медленные запросы — в журнал
    # (app/infrastructure/error_journal.py), он виден в Настройках. Лога в
    # stdout недостаточно: туда никто не смотрит, и поломки живут месяцами.
    import time as _time

    from starlette.concurrency import run_in_threadpool
    from starlette.middleware.base import BaseHTTPMiddleware
    from starlette.responses import Response

    from app.infrastructure import error_journal, request_stats

    class ObservabilityMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            started = _time.perf_counter()
            stats_token = request_stats.start()
            try:
                return await self._dispatch(request, call_next, started)
            finally:
                request_stats.reset(stats_token)

        async def _dispatch(self, request, call_next, started):
            try:
                response = await call_next(request)
            except Exception as exc:
                tb_str = traceback.format_exc()
                logger.error(f"\n{'='*60}\nERROR on {request.method} {request.url.path}\n{tb_str}{'='*60}")
                # Запись в базу — в потоке пула, чтобы не держать event loop.
                await run_in_threadpool(
                    error_journal.record_error, "backend", request.method,
                    request.url.path, f"{type(exc).__name__}: {exc}",
                )
                # Текст исключения клиенту не отдаём — в нём бывают куски SQL,
                # пути и данные. Он уже в логе и в журнале ошибок (Настройки).
                return Response(content="Internal Server Error", status_code=500)

            elapsed_ms = int((_time.perf_counter() - started) * 1000)
            if elapsed_ms > error_journal.SLOW_REQUEST_MS:
                path = error_journal.route_template(request.scope)
                detail = request_stats.describe(request_stats.current() or {}, elapsed_ms)
                logger.warning("SLOW %s %s %d ms (status %s) — %s", request.method, path,
                               elapsed_ms, response.status_code, detail)
                await run_in_threadpool(
                    lambda: error_journal.record_slow_request(
                        request.method, path, elapsed_ms, response.status_code, detail=detail,
                    )
                )
            return response

    app.add_middleware(ObservabilityMiddleware)

    # Значение не помещается в колонку (строка длиннее VARCHAR, число вне
    # integer/numeric): это кривой ввод, а не сбой — 400 с понятным текстом
    # вместо 500. Событие при этом в журнале не остаётся: запись события и
    # проекция — одно сохранение (см. BaseProjector.run).
    from fastapi.responses import JSONResponse
    from sqlalchemy.exc import DataError

    @app.exception_handler(DataError)
    async def _value_too_big(request, exc):
        reason = str(exc.orig).strip().splitlines()[0] if exc.orig else type(exc).__name__
        logger.warning("Значение не поместилось в базу: %s %s — %s",
                       request.method, request.url.path, reason)
        return JSONResponse(status_code=400,
                            content={"detail": "Слишком длинный текст или слишком большое число"})

    # CORS — allow Next.js frontend in development (localhost:3000)
    # In production, replace with the actual frontend origin.
    from fastapi.middleware.cors import CORSMiddleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    import os as _os

    # Ensure uploads directory exists (files served via authenticated endpoint, not static mount)
    import pathlib as _pathlib
    _project_root = _pathlib.Path(_os.path.dirname(_os.path.dirname(__file__)))
    _uploads_dir = _pathlib.Path(settings.UPLOADS_DIR)
    if not _uploads_dir.is_absolute():
        _uploads_dir = _project_root / _uploads_dir
    try:
        _uploads_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass

    # CalDAV — WebDAV endpoints for iPhone Reminders (Basic Auth, no CORS restriction)
    from app.api.caldav.router import router as caldav_router
    app.include_router(caldav_router)

    # /.well-known/caldav discovery redirect (all WebDAV methods)
    from fastapi.responses import Response as _Response

    @app.api_route("/.well-known/caldav", methods=["GET", "HEAD", "OPTIONS", "PROPFIND", "REPORT"])
    async def well_known_caldav():
        return _Response(status_code=301, headers={"Location": "/caldav/"})

    # JSON API для фронта. Старые SSR-страницы, админка и v1 API удалены
    # (их снаружи не было видно с закрытия /legacy); service worker,
    # статика и вход — забота фронта и Supabase.
    app.include_router(v2_router)

    # Health checks
    @app.get("/health", response_class=PlainTextResponse, tags=["system"])
    def health():
        """Health check endpoint"""
        return "ok"

    @app.get("/ready", response_class=PlainTextResponse, tags=["system"])
    def ready():
        """Readiness check endpoint (проверяет доступность БД)"""
        check_db_connection()
        return "ok"

    return app


# Create app instance
app = create_app()


if __name__ == "__main__":
    import uvicorn
    # Запуск на 127.0.0.1 (localhost) — открывать в браузере: http://127.0.0.1:8000/
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )
