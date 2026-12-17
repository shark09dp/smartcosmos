"""Painel do administrador da plataforma (is_superadmin): usuários, planos e auditoria. Toda alteração é auditada."""
import uuid

from fastapi import APIRouter, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select

from ..core.auth import DB, SuperAdmin
from ..models.ai import AuditLog
from ..models.plan import Plan
from ..models.user import User
from ..schemas.admin import AdminUserOut, AdminUserUpdate, PlanOut, PlanUpdate
from ..services import audit

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users")
async def list_users(admin: SuperAdmin, db: DB, q: str | None = Query(default=None, max_length=80),
                     limit: int = Query(default=50, ge=1, le=200), offset: int = Query(default=0, ge=0)):
    stmt = select(User, Plan.code).join(Plan, Plan.id == User.plan_id)
    if q:
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        stmt = stmt.where(or_(User.name.ilike(like, escape="\\"), User.email.ilike(like, escape="\\")))
    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (await db.execute(stmt.order_by(User.created_at.desc()).limit(limit).offset(offset))).all()
    items = [
        AdminUserOut(id=u.id, name=u.name, email=u.email, plan_code=code, is_active=u.is_active, is_superadmin=u.is_superadmin,
                     created_at=u.created_at, last_login_at=u.last_login_at)
        for u, code in rows
    ]
    return {"items": items, "total": total}


@router.patch("/users/{user_id}", response_model=AdminUserOut)
async def update_user(user_id: uuid.UUID, data: AdminUserUpdate, request: Request, admin: SuperAdmin, db: DB):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado.")
    if user.id == admin.id and (data.is_active is False or data.is_superadmin is False):
        raise HTTPException(status.HTTP_409_CONFLICT, "Você não pode desativar nem tirar o próprio acesso de administrador.")
    changes: dict = {}
    if data.plan_code is not None:
        plan = await db.scalar(select(Plan).where(Plan.code == data.plan_code))
        if plan is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Plano inexistente.")
        user.plan_id = plan.id
        changes["plan"] = plan.code
    if data.is_active is not None:
        user.is_active = changes["is_active"] = data.is_active
    if data.is_superadmin is not None:
        user.is_superadmin = changes["is_superadmin"] = data.is_superadmin
    await audit.record(db, "admin.user_update", actor_id=admin.id, target=f"user:{user.id}", details=changes, request=request)
    await db.commit()
    plan = await db.get(Plan, user.plan_id)
    return AdminUserOut(id=user.id, name=user.name, email=user.email, plan_code=plan.code, is_active=user.is_active,
                        is_superadmin=user.is_superadmin, created_at=user.created_at, last_login_at=user.last_login_at)


@router.get("/plans", response_model=list[PlanOut])
async def list_plans(admin: SuperAdmin, db: DB):
    return (await db.execute(select(Plan).order_by(Plan.priority.desc(), Plan.code))).scalars().all()


@router.patch("/plans/{code}", response_model=PlanOut)
async def update_plan(code: str, data: PlanUpdate, request: Request, admin: SuperAdmin, db: DB):
    """Vale na hora para todos os usuários do plano (as cotas leem o plano a cada pedido)."""
    plan = await db.scalar(select(Plan).where(Plan.code == code))
    if plan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plano não encontrado.")
    changes = data.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(plan, k, v)
    await audit.record(db, "admin.plan_update", actor_id=admin.id, target=f"plan:{code}", details=changes, request=request)
    await db.commit()
    await db.refresh(plan)
    return plan


@router.get("/audit")
async def list_audit(admin: SuperAdmin, db: DB, limit: int = Query(default=50, ge=1, le=200), offset: int = Query(default=0, ge=0)):
    rows = (await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).offset(offset))).scalars().all()
    return [
        {"id": r.id, "action": r.action, "target": r.target, "details": r.details, "actor_id": r.actor_id, "created_at": r.created_at}
        for r in rows
    ]
