"""FastAPI application entry point (modular monolith)."""
import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import get_engine
from app.core.errors import register_error_handlers
from app.routers import actions, admin, ai, assessments, audit, auth, imports, insights, me, org, reviews, roles, succession, talent

logging.basicConfig(level=logging.INFO, format='{"t":"%(asctime)s","lvl":"%(levelname)s","log":"%(name)s","msg":"%(message)s"}')


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    if os.environ.get("DISABLE_JOBS") != "1":
        task = asyncio.create_task(insights.overdue_scan_loop())  # local stand-in for EventBridge + Lambda
    yield
    if task:
        task.cancel()


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="ALJ Succession Management AI POC", version="0.1.0",
                  description="Local POC API. All data is fictional.", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origin_list, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Content-Type", "Authorization", "X-Requested-With"])

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        if request.url.path.startswith("/api/") and request.url.path not in ("/api/health",):
            resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    register_error_handlers(app)
    for r in (auth, me, admin, org, imports, audit, ai, roles, talent, assessments, succession, reviews, actions, insights):
        app.include_router(r.router)

    @app.get("/api/health", tags=["health"])
    def health():
        with get_engine().connect() as c:
            db_ok = c.execute(text("select 1")).scalar() == 1
        return {"status": "ok", "database": "ok" if db_ok else "error", "env": s.app_env}

    return app


app = create_app()
