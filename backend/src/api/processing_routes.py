"""Fases 3 e 4: frames de uma sessão (upload, métricas, decisão), diagnóstico e jobs (empilhamento, tratamento, Copiloto).

A API nunca processa imagem: recebe o arquivo em streaming direto para o volume, reserva a cota e põe a tarefa na fila.
Imagens chegam ao navegador por links assinados (`/files/<token>`), porque um <img> não manda o token de acesso.
"""
import asyncio
import hashlib
import os
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from ..core.auth import DB, CurrentUser
from ..core.config import settings
from ..core.license_mode import noncommercial_allowed
from ..models.plan import Plan
from ..models.processing import AstroFrame, ProcessingJob
from ..models.sky import ImagingSession
from ..schemas.processing import CopilotIn, FrameBulk, FrameOut, FrameType, FrameUpdate, JobOut, ProcessIn, StackIn
from ..services import copilot, jobs, quota_service, storage
from ..services.frames import diagnosis as diag
from ..services.frames.formats import SUPPORTED_EXTS, ext_of, family
from ..services.imaging_options import PRESET_LABELS, PRESETS, resolve_params

router = APIRouter(tags=["processing"])

CHUNK = 1024 * 1024
KEEP_PREVIEWS = 3
FILE_KEYS_DOWNLOAD = {"fits", "jpg", "png", "tiff"}


# ---------------------------------------------------------------- dono

async def _own_session(db, user, session_id: uuid.UUID) -> ImagingSession:
    s = await db.get(ImagingSession, session_id)
    if s is None or s.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sessão não encontrada.")
    return s


async def _own_frame(db, user, frame_id: uuid.UUID, lock: bool = False) -> AstroFrame:
    f = await db.get(AstroFrame, frame_id, with_for_update=lock)
    if f is None or f.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo não encontrado.")
    return f


async def _own_job(db, user, job_id: uuid.UUID) -> ProcessingJob:
    j = await db.get(ProcessingJob, job_id)
    if j is None or j.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Processamento não encontrado.")
    return j


def _quota_error(exc: quota_service.QuotaExceeded) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, str(exc))


# ---------------------------------------------------------------- opções

@router.get("/processing/options")
async def processing_options(user: CurrentUser, db: DB):
    plan = await db.get(Plan, user.plan_id)
    nc = noncommercial_allowed()
    return {
        "presets": [{"key": k, "label": PRESET_LABELS[k], "params": v} for k, v in PRESETS.items()],
        "gradient_methods": [{"key": "none", "label": "Não remover"}, {"key": "auto", "label": "Automático (amostras do fundo)"}]
        + ([{"key": "ai", "label": "IA do GraXpert (uso pessoal)"}] if nc else []),
        "denoise_methods": [{"key": "none", "label": "Sem redução"}, {"key": "wavelet", "label": "Wavelet"}]
        + ([{"key": "bm3d", "label": "BM3D (uso pessoal, lento)"}, {"key": "ai", "label": "IA do GraXpert (uso pessoal)"}] if nc else []),
        "formats": ["jpg", "png", "tiff", "fits"],
        "supported_exts": list(SUPPORTED_EXTS),
        "max_upload_mb": settings.MAX_UPLOAD_MB,
        "max_lights_per_stack": plan.max_lights_per_stack,
        "max_export_px": plan.max_export_px,
        "noncommercial_allowed": nc,
    }


