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
from ..schemas.processing import AnalyzeIn, CopilotIn, FrameBulk, FrameOut, FrameType, FrameUpdate, JobOut, ProcessIn, StackIn, StackMode, UploadIn
from ..services import copilot, custom_targets, jobs, night_copilot, quota_service, storage, treatment_advisor, treatment_knowledge
from ..services.astro.catalog import TARGETS_BY_KEY
from ..services.frames import diagnosis as diag
from ..services.frames import preflight
from ..services.frames.formats import SUPPORTED_EXTS, ext_of, family
from ..services.imaging_options import PRESET_LABELS, PRESETS, SURFACE_PRESETS, required_preset, resolve_params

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


def _max_mb(ext: str) -> int:
    return settings.MAX_VIDEO_MB if family(ext) == "video" else settings.MAX_UPLOAD_MB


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
        "max_video_mb": settings.MAX_VIDEO_MB,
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
        entry = by_session.setdefault(sid, {"counts": {"light": 0, "dark": 0, "flat": 0, "bias": 0, "flat_dark": 0}, "size_bytes": 0})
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
         **by_session.get(s.id, {"counts": {"light": 0, "dark": 0, "flat": 0, "bias": 0, "flat_dark": 0}, "size_bytes": 0}),
         "stack_thumb_url": last_stack.get(s.id)}
        for s in sessions
    ]


# ---------------------------------------------------------------- frames

def _target_kind(s: ImagingSession) -> str | None:
    target = TARGETS_BY_KEY.get(s.target_key or "")
    return target.kind if target else ((s.plan or {}).get("target") or {}).get("kind")


def _frame_dict(f: AstroFrame) -> dict:
    return {"id": f.id, "frame_type": f.frame_type, "status": f.status, "exif": f.exif or {}, "metrics": f.metrics or {}, "user_decision": f.user_decision}


async def _session_frames(db, session_id: uuid.UUID) -> list[AstroFrame]:
    q = select(AstroFrame).where(AstroFrame.session_id == session_id).order_by(AstroFrame.captured_at.asc().nulls_last(), AstroFrame.filename)
    return list((await db.execute(q)).scalars().all())


def _frame_out(f: AstroFrame, judged: dict | None, retention_days: int | None = None) -> FrameOut:
    from datetime import timedelta

    out = FrameOut.model_validate(f)
    if f.status != "archived":
        out.original_url = "/files/" + storage.sign(f.user_id, f.path, f.filename)
        if retention_days and f.created_at:
            out.expires_at = f.created_at + timedelta(days=retention_days)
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
    d = diag.diagnose([_frame_dict(f) for f in frames], s.plan, _target_kind(s))
    retention = await db.scalar(select(Plan.retention_days_raw).where(Plan.id == user.plan_id))
    return [_frame_out(f, d["frames"].get(str(f.id)), retention) for f in frames]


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
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, f"Formato não suportado ({ext or 'sem extensão'}). Envie RAW da câmera, FITS, TIFF, JPG ou vídeo (SER, AVI, MP4, MOV).")
    try:
        length = int(request.headers.get("content-length", ""))
    except ValueError:
        raise HTTPException(status.HTTP_411_LENGTH_REQUIRED, "Tamanho do arquivo não informado.")
    max_bytes = _max_mb(ext) * 1024 * 1024
    if length <= 0:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Arquivo vazio.")
    if length > max_bytes:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Arquivo maior que {_max_mb(ext)} MB.")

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

    return await _store_upload(db, user, s, tmp, name, ext, size, sha.hexdigest(), frame_type, res.id, response)


