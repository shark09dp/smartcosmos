"""Aplicação FastAPI (raiz de composição: registra as rotas). API em /api/v1."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import (
    admin_ai_routes, admin_routes, auth_routes, equipment_routes, help_routes, me_routes, notification_routes, processing_routes, sky_routes,
    system_routes, visual_routes,
)
from .core.config import settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    problems = settings.production_problems()
    if problems:
        raise RuntimeError("Configuração insegura para produção:\n- " + "\n- ".join(problems))
    yield


app = FastAPI(title="SmartCosmos API", version="0.4.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins(),
    allow_credentials=True,  # o cookie de renovação (httpOnly) vai junto em /auth/refresh
    allow_methods=["*"],
    allow_headers=["*"],
)

API = "/api/v1"
for module in (system_routes, auth_routes, me_routes, equipment_routes, sky_routes, notification_routes, processing_routes, visual_routes, help_routes,
               admin_routes, admin_ai_routes):
    app.include_router(module.router, prefix=API)


@app.get("/health/ready", include_in_schema=False)
async def root_ready():
    """Atalho para o HEALTHCHECK do container (sem o prefixo da API)."""
    from sqlalchemy import text

    from .core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        await db.execute(text("select 1"))
    return {"status": "ready"}