@router.get("/processing/sessions")
async def processing_sessions(user: CurrentUser, db: DB):
    """Sessões com o resumo do que já foi enviado e processado (lista da tela Processar)."""
    from sqlalchemy import func

    sessions = (await db.execute(select(ImagingSession).where(ImagingSession.user_id == user.id).order_by(ImagingSession.night_date.desc()))).scalars().all()
    counts = (await db.execute(
        select(AstroFrame.session_id, AstroFrame.frame_type, func.count(), func.coalesce(func.sum(AstroFrame.size_bytes), 0))
        .where(AstroFrame.user_id == user.id).group_by(AstroFrame.session_id, AstroFrame.frame_type)
    )).all()
    by_session: dict = {}
    for sid, ftype, n, size in counts:
        entry = by_session.setdefault(sid, {"counts": {"light": 0, "dark": 0, "flat": 0, "bias": 0}, "size_bytes": 0})
        entry["counts"][ftype] = n
        entry["size_bytes"] += int(size)
    stacks = (await db.execute(select(ProcessingJob).where(ProcessingJob.user_id == user.id, ProcessingJob.kind == "stack", ProcessingJob.status == "done")
                               .order_by(ProcessingJob.created_at.desc()))).scalars().all()
    last_stack: dict = {}
    for j in stacks:
        if j.session_id not in last_stack and (j.result.get("files") or {}).get("thumb"):
            last_stack[j.session_id] = "/files/" + storage.sign(user.id, j.result["files"]["thumb"])
    return [
        {"id": s.id, "title": s.title, "night_date": s.night_date, "status": s.status, "has_plan": bool((s.plan or {}).get("night")),
         "rig_name": ((s.plan or {}).get("rig") or {}).get("name"),
         **by_session.get(s.id, {"counts": {"light": 0, "dark": 0, "flat": 0, "bias": 0}, "size_bytes": 0}),
         "stack_thumb_url": last_stack.get(s.id)}
        for s in sessions
    ]


# ---------------------------------------------------------------- frames

def _frame_dict(f: AstroFrame) -> dict:
    return {"id": f.id, "frame_type": f.frame_type, "status": f.status, "exif": f.exif or {}, "metrics": f.metrics or {}, "user_decision": f.user_decision}


async def _session_frames(db, session_id: uuid.UUID) -> list[AstroFrame]:
    q = select(AstroFrame).where(AstroFrame.session_id == session_id).order_by(AstroFrame.captured_at.asc().nulls_last(), AstroFrame.filename)
    return list((await db.execute(q)).scalars().all())


def _frame_out(f: AstroFrame, judged: dict | None) -> FrameOut:
    out = FrameOut.model_validate(f)
    if f.has_preview:
        out.thumb_url = "/files/" + storage.sign(f.user_id, storage.thumb_rel(f.user_id, f.session_id, f.id))
        out.preview_url = "/files/" + storage.sign(f.user_id, storage.preview_rel(f.user_id, f.session_id, f.id))
    if judged:
        out.score, out.flags, out.suggested, out.decision = judged["score"], judged["flags"], judged["suggested"], judged["decision"]
    return out


@router.get("/sessions/{session_id}/frames", response_model=list[FrameOut])
async def list_frames(session_id: uuid.UUID, user: CurrentUser, db: DB):
    s = await _own_session(db, user, session_id)
    frames = await _session_frames(db, s.id)
    d = diag.diagnose([_frame_dict(f) for f in frames], s.plan)
    return [_frame_out(f, d["frames"].get(str(f.id))) for f in frames]


