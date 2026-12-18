"""Ajuda: métricas de abertura dos guias (só o id do guia) e "Pergunte ao manual" (IA com os trechos dos guias)."""
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import distinct, func, select

from ..core.auth import DB, CurrentUser, SuperAdmin
from ..models.help import HelpGuideView
from ..services import help_answer, quota_service
from ..services.ai.router import AIUnavailable, generate_for_task

router = APIRouter(tags=["help"])

GUIDE_ID = r"^[a-z0-9-]{1,30}/[a-z0-9-]{1,60}$"


class ViewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    guide_id: str = Field(pattern=GUIDE_ID, max_length=60)
    source: Literal["f1", "page", "tour", "ask", "link"] = "f1"


class GuideExcerpt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=GUIDE_ID, max_length=60)
    title: str = Field(min_length=1, max_length=160)
    text: str = Field(min_length=1, max_length=help_answer.MAX_TEXT)


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=3, max_length=500)
    guides: list[GuideExcerpt] = Field(min_length=1, max_length=help_answer.MAX_GUIDES)


@router.post("/help/views", status_code=status.HTTP_204_NO_CONTENT)
async def record_view(data: ViewIn, user: CurrentUser, db: DB):
    db.add(HelpGuideView(user_id=user.id, guide_id=data.guide_id, source=data.source))
    await db.commit()


@router.post("/help/ask")
async def ask_manual(data: AskIn, user: CurrentUser, db: DB):
    """Resposta da IA só com os trechos enviados. Conta como 1 relatório de IA na cota do mês."""
    try:
        res = await quota_service.reserve(db, user, "ai_reports", 1, ttl_minutes=10)
    except quota_service.QuotaExceeded:
        await db.rollback()
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Você usou todas as respostas de IA do mês no seu plano.")
    await db.commit()
    try:
        out = await generate_for_task(db, user, "help_answer", system=help_answer.HELP_SYSTEM,
                                      prompt=help_answer.build_prompt(data.question, [g.model_dump() for g in data.guides]))
    except AIUnavailable as exc:
        await quota_service.release(db, user, res.id)
        await db.commit()  # o registro de uso com erro fica
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc))
    except Exception:
        await quota_service.release(db, user, res.id)
        await db.commit()
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "O provedor de IA não respondeu. Tente de novo em instantes.")
    await quota_service.commit(db, user, res.id)
    db.add(HelpGuideView(user_id=user.id, guide_id=data.guides[0].id, source="ask"))
    await db.commit()
    return {"text": out.text.strip(), "model": out.model, "ai_generated": True, "guides": [g.id for g in data.guides]}


@router.get("/admin/help-stats")
async def help_stats(admin: SuperAdmin, db: DB, days: int = 30):
    """Guias mais abertos no período (aberturas e pessoas diferentes). Ajuda a ver o que confunde."""
    days = max(1, min(days, 365))
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = (await db.execute(
        select(HelpGuideView.guide_id, func.count(), func.count(distinct(HelpGuideView.user_id)),
               func.count().filter(HelpGuideView.source == "ask"))
        .where(HelpGuideView.created_at >= since).group_by(HelpGuideView.guide_id).order_by(func.count().desc())
    )).all()
    return {"days": days, "items": [{"guide_id": g, "views": v, "users": u, "asks": a} for g, v, u, a in rows]}