async def _store_upload(db, user, s: ImagingSession, tmp: Path, name: str, ext: str, size: int, digest: str, frame_type: str,
                        reservation_id: uuid.UUID, response: Response) -> FrameOut:
    """Arquivo completo no rascunho: vira frame (ou devolve o que já existia com o mesmo conteúdo) e confirma a cota."""
    existing = await db.scalar(select(AstroFrame).where(AstroFrame.session_id == s.id, AstroFrame.sha256 == digest))
    if existing is None:
        fid = uuid.uuid4()
        rel = storage.frame_rel(user.id, s.id, fid, ext)
        dest = storage.ensure_parent(rel)
        os.replace(tmp, dest)
        frame = AstroFrame(id=fid, user_id=user.id, session_id=s.id, frame_type=frame_type, filename=name, ext=ext, path=rel,
                           size_bytes=size, sha256=digest, status="uploaded")
        db.add(frame)
        try:
            await quota_service.commit(db, user, reservation_id, size)
            await db.commit()
        except IntegrityError:  # o mesmo arquivo chegou em paralelo
            await db.rollback()
            storage.delete(rel)
            existing = await db.scalar(select(AstroFrame).where(AstroFrame.session_id == s.id, AstroFrame.sha256 == digest))
        else:
            await jobs.enqueue("analyze", frame.id)
            response.status_code = status.HTTP_201_CREATED
            return _frame_out(frame, None)
    tmp.unlink(missing_ok=True)
    await quota_service.release(db, user, reservation_id)
    await db.commit()
    response.status_code = status.HTTP_200_OK
    out = _frame_out(existing, None)
    out.duplicate = True
    return out


# ---------------------------------------------------------------- envio retomável (em partes)

UPLOAD_PART_MAX = 32 * 1024 * 1024
UPLOAD_PART_SUGGESTED = 8 * 1024 * 1024
UPLOAD_TTL_MINUTES = 26 * 60  # o rascunho some em 24 h (clean_tmp); a reserva de cota vence logo depois


def _upload_paths(upload_id: uuid.UUID) -> tuple[Path, Path]:
    base = storage.root() / "tmp"
    return base / f"up-{upload_id}.json", base / f"up-{upload_id}.part"


def _load_upload(user, upload_id: uuid.UUID) -> dict:
    import json

    meta_path, part = _upload_paths(upload_id)
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Envio não encontrado (pode ter expirado). Envie o arquivo de novo.")
    if meta.get("user_id") != str(user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Envio não encontrado (pode ter expirado). Envie o arquivo de novo.")
    meta["offset"] = part.stat().st_size if part.exists() else 0
    return meta


def _upload_state(upload_id: uuid.UUID, meta: dict) -> dict:
    return {"id": str(upload_id), "filename": meta["filename"], "size": meta["size"], "offset": meta["offset"], "part_bytes": UPLOAD_PART_SUGGESTED}


@router.post("/sessions/{session_id}/uploads", status_code=status.HTTP_201_CREATED)
async def start_upload(session_id: uuid.UUID, data: UploadIn, user: CurrentUser, db: DB):
    """Começa um envio em partes: reserva a cota do arquivo inteiro; as partes chegam por PUT /uploads/{id}."""
    import json
    from datetime import datetime, timezone

    s = await _own_session(db, user, session_id)
    name = Path(data.filename.replace("\\", "/")).name.strip()[:255]
    ext = ext_of(name)
    if not name or family(ext) is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, f"Formato não suportado ({ext or 'sem extensão'}). Envie RAW da câmera, FITS, TIFF, JPG ou vídeo (SER, AVI, MP4, MOV).")
    if data.size > _max_mb(ext) * 1024 * 1024:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Arquivo maior que {_max_mb(ext)} MB.")
    try:
        res = await quota_service.reserve(db, user, "storage_bytes", data.size, ttl_minutes=UPLOAD_TTL_MINUTES)
    except quota_service.QuotaExceeded as exc:
        raise _quota_error(exc)
    await db.commit()
    upload_id = uuid.uuid4()
    meta_path, part = _upload_paths(upload_id)
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    part.touch()
    meta = {"user_id": str(user.id), "session_id": str(s.id), "filename": name, "ext": ext, "size": data.size,
            "frame_type": data.frame_type, "reservation_id": str(res.id), "created": datetime.now(timezone.utc).isoformat()}
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    return _upload_state(upload_id, {**meta, "offset": 0})