@router.post("/sessions/{session_id}/frames", response_model=FrameOut, status_code=status.HTTP_201_CREATED)
async def upload_frame(
    session_id: uuid.UUID, request: Request, response: Response, user: CurrentUser, db: DB,
    filename: Annotated[str, Query(min_length=1, max_length=255)], frame_type: FrameType = "light",
):
    """Corpo da requisição = o arquivo, cru (sem multipart): vai direto para o disco em blocos de 1 MB."""
    s = await _own_session(db, user, session_id)
    name = Path(filename.replace("\\", "/")).name.strip()[:255]
    ext = ext_of(name)
    if not name or family(ext) is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, f"Formato não suportado ({ext or 'sem extensão'}). Envie RAW da câmera, FITS, TIFF ou JPG.")
    try:
        length = int(request.headers.get("content-length", ""))
    except ValueError:
        raise HTTPException(status.HTTP_411_LENGTH_REQUIRED, "Tamanho do arquivo não informado.")
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if length <= 0:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Arquivo vazio.")
    if length > max_bytes:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Arquivo maior que {settings.MAX_UPLOAD_MB} MB.")

    try:
        res = await quota_service.reserve(db, user, "storage_bytes", length, ttl_minutes=180)
    except quota_service.QuotaExceeded as exc:
        raise _quota_error(exc)
    await db.commit()  # solta a trava do contador: outros envios em paralelo seguem

    fid = uuid.uuid4()
    tmp = storage.root() / "tmp" / f"upload-{fid}"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    sha = hashlib.sha256()
    size = 0
    try:
        with open(tmp, "wb") as fh:
            async for chunk in request.stream():
                size += len(chunk)
                if size > length or size > max_bytes:
                    raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "O arquivo enviado é maior que o tamanho informado.")
                sha.update(chunk)
                await asyncio.to_thread(fh.write, chunk)
        if size != length:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "O envio foi interrompido. Tente de novo.")
    except BaseException:
        tmp.unlink(missing_ok=True)
        await quota_service.release(db, user, res.id)
        await db.commit()
        raise

    digest = sha.hexdigest()
    existing = await db.scalar(select(AstroFrame).where(AstroFrame.session_id == s.id, AstroFrame.sha256 == digest))
    if existing is None:
        rel = storage.frame_rel(user.id, s.id, fid, ext)
        dest = storage.ensure_parent(rel)
        os.replace(tmp, dest)
        frame = AstroFrame(id=fid, user_id=user.id, session_id=s.id, frame_type=frame_type, filename=name, ext=ext, path=rel,
                           size_bytes=size, sha256=digest, status="uploaded")
        db.add(frame)
        try:
            await quota_service.commit(db, user, res.id, size)
            await db.commit()
        except IntegrityError:  # o mesmo arquivo chegou em paralelo
            await db.rollback()
            storage.delete(rel)
            existing = await db.scalar(select(AstroFrame).where(AstroFrame.session_id == s.id, AstroFrame.sha256 == digest))
        else:
            await jobs.enqueue("analyze", frame.id)
            return _frame_out(frame, None)
    tmp.unlink(missing_ok=True)
    await quota_service.release(db, user, res.id)
    await db.commit()
    response.status_code = status.HTTP_200_OK
    out = _frame_out(existing, None)
    out.duplicate = True
    return out


async def _delete_frames(db, user, frames: list[AstroFrame]) -> None:
    total = 0
    for f in frames:
        storage.delete(f.path)
        storage.delete(storage.preview_rel(f.user_id, f.session_id, f.id))
        storage.delete(storage.thumb_rel(f.user_id, f.session_id, f.id))
        total += f.size_bytes
        await db.delete(f)
    if total:
        await quota_service.free_storage(db, user, total)


@router.patch("/frames/{frame_id}", response_model=FrameOut)
async def update_frame(frame_id: uuid.UUID, data: FrameUpdate, user: CurrentUser, db: DB):
    f = await _own_frame(db, user, frame_id, lock=True)
    changes = data.model_dump(exclude_unset=True)
    reanalyze = "frame_type" in changes and changes["frame_type"] and changes["frame_type"] != f.frame_type and f.status in ("ready", "failed")
    for k, v in changes.items():
        if k == "frame_type" and v is None:
            continue
        setattr(f, k, v)
    if reanalyze:
        f.status = "uploaded"
    await db.commit()
    await db.refresh(f)
    if reanalyze:
        await jobs.enqueue("analyze", f.id)
    return _frame_out(f, None)


@router.post("/frames/{frame_id}/reanalyze", response_model=FrameOut)
async def reanalyze_frame(frame_id: uuid.UUID, user: CurrentUser, db: DB):
    f = await _own_frame(db, user, frame_id, lock=True)
    f.status, f.error = "uploaded", None
    await db.commit()
    await db.refresh(f)
    await jobs.enqueue("analyze", f.id)
    return _frame_out(f, None)


