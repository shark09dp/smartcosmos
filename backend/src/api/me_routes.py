from fastapi import APIRouter

from ..core.auth import DB, CurrentUser
from ..models.plan import Plan
from ..schemas.auth import MeOut
from ..services import quota_service

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=MeOut)
async def me(user: CurrentUser, db: DB):
    plan = await db.get(Plan, user.plan_id)
    return MeOut(id=user.id, name=user.name, email=user.email, is_superadmin=user.is_superadmin, locale=user.locale,
                 plan_code=plan.code, plan_name=plan.name)


@router.get("/usage")
async def usage(user: CurrentUser, db: DB):
    """Cotas do plano e uso atual (tela Minha conta > Uso)."""
    return await quota_service.summary(db, user)