@router.get("/uploads/{upload_id}")
async def upload_status(upload_id: uuid.UUID, user: CurrentUser):
    return _upload_state(upload_id, _load_upload(user, upload_id))


@router.put("/uploads/{upload_id}")
async def upload_part(upload_id: uuid.UUID, request: Request, response: Response, user: CurrentUser, db: DB,
                      offset: Annotated[int, Query(ge=0)]):
    """Uma parte do arquivo, crua no corpo. `offset` tem de ser o tamanho já recebido (senão 409 com o certo)."""
    meta = _load_upload(user, upload_id)
    if offset != meta["offset"]:
        raise HTTPException(status.HTTP_409_CONFLICT, {"message": "Parte fora de ordem.", "offset": meta["offset"]})
    _, part = _upload_paths(upload_id)
    received = 0
    limit = min(UPLOAD_PART_MAX, meta["size"] - offset)
    with open(part, "ab") as fh:
        async for chunk in request.stream():
            received += len(chunk)
            if received > limit:
                fh.truncate(offset)
                raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Parte maior que o permitido ou além do tamanho do arquivo.")
            await asyncio.to_thread(fh.write, chunk)
    new_offset = offset + received
    if new_offset < meta["size"]:
        return {"done": False, "offset": new_offset}
    # Completo: confere o conteúdo e vira frame.
    s = await _own_session(db, user, uuid.UUID(meta["session_id"]))

    def digest() -> str:
        h = hashlib.sha256()
        with open(part, "rb") as fh:
            for block in iter(lambda: fh.read(CHUNK * 8), b""):
                h.update(block)
        return h.hexdigest()

    meta_path, _ = _upload_paths(upload_id)
    frame = await _store_upload(db, user, s, part, meta["filename"], meta["ext"], meta["size"], await asyncio.to_thread(digest),
                                meta["frame_type"], uuid.UUID(meta["reservation_id"]), response)
    meta_path.unlink(missing_ok=True)
    response.status_code = status.HTTP_200_OK
    return {"done": True, "offset": new_offset, "frame": frame.model_dump(mode="json")}


