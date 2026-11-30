import asyncio
import logging
from contextlib import asynccontextmanager, suppress

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from starlette.exceptions import HTTPException

from .api import router
from .common.api import Database, api_error, make_engine
from .config import Settings, load_settings
from .modules.amap import AMapSDK
from .modules.llm import LanguageModel
from .modules.planning.controller import Planner
from .modules.planning.models import PlanningTask
from .modules.planning.search import Search
from .modules.planning.worker import PlanningWorker

log = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None, *, provider_transport: httpx.AsyncBaseTransport | None = None
) -> FastAPI:
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = make_engine(settings.db_uri)
        sessions = sessionmaker(bind=engine, expire_on_commit=False)
        app.state.sessions = sessions
        # AMap keys are query parameters. Avoid logging provider request URLs.
        logging.getLogger("httpx").setLevel(logging.WARNING)

        async with httpx.AsyncClient(
            transport=provider_transport,
            limits=httpx.Limits(max_connections=settings.provider_concurrency),
        ) as client:
            task = None
            if settings.planning_configured:
                planner = Planner(
                    AMapSDK(client, settings), Search(client, settings), LanguageModel(client, settings), settings
                )
                worker = PlanningWorker(
                    sessions,
                    planner,
                    timeout=settings.planning_timeout,
                    interval=settings.planning_poll_interval,
                )
                task = asyncio.create_task(worker.run(), name="planning-worker")
            try:
                yield
            finally:
                if task:
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task
                await asyncio.to_thread(engine.dispose)

    app = FastAPI(
        title="TravelPlanner",
        lifespan=lifespan,
        openapi_url="/openapi.json" if settings.debug else None,
    )
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(router)

    @app.get("/health", include_in_schema=False)
    def health(db: Database) -> dict:
        try:
            db.execute(select(PlanningTask.id).limit(1))
        except SQLAlchemyError:
            raise api_error(503, "db_unavailable", "数据库不可用或尚未迁移。") from None
        return {"status": "ok", "planning_configured": settings.planning_configured}

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
        body = exc.detail if isinstance(exc.detail, dict) else {"code": "http_error", "message": str(exc.detail)}
        return JSONResponse(body, status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [{"field": ".".join(map(str, error["loc"])), "message": error["msg"]} for error in exc.errors()]
        return JSONResponse(
            {"code": "validation_error", "message": "请求参数有误。", "details": details},
            status_code=422,
        )

    @app.exception_handler(Exception)
    async def unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        log.exception("处理请求失败", exc_info=exc)
        return JSONResponse({"code": "server_error", "message": "服务器处理请求失败。"}, status_code=500)

    return app


app = create_app()
