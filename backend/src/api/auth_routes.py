"""Autenticação: cadastro (18+ e termos), login, renovação por cookie httpOnly rotativo e saída."""
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import func, select, update

from ..core.auth import DB
from ..core.config import settings
from ..core.security import create_access_token, get_password_hash, hash_token, new_refresh_token, verify_password
from ..models.plan import Plan
from ..models.user import RefreshToken, User
from ..schemas.auth import LoginIn, RegisterIn, TokenOut
from ..services import audit

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_PATH = "/api/v1/auth"


def _set_refresh_cookie(response: Response, raw: str) -> None:
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME, raw,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        httponly=True, secure=settings.is_production, samesite="lax", path=COOKIE_PATH,
    )


async def _issue(db, response: Response, user: User) -> TokenOut:
    raw, digest = new_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=digest,
                        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)))
    _set_refresh_cookie(response, raw)
    return TokenOut(access_token=create_access_token(user.id, superadmin=user.is_superadmin),
                    expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
async def register(data: RegisterIn, request: Request, response: Response, db: DB):
    if not settings.REGISTRATION_OPEN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "O cadastro está fechado. Peça acesso ao administrador.")
    email = data.email.lower()
    if await db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com este e-mail.")
    free = await db.scalar(select(Plan).where(Plan.code == "free"))
    user_id = uuid.uuid4()
    user = User(
        id=user_id, tenant_id=user_id, email=email, name=data.name.strip(), password_hash=get_password_hash(data.password),
        plan_id=free.id, age_confirmed_18=True, accepted_terms_at=datetime.now(timezone.utc),
    )
    db.add(user)
    await db.flush()
    await audit.record(db, "auth.register", actor_id=user.id, target=f"user:{user.id}", request=request)
    out = await _issue(db, response, user)
    await db.commit()
    return out


@router.post("/login", response_model=TokenOut)
async def login(data: LoginIn, request: Request, response: Response, db: DB):
    user = await db.scalar(select(User).where(func.lower(User.email) == data.email.lower()))
    if user is None or not verify_password(data.password, user.password_hash) or not user.is_active:
        await audit.record(db, "auth.login_failed", actor_id=user.id if user else None, details={"email": data.email.lower()}, request=request)
        await db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.")
    user.last_login_at = datetime.now(timezone.utc)
    await audit.record(db, "auth.login", actor_id=user.id, request=request)
    out = await _issue(db, response, user)
    await db.commit()
    return out


@router.post("/refresh", response_model=TokenOut)
async def refresh(request: Request, response: Response, db: DB):
    raw = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if not raw:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sem sessão.")
    now = datetime.now(timezone.utc)
    token = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)).with_for_update())
    if token is None or token.expires_at <= now:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão expirada. Entre novamente.")
    if token.revoked_at is not None:
        # Reuso de um token já girado: possível roubo. Encerra todas as sessões do usuário.
        await db.execute(update(RefreshToken).where(RefreshToken.user_id == token.user_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=now))
        await audit.record(db, "auth.refresh_reuse", actor_id=token.user_id, request=request)
        await db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão encerrada por segurança. Entre novamente.")
    user = await db.get(User, token.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuário inativo.")
    token.revoked_at = now
    out = await _issue(db, response, user)
    await db.commit()
    return out


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, response: Response, db: DB):
    raw = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if raw:
        await db.execute(update(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)).values(revoked_at=datetime.now(timezone.utc)))
        await db.commit()
    response.delete_cookie(settings.REFRESH_COOKIE_NAME, path=COOKIE_PATH)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
