"""Fixtures de teste.

Cada teste roda dentro de uma transação DESFEITA ao final: nada fica no banco. Os `commit()` das rotas viram savepoints
(`join_transaction_mode="create_savepoint"`). Requer o Postgres com as migrations aplicadas (`alembic upgrade head`).
"""
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.config import settings  # noqa: E402
from src.core.database import get_db  # noqa: E402
from src.core.security import create_access_token, get_password_hash  # noqa: E402
from src.main import app  # noqa: E402
from src.models import Plan, User  # noqa: E402

PASSWORD = "Senha12345"


@dataclass
class World:
    client: httpx.AsyncClient
    db: AsyncSession
    a: User  # usuário comum A (plano free)
    b: User  # usuário comum B (plano free)
    admin: User  # superadmin (plano personal)
    ha: dict
    hb: dict
    hadmin: dict


def auth(user: User) -> dict:
    return {"Authorization": "Bearer " + create_access_token(user.id, superadmin=user.is_superadmin)}


async def make_user(db: AsyncSession, plan_code: str = "free", superadmin: bool = False, email: str | None = None) -> User:
    plan = await db.scalar(select(Plan).where(Plan.code == plan_code))
    uid = uuid.uuid4()
    user = User(
        id=uid, tenant_id=uid, email=email or f"t-{uid.hex[:10]}@smartcosmos-teste.com.br", name="Teste", password_hash=get_password_hash(PASSWORD),
        plan_id=plan.id, is_superadmin=superadmin, age_confirmed_18=True, accepted_terms_at=datetime.now(timezone.utc),
    )
    db.add(user)
    await db.flush()
    return user


@pytest_asyncio.fixture
async def db():
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    async with engine.connect() as conn:
        trans = await conn.begin()
        session = AsyncSession(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            await session.close()
            await trans.rollback()
    await engine.dispose()


@pytest_asyncio.fixture
async def world(db):
    async def _get_db():
        yield db

    app.dependency_overrides[get_db] = _get_db
    a, b = await make_user(db), await make_user(db)
    admin = await make_user(db, "personal", superadmin=True)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test/api/v1") as client:
        yield World(client=client, db=db, a=a, b=b, admin=admin, ha=auth(a), hb=auth(b), hadmin=auth(admin))
    app.dependency_overrides.clear()


@pytest.fixture
def camera_payload():
    return {"kind": "camera", "name": "Minha T7", "specs": {"sensor_width_mm": 22.3, "sensor_height_mm": 14.9, "resolution_x": 6000, "resolution_y": 4000}}


@pytest.fixture
def lens_payload():
    return {"kind": "lens", "name": "Samyang 14mm", "specs": {"focal_mm": 14, "f_number": 2.8}}