@router.delete("/uploads/{upload_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_upload(upload_id: uuid.UUID, user: CurrentUser, db: DB):
    meta = _load_upload(user, upload_id)
    meta_path, part = _upload_paths(upload_id)
    part.unlink(missing_ok=True)
    meta_path.unlink(missing_ok=True)
    await quota_service.release(db, user, uuid.UUID(meta["reservation_id"]))
    await db.commit()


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
    elif data.action == "reanalyze":
        for f in rows:
            if f.status in ("ready", "failed"):
                f.status, f.error = "uploaded", None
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
    d = diag.diagnose([_frame_dict(f) for f in frames], s.plan, _target_kind(s))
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


def _estimate_stack_bytes(lights: list[AstroFrame], drizzle: int = 1) -> int:
    ex = lights[0].exif or {}
    w, h = int(ex.get("width") or 6000), int(ex.get("height") or 4000)
    return w * h * 3 * 4 * drizzle * drizzle + 2_000_000  # FITS float32 (depois do debayer; 4x maior com drizzle 2x) + previews


def _preflight(s: ImagingSession, frames: list[AstroFrame], judged: dict, mode: str) -> dict:
    dicts = [_frame_dict(f) for f in frames]
    accepted = [f for f in dicts if f["frame_type"] == "light" and f["status"] == "ready" and judged[str(f["id"])]["decision"] == "accept"]
    return preflight.check(dicts, accepted, _target_kind(s), mode)


@router.get("/sessions/{session_id}/stack/preflight")
async def stack_preflight(session_id: uuid.UUID, user: CurrentUser, db: DB, mode: StackMode = "auto"):
    """Método sugerido e avisos antes de processar. Não cria nada."""
    s = await _own_session(db, user, session_id)
    frames = await _session_frames(db, s.id)
    d = diag.diagnose([_frame_dict(f) for f in frames], s.plan, _target_kind(s))
    out = _preflight(s, frames, d["frames"], mode)
    out["pending"] = d["summary"]["pending"]
    out["can_start"] = out["can_start"] and not out["pending"]
    return out


@router.post("/sessions/{session_id}/stack", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_stack(session_id: uuid.UUID, data: StackIn, user: CurrentUser, db: DB):
    s = await _own_session(db, user, session_id)
    running = await db.scalar(select(ProcessingJob.id).where(ProcessingJob.session_id == s.id, ProcessingJob.kind == "stack", ProcessingJob.status.in_(["queued", "running"])))
    if running:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um empilhamento em andamento nesta sessão.")
    if s.id in data.extra_session_ids:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "A sessão atual já entra no empilhamento.")

    async def accepted(session: ImagingSession) -> tuple[list[AstroFrame], list[AstroFrame], dict]:
        frames = await _session_frames(db, session.id)
        d = diag.diagnose([_frame_dict(f) for f in frames], session.plan, _target_kind(session))
        if d["summary"]["pending"]:
            raise HTTPException(status.HTTP_409_CONFLICT, f"Espere a análise de todos os arquivos de \"{session.title}\" terminar antes de empilhar.")
        judged = d["frames"]
        good = [f for f in frames if f.frame_type == "light" and f.status == "ready" and judged[str(f.id)]["decision"] == "accept"]
        return frames, good, judged

    frames, lights, judged = await accepted(s)
    pre = _preflight(s, frames, judged, data.mode)
    mode = pre["mode"]
    if mode != "deep_sky" and data.extra_session_ids:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Juntar noites só funciona no método de céu profundo.")
    if mode != "deep_sky" or any(family(f.ext) == "video" for f in lights):
        pool = frames if mode == "mosaic" else lights   # o mosaico aproveita as fotos com a Lua cortada
        lights = [f for f in pool if str(f.id) in set(pre["use_ids"])]

    def calib_ids(frames: list[AstroFrame]) -> dict:
        bad = {str(f["id"]) for f in preflight.bad_flats([_frame_dict(f) for f in frames if f.frame_type == "flat"])}

        def ready(t):
            return [str(f.id) for f in frames if f.frame_type == t and f.status == "ready" and str(f.id) not in bad]

        return {"dark_ids": ready("dark") if data.use_darks else [], "flat_ids": ready("flat") if data.use_flats else [],
                "bias_ids": ready("bias") if data.use_bias else [], "flat_dark_ids": ready("flat_dark") if data.use_flat_darks else []}

    scored = [(judged[str(f.id)]["score"] or 0, f) for f in lights]
    groups = []
    for extra_id in dict.fromkeys(data.extra_session_ids):
        other = await _own_session(db, user, extra_id)
        o_frames, o_lights, o_judged = await accepted(other)
        if not o_lights:
            raise HTTPException(status.HTTP_409_CONFLICT, f"A sessão \"{other.title}\" não tem lights aceitos.")
        scored += [(o_judged[str(f.id)]["score"] or 0, f) for f in o_lights]
        groups.append({"session_id": str(other.id), "title": other.title, "light_ids": [str(f.id) for f in o_lights], **calib_ids(o_frames)})
    one_is_enough = mode == "single" or (mode == "planetary" and any(family(f.ext) == "video" for f in lights))
    if len(scored) < (1 if one_is_enough else 2):
        raise HTTPException(status.HTTP_409_CONFLICT, "São precisos pelo menos 2 lights aceitos para empilhar." if not one_is_enough else "Nenhum light aceito nesta sessão.")
    scored.sort(key=lambda t: -t[0])  # o melhor vira a referência
    all_lights = [f for _, f in scored]
    plan = await db.get(Plan, user.plan_id)
    limited = None
    if plan.max_lights_per_stack and len(all_lights) > plan.max_lights_per_stack:
        limited = len(all_lights)
        all_lights = all_lights[: plan.max_lights_per_stack]
    chosen = {str(f.id) for f in all_lights}
    for g in groups:
        g["light_ids"] = [i for i in g["light_ids"] if i in chosen]
    groups = [g for g in groups if g["light_ids"]]
    lights = all_lights

    params = {
        "light_ids": [str(f.id) for f in lights],
        **calib_ids(frames),
        "groups": groups,
        "rejection": data.rejection, "sigma_low": data.sigma_low, "sigma_high": data.sigma_high,
        "mode": mode, "suggested_mode": pre["suggested"], "keep_pct": data.keep_pct, "left_out": len(pre["left_ids"]), "ignored_flats": len(pre["ignored_flat_ids"]),
        "debayer": data.debayer, "cosmetic": data.cosmetic, "drizzle": data.drizzle if mode == "deep_sky" else 1, "pixfrac": data.pixfrac,
        "limited_from": limited,
        "hints": _hints(s, lights[0], None, await custom_targets.resolve(db, user.id, s.target_key)),
    }
    reservations = {}
    try:
        reservations["full_stacks"] = str((await quota_service.reserve(db, user, "full_stacks", 1, ttl_minutes=360)).id)
        reservations["storage_bytes"] = str((await quota_service.reserve(db, user, "storage_bytes", _estimate_stack_bytes(lights, 2 if mode in ("mosaic", "planetary") else data.drizzle), ttl_minutes=360)).id)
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
        # Prévia que virou peça criativa fica: apagá-la levaria a peça junto.
        if not await db.scalar(select(ProcessingJob.id).where(ProcessingJob.source_job_id == j.id, ProcessingJob.kind == "creative").limit(1)):
            await _delete_job(db, user, j)


@router.post("/jobs/{job_id}/process", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_process(job_id: uuid.UUID, data: ProcessIn, user: CurrentUser, db: DB):
    src = await _own_job(db, user, job_id)
    if src.kind != "stack" or src.status != "done":
        raise HTTPException(status.HTTP_409_CONFLICT, "O tratamento parte de um empilhamento concluído.")
    s = await db.get(ImagingSession, src.session_id)
    needed = required_preset(src.result)
    if needed and data.preset != needed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Este resultado pede o preset {PRESET_LABELS[needed]}.")
    if not needed and data.preset in SURFACE_PRESETS and (data.preset == "planet" or (src.result or {}).get("mode")):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"O preset {PRESET_LABELS[data.preset]} não serve para este resultado.")
    params = {"preset": data.preset, "source": data.source, "params": resolve_params(data.preset, data.overrides.model_dump(exclude_none=True))}
    analysis, _ = await _latest_analysis(db, src)
    astro_file = ((analysis or {}).get("astrometry") or {}).get("file")
    if astro_file:
        params["astrometry_file"] = astro_file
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
    d = diag.diagnose([_frame_dict(f) for f in frames], s.plan, _target_kind(s))
    stack_result, process_report = None, None
    if data.stack_job_id:
        stack_job = await _own_job(db, user, data.stack_job_id)
        if stack_job.session_id != s.id or stack_job.kind != "stack" or stack_job.status != "done":
            raise HTTPException(status.HTTP_409_CONFLICT, "Escolha um empilhamento concluído desta sessão.")
        stack_result = stack_job.result
        last = await db.scalar(select(ProcessingJob).where(ProcessingJob.source_job_id == stack_job.id, ProcessingJob.status == "done",
                                                           ProcessingJob.kind.in_(["process", "process_preview"]))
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


# ---------------------------------------------------------------- tratamento inteligente (análise e recomendação)

KIND_LABELS = {"galaxy": "galáxia", "nebula": "nebulosa", "planetary": "nebulosa planetária", "dark_nebula": "nebulosa escura",
               "region": "região de nebulosas", "milky_way": "Via Láctea", "cluster": "aglomerado aberto", "globular": "aglomerado globular"}


def _parse_sexagesimal(text, hours: bool) -> float | None:
    try:
        parts = [float(x) for x in str(text).replace(":", " ").replace("h", " ").replace("m", " ").replace("s", " ").replace("d", " ").split()]
    except ValueError:
        return None
    if not parts:
        return None
    sign = -1 if str(text).strip().startswith("-") else 1
    v = abs(parts[0]) + (parts[1] if len(parts) > 1 else 0) / 60 + (parts[2] if len(parts) > 2 else 0) / 3600
    return sign * v * (15 if hours else 1)


def _hints(session: ImagingSession, ref: AstroFrame | None, override: AnalyzeIn | None, custom=None) -> dict:
    """Centro e escala aproximados para o plate solving: o que o usuário digitou > cabeçalho do FITS > alvo da sessão;
    escala: digitada > cabeçalho (focal e pixel) > kit da sessão."""
    ex = (ref.exif if ref else None) or {}
    rig = (session.plan or {}).get("rig") or {}
    hints: dict = {}
    target_key = (override.target_key if override and override.target_key else None) or session.target_key
    target = TARGETS_BY_KEY.get(target_key or "") or (custom if custom is not None and custom.key == target_key else None)
    if override and override.ra_deg is not None and override.dec_deg is not None:
        hints.update(ra_deg=override.ra_deg, dec_deg=override.dec_deg, center_source="digitado")
    elif override and override.target_key and target:
        hints.update(ra_deg=target.ra_hours * 15, dec_deg=target.dec_deg, center_source=f"alvo {target.name}")
    elif isinstance(ex.get("ra_deg"), (int, float)) and isinstance(ex.get("dec_deg"), (int, float)):
        hints.update(ra_deg=float(ex["ra_deg"]), dec_deg=float(ex["dec_deg"]), center_source="cabeçalho do arquivo")
    elif ex.get("ra_str") and ex.get("dec_str") and _parse_sexagesimal(ex["ra_str"], True) is not None:
        hints.update(ra_deg=_parse_sexagesimal(ex["ra_str"], True), dec_deg=_parse_sexagesimal(ex["dec_str"], False), center_source="cabeçalho do arquivo")
    elif target:
        hints.update(ra_deg=target.ra_hours * 15, dec_deg=target.dec_deg, center_source=f"alvo {target.name}")
    if target:
        hints.update(target_key=target.key, target_name=target.name, target_kind=target.kind)
    if override and override.scale_arcsec:
        hints.update(scale_arcsec=override.scale_arcsec, scale_source="digitada")
    elif isinstance(ex.get("focal_mm"), (int, float)) and isinstance(ex.get("pixel_um"), (int, float)) and ex["focal_mm"] > 0:
        hints.update(scale_arcsec=round(206.265 * ex["pixel_um"] / ex["focal_mm"], 4), scale_source="cabeçalho do arquivo")
    elif rig.get("pixel_um") and rig.get("focal_mm"):
        hints.update(scale_arcsec=round(206.265 * rig["pixel_um"] / rig["focal_mm"], 4), scale_source=f"kit {rig.get('name') or ''}".strip())
    return hints


def _stack_hints(session: ImagingSession, ref: AstroFrame | None, override: AnalyzeIn | None, stack_job: ProcessingJob, custom=None) -> dict:
    """Dicas para um empilhamento: com drizzle 2x, a escala do pixel é a metade (exceto se o usuário digitou)."""
    hints = _hints(session, ref, override, custom)
    factor = int((stack_job.params or {}).get("drizzle", 1) or 1)
    if factor > 1 and hints.get("scale_arcsec") and not (override and override.scale_arcsec):
        hints["scale_arcsec"] = round(hints["scale_arcsec"] / factor, 4)
        hints["scale_source"] = f"{hints.get('scale_source', '')} (drizzle {factor}x)".strip()
    return hints


async def _latest_analysis(db, stack_job: ProcessingJob) -> tuple[dict | None, ProcessingJob | None]:
    """Análise mais recente: do job de análise (reanálise) ou a que veio com o empilhamento."""
    last = await db.scalar(select(ProcessingJob).where(ProcessingJob.source_job_id == stack_job.id, ProcessingJob.kind == "analysis")
                           .order_by(ProcessingJob.created_at.desc()).limit(1))
    if last is not None and last.status == "done":
        return last.result.get("analysis"), last
    return (stack_job.result or {}).get("analysis"), last


def _advice_context(stack_job: ProcessingJob, analysis: dict) -> dict:
    hints = analysis.get("hints") or {}
    r = stack_job.result or {}
    return {
        "target_kind": hints.get("target_kind"), "target_kind_label": KIND_LABELS.get(hints.get("target_kind") or ""),
        "mode": r.get("mode"), "quality": r.get("quality"),
        "target_name": hints.get("target_name"), "has_flats": bool((r.get("masters") or {}).get("flat")),
        "frames": len(r.get("used") or []), "integration_s": r.get("integration_s"), "calibration": list((r.get("masters") or {}).keys()),
    }


async def _stack_for(db, user, job_id: uuid.UUID) -> ProcessingJob:
    j = await _own_job(db, user, job_id)
    if j.kind != "stack" or j.status != "done":
        raise HTTPException(status.HTTP_409_CONFLICT, "A análise parte de um empilhamento concluído.")
    return j


@router.get("/jobs/{job_id}/advice")
async def treatment_advice(job_id: uuid.UUID, user: CurrentUser, db: DB):
    """Problemas da imagem e o tratamento recomendado (determinístico), mais a última explicação da IA, se houver."""
    j = await _stack_for(db, user, job_id)
    s = await db.get(ImagingSession, j.session_id)
    analysis, analysis_job = await _latest_analysis(db, j)
    out: dict = {"analysis": analysis, "advice": None, "analysis_job": None, "ai": None,
                 "error": (j.result or {}).get("analysis_error") if analysis is None else None}
    if analysis_job is not None:
        out["analysis_job"] = (await _job_out(analysis_job, s.title if s else None)).model_dump(mode="json")
    if analysis:
        out["advice"] = treatment_advisor.advise(analysis, _advice_context(j, analysis))
        ai_job = await db.scalar(select(ProcessingJob).where(ProcessingJob.source_job_id == j.id, ProcessingJob.kind == "treatment_ai")
                                 .order_by(ProcessingJob.created_at.desc()).limit(1))
        if ai_job is not None:
            out["ai"] = (await _job_out(ai_job, s.title if s else None)).model_dump(mode="json")
    if s is not None:
        ref = None
        light_ids = (j.params or {}).get("light_ids") or []
        if light_ids:
            ref = await db.get(AstroFrame, uuid.UUID(light_ids[0]))
        custom = await custom_targets.resolve(db, user.id, s.target_key)
        out["default_hints"] = _stack_hints(s, ref if ref is not None and ref.user_id == user.id else None, None, j, custom)
    return out


@router.post("/jobs/{job_id}/analyze", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def analyze_stack(job_id: uuid.UUID, data: AnalyzeIn, user: CurrentUser, db: DB):
    j = await _stack_for(db, user, job_id)
    running = await db.scalar(select(ProcessingJob.id).where(ProcessingJob.source_job_id == j.id, ProcessingJob.kind == "analysis",
                                                             ProcessingJob.status.in_(["queued", "running"])))
    if running:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma análise em andamento para este empilhamento.")
    s = await db.get(ImagingSession, j.session_id)
    custom = await custom_targets.resolve(db, user.id, data.target_key or s.target_key)
    if data.target_key and data.target_key not in TARGETS_BY_KEY and custom is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Alvo desconhecido.")
    light_ids = (j.params or {}).get("light_ids") or []
    ref = await db.get(AstroFrame, uuid.UUID(light_ids[0])) if light_ids else None
    hints = _stack_hints(s, ref if ref is not None and ref.user_id == user.id else None, data, j, custom)
    # Análises antigas deste empilhamento saem (só a última vale).
    for old in (await db.execute(select(ProcessingJob).where(ProcessingJob.source_job_id == j.id, ProcessingJob.kind == "analysis"))).scalars().all():
        await _delete_job(db, user, old)
    job = ProcessingJob(user_id=user.id, session_id=j.session_id, kind="analysis", source_job_id=j.id, params={"hints": hints})
    db.add(job)
    await db.commit()
    await db.refresh(job)
    await jobs.enqueue("analysis", job.id)
    return await _job_out(job, s.title if s else None)


@router.post("/jobs/{job_id}/advice/ai", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def treatment_advice_ai(job_id: uuid.UUID, user: CurrentUser, db: DB):
    """A IA explica o diagnóstico e os ajustes já escolhidos (não muda nenhum valor)."""
    j = await _stack_for(db, user, job_id)
    analysis, _ = await _latest_analysis(db, j)
    if not analysis:
        raise HTTPException(status.HTTP_409_CONFLICT, "Analise a imagem antes de pedir a explicação.")
    ctx = _advice_context(j, analysis)
    advice = treatment_advisor.advise(analysis, ctx)
    try:
        res = await quota_service.reserve(db, user, "ai_reports", 1, ttl_minutes=30)
    except quota_service.QuotaExceeded as exc:
        await db.rollback()
        raise _quota_error(exc)
    for old in (await db.execute(select(ProcessingJob).where(ProcessingJob.source_job_id == j.id, ProcessingJob.kind == "treatment_ai",
                                                             ProcessingJob.status.in_(["done", "failed", "cancelled"])))).scalars().all():
        await _delete_job(db, user, old)
    job = ProcessingJob(user_id=user.id, session_id=j.session_id, kind="treatment_ai", source_job_id=j.id,
                        params={"ai_task": "treatment_advice", "prompt": treatment_knowledge.build_prompt(analysis, advice, ctx)},
                        reservations={"ai_reports": str(res.id)})
    db.add(job)
    await db.commit()
    await db.refresh(job)
    await jobs.enqueue("treatment_ai", job.id)
    s = await db.get(ImagingSession, j.session_id)
    return await _job_out(job, s.title if s else None)


# ---------------------------------------------------------------- Copiloto da noite (planejador)

async def _last_night_copilot(db, s: ImagingSession) -> ProcessingJob | None:
    return await db.scalar(select(ProcessingJob).where(ProcessingJob.session_id == s.id, ProcessingJob.kind == "night_copilot")
                           .order_by(ProcessingJob.created_at.desc()).limit(1))


@router.get("/sessions/{session_id}/night-copilot", response_model=JobOut | None)
async def get_night_copilot(session_id: uuid.UUID, user: CurrentUser, db: DB):
    s = await _own_session(db, user, session_id)
    j = await _last_night_copilot(db, s)
    return await _job_out(j, s.title) if j else None


@router.post("/sessions/{session_id}/night-copilot", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def ask_night_copilot(session_id: uuid.UUID, user: CurrentUser, db: DB):
    """A IA conta a noite planejada em linguagem simples, só com os fatos do plano salvo (sem coordenadas)."""
    s = await _own_session(db, user, session_id)
    if not (s.plan or {}).get("night"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta sessão não tem plano da noite (escolha um local e recalcule).")
    last = await _last_night_copilot(db, s)
    if last is not None and last.status in ("queued", "running"):
        raise HTTPException(status.HTTP_409_CONFLICT, "O Copiloto já está escrevendo para esta sessão.")
    try:
        res = await quota_service.reserve(db, user, "ai_reports", 1, ttl_minutes=30)
    except quota_service.QuotaExceeded as exc:
        await db.rollback()
        raise _quota_error(exc)
    for old in (await db.execute(select(ProcessingJob).where(ProcessingJob.session_id == s.id, ProcessingJob.kind == "night_copilot"))).scalars().all():
        await _delete_job(db, user, old)
    job = ProcessingJob(user_id=user.id, session_id=s.id, kind="night_copilot",
                        params={"ai_task": "session_advice",
                                "prompt": night_copilot.build_prompt(s.title, s.night_date.strftime("%d/%m/%Y"), s.plan)},
                        reservations={"ai_reports": str(res.id)})
    db.add(job)
    await db.commit()
    await db.refresh(job)
    await jobs.enqueue("night_copilot", job.id)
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