@router.delete("/frames/{frame_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_frame(frame_id: uuid.UUID, user: CurrentUser, db: DB):
    f = await _own_frame(db, user, frame_id, lock=True)
    await _delete_frames(db, user, [f])
    await db.commit()


@router.post("/sessions/{session_id}/frames/bulk")
async def bulk_frames(session_id: uuid.UUID, data: FrameBulk, user: CurrentUser, db: DB):
    s = await _own_session(db, user, session_id)
    rows = (await db.execute(select(AstroFrame).where(AstroFrame.id.in_(data.ids), AstroFrame.session_id == s.id, AstroFrame.user_id == user.id).with_for_update())).scalars().all()
    if len(rows) != len(set(data.ids)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo não encontrado.")
    to_analyze: list[uuid.UUID] = []
    if data.action == "delete":
        await _delete_frames(db, user, list(rows))
    elif data.action == "set_type":
        if data.frame_type is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Informe o tipo.")
        for f in rows:
            if f.frame_type != data.frame_type:
                f.frame_type = data.frame_type
                if f.status in ("ready", "failed"):
                    f.status = "uploaded"
                    to_analyze.append(f.id)
    else:
        for f in rows:
            f.user_decision = None if data.action == "auto" else data.action
    await db.commit()
    for fid in to_analyze:
        await jobs.enqueue("analyze", fid)
    return {"updated": len(rows)}


@router.get("/sessions/{session_id}/diagnosis")
async def session_diagnosis(session_id: uuid.UUID, user: CurrentUser, db: DB):
    s = await _own_session(db, user, session_id)
    frames = await _session_frames(db, s.id)
    d = diag.diagnose([_frame_dict(f) for f in frames], s.plan)
    d.pop("frames")
    return d


# ---------------------------------------------------------------- arquivos (links assinados)

@router.get("/files/{token}", include_in_schema=False)
async def get_file(token: str):
    found = storage.verify(token)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Link expirado ou inválido. Recarregue a página.")
    rel, download_name = found
    path = storage.abs_path(rel)
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo não encontrado.")
    headers = {"Cache-Control": "private, max-age=600"}
    if download_name:
        return FileResponse(path, filename=download_name, headers=headers)
    return FileResponse(path, headers=headers)


# ---------------------------------------------------------------- jobs

async def _job_out(j: ProcessingJob, session_title: str | None = None) -> JobOut:
    out = JobOut.model_validate(j)
    if j.status in ("queued", "running"):
        prog = await jobs.read_progress(j.id)
        if prog:
            out.stage, out.progress = prog.get("stage"), int(prog.get("progress", 0))
    files = (j.result or {}).get("files") or {}
    base = (session_title or "smartcosmos").strip().replace(" ", "_")[:40] or "smartcosmos"
    for key, rel in files.items():
        name = f"{base}_{j.kind}.{rel.rsplit('.', 1)[-1]}" if key in FILE_KEYS_DOWNLOAD else None
        out.urls[key] = "/files/" + storage.sign(j.user_id, rel, name)
    return out


@router.get("/sessions/{session_id}/jobs", response_model=list[JobOut])
async def list_jobs(session_id: uuid.UUID, user: CurrentUser, db: DB, kind: str | None = None):
    s = await _own_session(db, user, session_id)
    q = select(ProcessingJob).where(ProcessingJob.session_id == s.id)
    if kind:
        q = q.where(ProcessingJob.kind == kind)
    rows = (await db.execute(q.order_by(ProcessingJob.created_at.desc()))).scalars().all()
    return [await _job_out(j, s.title) for j in rows]


@router.get("/jobs/{job_id}", response_model=JobOut)
async def get_job(job_id: uuid.UUID, user: CurrentUser, db: DB):
    j = await _own_job(db, user, job_id)
    s = await db.get(ImagingSession, j.session_id)
    return await _job_out(j, s.title if s else None)


def _estimate_stack_bytes(lights: list[AstroFrame]) -> int:
    ex = lights[0].exif or {}
    w, h = int(ex.get("width") or 6000), int(ex.get("height") or 4000)
    return w * h * 3 * 4 + 2_000_000  # FITS float32 em resolução cheia (depois do debayer) + previews


@router.post("/sessions/{session_id}/stack", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_stack(session_id: uuid.UUID, data: StackIn, user: CurrentUser, db: DB):
    s = await _own_session(db, user, session_id)
    running = await db.scalar(select(ProcessingJob.id).where(ProcessingJob.session_id == s.id, ProcessingJob.kind == "stack", ProcessingJob.status.in_(["queued", "running"])))
    if running:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um empilhamento em andamento nesta sessão.")
    frames = await _session_frames(db, s.id)
    d = diag.diagnose([_frame_dict(f) for f in frames], s.plan)
    if d["summary"]["pending"]:
        raise HTTPException(status.HTTP_409_CONFLICT, "Espere a análise de todos os arquivos terminar antes de empilhar.")
    judged = d["frames"]
    lights = [f for f in frames if f.frame_type == "light" and judged[str(f.id)]["decision"] == "accept"]
    if len(lights) < 2:
        raise HTTPException(status.HTTP_409_CONFLICT, "São precisos pelo menos 2 lights aceitos para empilhar.")
    lights.sort(key=lambda f: -(judged[str(f.id)]["score"] or 0))  # o melhor vira a referência
    plan = await db.get(Plan, user.plan_id)
    limited = None
    if plan.max_lights_per_stack and len(lights) > plan.max_lights_per_stack:
        limited = len(lights)
        lights = lights[: plan.max_lights_per_stack]

    def ready(t):
        return [str(f.id) for f in frames if f.frame_type == t and f.status == "ready"]

    params = {
        "light_ids": [str(f.id) for f in lights],
        "dark_ids": ready("dark") if data.use_darks else [],
        "flat_ids": ready("flat") if data.use_flats else [],
        "bias_ids": ready("bias") if data.use_bias else [],
        "rejection": data.rejection, "sigma_low": data.sigma_low, "sigma_high": data.sigma_high,
        "limited_from": limited,
    }
    reservations = {}
    try:
        reservations["full_stacks"] = str((await quota_service.reserve(db, user, "full_stacks", 1, ttl_minutes=360)).id)
        reservations["storage_bytes"] = str((await quota_service.reserve(db, user, "storage_bytes", _estimate_stack_bytes(lights), ttl_minutes=360)).id)
    except quota_service.QuotaExceeded as exc:
        await db.rollback()
        raise _quota_error(exc)
    job = ProcessingJob(user_id=user.id, session_id=s.id, kind="stack", params=params, reservations=reservations)
    db.add(job)
    await db.commit()
    await db.refresh(job)
    await jobs.enqueue("stack", job.id)
    return await _job_out(job, s.title)


async def _trim_previews(db, user, source_id: uuid.UUID) -> None:
    rows = (await db.execute(select(ProcessingJob).where(
        ProcessingJob.source_job_id == source_id, ProcessingJob.kind == "process_preview", ProcessingJob.status.in_(["done", "failed", "cancelled"]),
    ).order_by(ProcessingJob.created_at.desc()))).scalars().all()
    for j in rows[KEEP_PREVIEWS - 1:]:
        await _delete_job(db, user, j)


@router.post("/jobs/{job_id}/process", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_process(job_id: uuid.UUID, data: ProcessIn, user: CurrentUser, db: DB):
    src = await _own_job(db, user, job_id)
    if src.kind != "stack" or src.status != "done":
        raise HTTPException(status.HTTP_409_CONFLICT, "O tratamento parte de um empilhamento concluído.")
    s = await db.get(ImagingSession, src.session_id)
    params = {"preset": data.preset, "params": resolve_params(data.preset, data.overrides.model_dump(exclude_none=True))}
    reservations = {}
    kind = "process_preview" if data.preview else "process"
    if not data.preview:
        plan = await db.get(Plan, user.plan_id)
        params.update(formats=list(dict.fromkeys(data.formats)), max_export_px=plan.max_export_px)
        w, h = src.result.get("width", 6000), src.result.get("height", 4000)
        estimate = w * h * 3 * (2 * ("tiff" in data.formats) + 2 * ("png" in data.formats) + 4 * ("fits" in data.formats) + 1) + 2_000_000
        try:
            reservations["storage_bytes"] = str((await quota_service.reserve(db, user, "storage_bytes", estimate, ttl_minutes=240)).id)
        except quota_service.QuotaExceeded as exc:
            await db.rollback()
            raise _quota_error(exc)
    else:
        await _trim_previews(db, user, src.id)
    job = ProcessingJob(user_id=user.id, session_id=src.session_id, kind=kind, source_job_id=src.id, params=params, reservations=reservations)
    db.add(job)
    await db.commit()
    await db.refresh(job)
    await jobs.enqueue(kind, job.id)
    return await _job_out(job, s.title if s else None)


@router.post("/sessions/{session_id}/copilot", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_copilot(session_id: uuid.UUID, data: CopilotIn, user: CurrentUser, db: DB):
    s = await _own_session(db, user, session_id)
    frames = await _session_frames(db, s.id)
    if not frames:
        raise HTTPException(status.HTTP_409_CONFLICT, "Envie os frames da sessão antes de pedir o relatório do Copiloto.")
    d = diag.diagnose([_frame_dict(f) for f in frames], s.plan)
    stack_result, process_report = None, None
    if data.stack_job_id:
        stack_job = await _own_job(db, user, data.stack_job_id)
        if stack_job.session_id != s.id or stack_job.kind != "stack" or stack_job.status != "done":
            raise HTTPException(status.HTTP_409_CONFLICT, "Escolha um empilhamento concluído desta sessão.")
        stack_result = stack_job.result
        last = await db.scalar(select(ProcessingJob).where(ProcessingJob.source_job_id == stack_job.id, ProcessingJob.status == "done")
                               .order_by(ProcessingJob.created_at.desc()).limit(1))
        if last is not None:
            process_report = {"preset": last.params.get("preset"), **(last.result.get("report") or {})}
    facts = copilot.build_facts({"night_date": s.night_date.isoformat(), "target_key": s.target_key, "plan": s.plan}, d, stack_result, process_report)
    try:
        res = await quota_service.reserve(db, user, "ai_reports", 1, ttl_minutes=30)
    except quota_service.QuotaExceeded as exc:
        await db.rollback()
        raise _quota_error(exc)
    job = ProcessingJob(user_id=user.id, session_id=s.id, kind="copilot", source_job_id=data.stack_job_id,
                        params={"facts": facts, "prompt": copilot.build_prompt(facts)}, reservations={"ai_reports": str(res.id)})
    db.add(job)
    await db.commit()
    await db.refresh(job)
    await jobs.enqueue("copilot", job.id)
    return await _job_out(job, s.title)


@router.post("/jobs/{job_id}/cancel", response_model=JobOut)
async def cancel_job(job_id: uuid.UUID, user: CurrentUser, db: DB):
    j = await _own_job(db, user, job_id)
    if j.status not in ("queued", "running"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Este processamento já terminou.")
    await jobs.request_cancel(j.id)
    if j.status == "queued":
        await jobs.fail(db, j.id, "Cancelado por você.", cancelled=True)
        await db.refresh(j)
    return await _job_out(j)


async def _delete_job(db, user, j: ProcessingJob) -> None:
    for child in (await db.execute(select(ProcessingJob).where(ProcessingJob.source_job_id == j.id))).scalars().all():
        await _delete_job(db, user, child)
    for res_id in (j.reservations or {}).values():
        await quota_service.release(db, user, uuid.UUID(res_id))
    storage.delete_tree(storage.job_rel(j.user_id, j.session_id, j.id))
    if j.storage_bytes:
        await quota_service.free_storage(db, user, j.storage_bytes)
    await db.delete(j)
    await db.flush()


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(job_id: uuid.UUID, user: CurrentUser, db: DB):
    j = await _own_job(db, user, job_id)
    if j.status in ("queued", "running"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Cancele o processamento antes de excluir.")
    await _delete_job(db, user, j)
    await db.commit()


async def purge_session(db, user, session: ImagingSession) -> None:
    """Antes de apagar uma sessão: arquivos do volume e cota de armazenamento (as linhas caem em cascata)."""
    frames = (await db.execute(select(AstroFrame).where(AstroFrame.session_id == session.id))).scalars().all()
    job_rows = (await db.execute(select(ProcessingJob).where(ProcessingJob.session_id == session.id))).scalars().all()
    total = sum(f.size_bytes for f in frames) + sum(j.storage_bytes for j in job_rows)
    for j in job_rows:
        if j.status in ("queued", "running"):
            await jobs.request_cancel(j.id)
        for res_id in (j.reservations or {}).values():
            await quota_service.release(db, user, uuid.UUID(res_id))
    await db.execute(delete(ProcessingJob).where(ProcessingJob.session_id == session.id, ProcessingJob.source_job_id.is_not(None)))
    storage.delete_tree(storage.session_rel(user.id, session.id))
    if total:
        await quota_service.free_storage(db, user, total)
