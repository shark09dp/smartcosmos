"""IA que vê e IA que cria (fila ai): avaliação visual do tratamento e modo criativo. Regras em D-012."""
import asyncio
import io
import logging
import uuid

from sqlalchemy import select

from ..models.processing import ProcessingJob
from ..models.user import User
from ..services import creative, jobs, photo_review, storage
from .celery_app import celery_app
from .processing_tasks import AI_RETRY_WAITS_S, UNEXPECTED, _db, _fail, _finish, _start

log = logging.getLogger(__name__)


async def _retry(db, call):
    """Repete quando o provedor está só sobrecarregado. O registro de uso de cada tentativa fica."""
    from ..services.ai.router import AIUnavailable

    for wait in (*AI_RETRY_WAITS_S, None):
        try:
            return await call()
        except AIUnavailable as exc:
            await db.commit()
            if wait is None or not exc.busy:
                raise
            await asyncio.sleep(wait)


def _run(job_id: str, body) -> str:
    from ..services.ai.router import AIUnavailable

    jid = uuid.UUID(job_id)
    ctx = _start(jid)
    if ctx is None:
        return "skipped"
    try:
        body(jid, ctx["job"], ctx["source"])
        return "done"
    except jobs.Cancelled:
        _fail(jid, "Cancelado por você.", cancelled=True)
        return "cancelled"
    except (AIUnavailable, creative.EditRejected) as exc:
        _fail(jid, str(exc))
    except FileNotFoundError:
        _fail(jid, "A imagem de origem não está mais disponível. Gere o tratamento de novo.")
    except Exception:
        log.exception("visual %s", job_id)
        _fail(jid, UNEXPECTED)
    return "failed"


def _file(job: ProcessingJob | None, *keys: str):
    files = ((job.result if job else None) or {}).get("files") or {}
    for k in keys:
        if files.get(k):
            path = storage.abs_path(files[k])
            if path.is_file():
                return path
    raise FileNotFoundError(keys)


@celery_app.task(name="src.workers.visual_tasks.run_photo_review", time_limit=900, soft_time_limit=870)
def run_photo_review(job_id: str) -> str:
    def body(jid, job, source):
        from ..services.ai.router import AIUnavailable, generate_for_task

        async def stack(db):
            return await db.scalar(select(ProcessingJob).where(ProcessingJob.id == source.source_job_id, ProcessingJob.user_id == job.user_id))

        progress = jobs.ProgressReporter(jid)
        progress("Preparando as imagens", 0.1)
        origin = _db(stack)
        first = ("frame", "before") if (source.result.get("report") or {}).get("source") == "frame" else ("before", "frame")
        pics = photo_review.images(_file(source, "after"), _file(origin, *first))
        progress("A IA está olhando a foto", 0.3)
        p = job.params

        async def call(db):
            user = await db.get(User, job.user_id)

            async def once():
                res = await generate_for_task(db, user, "photo_review", system=photo_review.SYSTEM, prompt=p["prompt"], images=pics, schema=photo_review.SCHEMA)
                await db.commit()
                return res

            for attempt in (1, 2):   # resposta fora do formato: uma segunda chance
                res = await _retry(db, once)
                try:
                    return {**photo_review.parse(res.text, p["preset"], p["params"]), "model": res.model}
                except ValueError:
                    if attempt == 2:
                        raise AIUnavailable("A IA respondeu fora do formato esperado. Tente de novo.") from None

        _finish(jid, {"review": _db(call), "ai_generated": True}, storage.job_rel(job.user_id, job.session_id, jid))

    return _run(job_id, body)


@celery_app.task(name="src.workers.visual_tasks.run_creative", time_limit=900, soft_time_limit=870)
def run_creative(job_id: str) -> str:
    def body(jid, job, source):
        from PIL import Image

        from ..services.ai.router import generate_image_for_task

        progress = jobs.ProgressReporter(jid)
        p = job.params
        photo = _file(source, "jpg", "after")
        model = None

        def ai_image(prompt: str, images: list[bytes], ratio: str | None) -> bytes:
            nonlocal model

            async def call(db):
                user = await db.get(User, job.user_id)

                async def once():
                    res = await generate_image_for_task(db, user, "creative_image", prompt=prompt, images=images, aspect_ratio=ratio, image_size=p.get("image_size", "1K"))
                    await db.commit()
                    return res

                return await _retry(db, once)

            res = _db(call)
            model = res.model
            return res.data

        report: dict = {}
        if p["kind"] == "cleanup":
            progress("A IA está limpando a área marcada", 0.2)
            edited = ai_image(creative.cleanup_prompt(p["targets"]), creative.cleanup_inputs(photo, p["regions"]), None)
            progress("Conferindo e juntando com a foto original", 0.8)
            out, report = creative.apply_cleanup(photo, edited, p["regions"])
        else:
            fmt, ai = p["format"], p["background"] == "ai"
            progress("Criando o fundo" if ai else "Montando", 0.2)
            if ai:
                with Image.open(io.BytesIO(ai_image(creative.background_prompt(p["style"], p.get("mood") or ""), [], creative.FORMATS[fmt]["ratio"]))) as im:
                    bg = im.convert("RGB")
            else:
                bg = creative.gradient(creative.FORMATS[fmt]["size"], p["style"])
            progress("Colocando a sua foto", 0.8)
            out = creative.compose_card(photo, fmt, bg, p.get("title") or "", p.get("subtitle") or "", p.get("surface", False), ai)
        rel = storage.job_rel(job.user_id, job.session_id, jid)
        creative.save_result(out, storage.ensure_parent(f"{rel}/creative.jpg"), storage.ensure_parent(f"{rel}/thumb.jpg"))
        _finish(jid, {"files": {"jpg": f"{rel}/creative.jpg", "view": f"{rel}/creative.jpg", "thumb": f"{rel}/thumb.jpg"}, "report": report, "width": out.width, "height": out.height,
                      "ai_generated": model is not None, "model": model}, rel)

    return _run(job_id, body)
