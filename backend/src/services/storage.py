"""Arquivos do usuário no volume (STORAGE_ROOT). O banco guarda só caminhos RELATIVOS, sempre sob `u/<user_id>/`.

Layout:
    u/<user>/s/<sessão>/frames/<frame>.<ext>     original enviado
    u/<user>/s/<sessão>/previews/<frame>.jpg     preview com stretch automático
    u/<user>/s/<sessão>/thumbs/<frame>.jpg       miniatura
    u/<user>/s/<sessão>/jobs/<job>/...           saídas de empilhamento e tratamento
    tmp/<job>/                                   rascunho do worker (apagado no fim e pelo beat)

O navegador não manda o token num <img>: a API entrega links assinados (JWT curto, `typ=file`) que valem só para um
arquivo daquela pessoa.
"""
import shutil
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt

from ..core.config import settings
from ..core.security import ALGORITHM


def root() -> Path:
    return Path(settings.STORAGE_ROOT).resolve()


def session_rel(user_id: uuid.UUID, session_id: uuid.UUID) -> str:
    return f"u/{user_id}/s/{session_id}"


def frame_rel(user_id: uuid.UUID, session_id: uuid.UUID, frame_id: uuid.UUID, ext: str) -> str:
    return f"{session_rel(user_id, session_id)}/frames/{frame_id}.{ext}"


def preview_rel(user_id: uuid.UUID, session_id: uuid.UUID, frame_id: uuid.UUID) -> str:
    return f"{session_rel(user_id, session_id)}/previews/{frame_id}.jpg"


def thumb_rel(user_id: uuid.UUID, session_id: uuid.UUID, frame_id: uuid.UUID) -> str:
    return f"{session_rel(user_id, session_id)}/thumbs/{frame_id}.jpg"


def job_rel(user_id: uuid.UUID, session_id: uuid.UUID, job_id: uuid.UUID) -> str:
    return f"{session_rel(user_id, session_id)}/jobs/{job_id}"


def tmp_dir(job_id: uuid.UUID | str) -> Path:
    p = root() / "tmp" / str(job_id)
    p.mkdir(parents=True, exist_ok=True)
    return p


def abs_path(rel: str) -> Path:
    """Caminho absoluto de um relativo, recusando qualquer coisa fora do STORAGE_ROOT."""
    base = root()
    p = (base / rel).resolve()
    if base != p and base not in p.parents:
        raise ValueError("caminho fora do armazenamento")
    return p


def ensure_parent(rel: str) -> Path:
    p = abs_path(rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def delete(rel: str | None) -> None:
    if rel:
        abs_path(rel).unlink(missing_ok=True)


def delete_tree(rel: str) -> None:
    shutil.rmtree(abs_path(rel), ignore_errors=True)


def tree_size(rel: str) -> int:
    p = abs_path(rel)
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.exists() else 0


def sign(user_id: uuid.UUID, rel: str, download_name: str | None = None) -> str:
    now = datetime.now(timezone.utc)
    claims = {"typ": "file", "sub": str(user_id), "p": rel, "iat": now, "exp": now + timedelta(minutes=settings.FILE_URL_TTL_MINUTES)}
    if download_name:
        claims["n"] = download_name
    return jwt.encode(claims, settings.SECRET_KEY, algorithm=ALGORITHM)


def verify(token: str) -> tuple[str, str | None] | None:
    """Devolve (caminho relativo, nome para download) se o link for válido e do dono certo."""
    try:
        claims = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    rel = claims.get("p", "")
    if claims.get("typ") != "file" or not rel.startswith(f"u/{claims.get('sub')}/"):
        return None
    return rel, claims.get("n")
