"""Tarefas das Fases 3 e 4: análise de frame (light), empilhamento e tratamento (heavy; preview na light) e Copiloto (ai).

As bibliotecas científicas são importadas DENTRO das tarefas: este módulo também é carregado pelo beat e pelo worker
de IA, que usam a imagem leve (sem astropy, rawpy, sep...).
Banco: cada fase abre e fecha a própria conexão (`_db`); o cálculo pesado roda fora de qualquer transação.
"""
import asyncio
import logging
import shutil
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from ..core.config import settings
from ..models.processing import AstroFrame, ProcessingJob
from ..models.user import User
from ..services import jobs, storage
from ..services.frames.formats import ext_of, family
from ..services.imaging_options import required_preset
from ..services.treatment_knowledge import TREATMENT_SYSTEM
from .celery_app import celery_app

log = logging.getLogger(__name__)
AI_RETRY_WAITS_S = (20, 45)   # provedor sobrecarregado (comum no plano gratuito): espera e tenta de novo
UNEXPECTED = "Erro inesperado no processamento. Tente de novo; se repetir, veja o log do worker."


def _db(fn):
    async def run():
        engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
        try:
            async with AsyncSession(engine, expire_on_commit=False) as db:
                out = await fn(db)
                await db.commit()
                return out
        finally:
            await engine.dispose()

    return asyncio.run(run())


# ------------------------------------------------------------------ análise de frame (fila light)

TYPE_HINTS = (("darkflat", "flat_dark"), ("flatdark", "flat_dark"), ("dark flat", "flat_dark"), ("flat dark", "flat_dark"),
              ("dark", "dark"), ("flat", "flat"), ("bias", "bias"), ("offset", "bias"), ("light", "light"))


@celery_app.task(name="src.workers.processing_tasks.analyze_frame", time_limit=600, soft_time_limit=540)
def analyze_frame(frame_id: str) -> str:
    fid = uuid.UUID(frame_id)

    async def load(db):
        f = await db.get(AstroFrame, fid, with_for_update=True)
        if f is None:
            return None
        f.status, f.error = "analyzing", None
        return {"path": f.path, "user_id": f.user_id, "session_id": f.session_id, "frame_type": f.frame_type}

    info = _db(load)
    if info is None:
        return "missing"
    from ..services.imaging import io as imgio
    from ..services.imaging import metrics, stretch

    try:
        source = storage.abs_path(info["path"])
        is_video = family(ext_of(source.name)) == "video"
        if is_video:
            from ..services.imaging import planetary

            if info["frame_type"] != "light":
                raise imgio.UnreadableFrame("Vídeo só serve como light (planeta ou Lua).")
            frame, m, meta = planetary.measure_video(source)
        else:
            frame = imgio.read_frame(source)
            meta = imgio.read_metadata(source, frame)
        frame_type = info["frame_type"]
        hint = str(meta.get("image_type") or "").lower()
        detected = next((t for word, t in TYPE_HINTS if word in hint), None)
        if detected and detected != frame_type:
            frame_type = detected  # o cabeçalho FITS (IMAGETYP) diz o tipo melhor que a escolha em lote
        if not is_video:
            m = metrics.measure_light(frame) if frame_type == "light" else metrics.measure_calibration(frame)
        if frame_type == "light" and not is_video:
            from ..services.imaging import lunar

            m["disk"] = lunar.measure_disk(frame)  # None = sem disco da Lua (céu profundo)
        stretch.save_previews(
            _display(planetary.to_rgb_linear(frame), "planetary") if is_video else stretch.display_rgb(frame),
            storage.ensure_parent(storage.preview_rel(info["user_id"], info["session_id"], fid)),
            storage.ensure_parent(storage.thumb_rel(info["user_id"], info["session_id"], fid)),
        )
        error = None
    except imgio.UnreadableFrame as exc:
        error, meta, m, frame_type = str(exc), {}, {}, info["frame_type"]
    except Exception:
        log.exception("analyze_frame %s", frame_id)
        error, meta, m, frame_type = "Não foi possível ler este arquivo.", {}, {}, info["frame_type"]

    async def save(db):
        f = await db.get(AstroFrame, fid, with_for_update=True)
        if f is None:
            return
        f.frame_type = frame_type
        f.exif = meta
        f.metrics = m
        f.status = "failed" if error else "ready"
        f.error = error
        f.has_preview = error is None
        taken = meta.get("date_taken")
        if isinstance(taken, str):
            try:
                f.captured_at = datetime.fromisoformat(taken.replace("Z", "+00:00"))
            except ValueError:
                pass

    _db(save)
    return "failed" if error else "ready"


# ------------------------------------------------------------------ helpers de job

def _start(job_id: uuid.UUID) -> dict | None:
    async def run(db):
        job = await jobs.start(db, job_id)
        if job is None:
            return None
        user = await db.get(User, job.user_id)
        src = await db.get(ProcessingJob, job.source_job_id) if job.source_job_id else None
        return {"job": job, "plan_id": user.plan_id, "source": src}

    return _db(run)


def _fail(job_id: uuid.UUID, message: str, cancelled: bool = False) -> None:
    _db(lambda db: jobs.fail(db, job_id, message, cancelled))


def _finish(job_id: uuid.UUID, result: dict, rel_dir: str) -> None:
    size = storage.tree_size(rel_dir)
    _db(lambda db: jobs.finish(db, job_id, result, size))


def _guard(job_id: uuid.UUID, body) -> str:
    """Roda o corpo do job e transforma qualquer saída em status (cancelado, falha com mensagem, erro inesperado)."""
    from ..services.imaging.io import UnreadableFrame
    from ..services.imaging.stack import StackError

    try:
        body()
        return "done"
    except jobs.Cancelled:
        _fail(job_id, "Cancelado por você.", cancelled=True)
        return "cancelled"
    except (StackError, UnreadableFrame) as exc:
        _fail(job_id, str(exc))
        return "failed"
    except MemoryError:
        _fail(job_id, "Memória insuficiente no worker para este tamanho de imagem. Tente com menos frames.")
        return "failed"
    except Exception:
        log.exception("job %s", job_id)
        _fail(job_id, UNEXPECTED)
        return "failed"
    finally:
        shutil.rmtree(storage.root() / "tmp" / str(job_id), ignore_errors=True)


# ------------------------------------------------------------------ empilhamento (fila heavy)

@celery_app.task(name="src.workers.processing_tasks.run_stack", time_limit=4 * 3600, soft_time_limit=4 * 3600 - 60)
def run_stack(job_id: str) -> str:
    jid = uuid.UUID(job_id)
    ctx = _start(jid)
    if ctx is None:
        return "skipped"
    job: ProcessingJob = ctx["job"]

    async def frames(db):
        keys = ("light_ids", "dark_ids", "flat_ids", "bias_ids", "flat_dark_ids")
        ids = [uuid.UUID(x) for k in keys for x in job.params.get(k, [])]
        ids += [uuid.UUID(x) for g in job.params.get("groups", []) for k in keys for x in g.get(k, [])]
        rows = (await db.execute(select(AstroFrame).where(AstroFrame.id.in_(ids), AstroFrame.user_id == job.user_id))).scalars().all()
        return {str(r.id): r for r in rows}

    def body():
        from ..services.imaging import mosaic, quality, stretch
        from ..services.imaging import stack as st

        rows = _db(frames)
        p = job.params

        def paths(src, key):
            return [storage.abs_path(rows[i].path) for i in src.get(key, []) if i in rows]

        lights = [(i, storage.abs_path(rows[i].path)) for i in p["light_ids"] if i in rows]
        extra = [st.CalibrationSet(paths(g, "dark_ids"), paths(g, "flat_ids"), paths(g, "bias_ids"), paths(g, "flat_dark_ids"))
                 for g in p.get("groups", [])]
        light_group = {i: n + 1 for n, g in enumerate(p.get("groups", [])) for i in g.get("light_ids", [])}
        inp = st.StackInputs(lights=lights, darks=paths(p, "dark_ids"), flats=paths(p, "flat_ids"), bias=paths(p, "bias_ids"),
                             flat_darks=paths(p, "flat_dark_ids"), sigma_low=p.get("sigma_low", 3.0), sigma_high=p.get("sigma_high", 3.0),
                             rejection=p.get("rejection", True), debayer=p.get("debayer", "bilinear"), cosmetic=p.get("cosmetic", False),
                             drizzle=int(p.get("drizzle", 1)), pixfrac=float(p.get("pixfrac", 0.7)), extra_sets=extra, light_group=light_group)
        progress = jobs.ProgressReporter(jid)
        mode = p.get("mode", "deep_sky")
        out, mode, fallback = _run_mode(mode, inp, p, storage.tmp_dir(jid), progress)
        best = out.pop("best_frame", None)
        if fallback is not None:
            q = {"winner": "frame", "noise_gain": None, "detail_ratio": None, "snr_gain": None, "reasons": [fallback]}
        elif mode == "mosaic":
            q = mosaic.compare_mosaic(out["mosaic"])
        elif mode == "planetary":
            v = out["planetary"]
            q = quality.compare(out["stack_stats"], out["frame_stats"], v["frames_used"], v["frames_used"] + v["frames_bad"])
            out["noise_gain"] = q["noise_gain"]
        elif mode == "lunar":
            q = quality.compare(out["stack_stats"], out["frame_stats"], len(out["used"]), len(out["used"]) + len(out["dropped"]))
            out["noise_gain"] = q["noise_gain"]
        else:
            q = quality.compare_deep(out["noise_gain"], len(out["used"]), len(lights))
        out.update(mode=mode, quality=q, fallback=fallback is not None)
        progress("Gravando o resultado", 0.98)
        rel = storage.job_rel(job.user_id, job.session_id, jid)
        img = out.pop("image")
        integration = sum(((rows[i].exif or {}).get("exposure_s") or 0) for i in out["used"])
        st.save_fits(img, storage.ensure_parent(f"{rel}/stack.fits"),
                     {"NCOMBINE": len(out["used"]), "EXPTIME": float(integration), "SOFTWARE": "SmartCosmos"})
        frame_files = {}
        if best is not None:
            st.save_fits(best, storage.ensure_parent(f"{rel}/frame.fits"), {"NCOMBINE": 1, "SOFTWARE": "SmartCosmos"})
            shown = _display(best, mode)
            stretch.save_previews(shown, storage.ensure_parent(f"{rel}/frame.jpg"), storage.ensure_parent(f"{rel}/frame_thumb.jpg"))
            frame_files = {"frame_fits": f"{rel}/frame.fits", "frame": f"{rel}/frame.jpg"}
        before = _display(img, mode)
        stretch.save_previews(before, storage.ensure_parent(f"{rel}/before.jpg"), storage.ensure_parent(f"{rel}/thumb.jpg"))
        h, w, c = img.shape
        result = {
            **out, "integration_s": integration, "width": w, "height": h, "channels": c,
            "files": {"fits": f"{rel}/stack.fits", "before": f"{rel}/before.jpg", "thumb": f"{rel}/thumb.jpg", **frame_files},
        }
        progress("Analisando a imagem para o tratamento", 0.99)
        try:
            hints = dict(p.get("hints") or {})
            if int(p.get("drizzle", 1)) > 1 and hints.get("scale_arcsec"):
                hints["scale_arcsec"] = hints["scale_arcsec"] / int(p["drizzle"])
            if (out.get("planetary") or {}).get("upscale", 1) > 1 and hints.get("scale_arcsec"):
                hints["scale_arcsec"] = hints["scale_arcsec"] / out["planetary"]["upscale"]
            result["analysis"] = _analysis(img, hints, rel, required_preset(out) or "deep_sky")
        except Exception:  # a análise nunca derruba um empilhamento pronto
            log.exception("análise do empilhamento %s", job_id)
            result["analysis_error"] = "Não foi possível analisar a imagem; peça a análise de novo na aba Tratar."
        _finish(jid, result, rel)

    return _guard(jid, body)


def _display(img, mode: str):
    """Imagem para a tela, sem tratamento: a Lua só recebe brilho e a curva do monitor; o céu profundo, o stretch."""
    import numpy as np

    from ..services.imaging import lunar, stretch

    if mode not in ("lunar", "planet", "mosaic", "planetary"):
        return stretch.auto_stretch(img, linked=img.shape[2] == 1)
    return lunar.to_srgb(np.clip(img * (0.7 / max(float(np.percentile(img, 99.7)), 1e-6)), 0, 1))


_NO_STACK = {"dropped": [], "rejected_pct": 0.0, "masters": {}, "noise_gain": None, "drizzle": None, "nights": 1, "cosmetic_fixed": None, "white_balance": None}


def _run_mode(mode: str, inp, p: dict, work, progress) -> tuple[dict, str, str | None]:
    """Empilha pelo método escolhido. Se não der, usa a melhor foto: (resultado, método, motivo de não ter empilhado)."""
    from ..services.imaging import lunar
    from ..services.imaging import stack as st

    lunar_target = mode == "lunar" or (mode == "single" and p.get("suggested_mode") == "lunar")
    reason = "Você pediu só a melhor foto."
    if mode == "planetary":
        from ..services.imaging import planetary

        return planetary.stack_planetary(inp.lights, progress, keep_pct=int(p.get("keep_pct") or planetary.KEEP_PCT)), "planetary", None
    if mode == "mosaic":
        from ..services.imaging import mosaic

        try:
            return mosaic.stack_mosaic(inp.lights, inp.calibration(0), work, progress, inp.debayer), "mosaic", None
        except st.StackError as exc:
            progress("Usando a melhor foto", 0.9)
            try:
                fid, img, info = lunar.best_single(inp.lights, inp.debayer)
            except st.StackError:
                raise exc from None
            return {**_NO_STACK, "debayer": inp.debayer, "image": img, "used": [fid], "reference_id": fid, "lunar": info}, "lunar", f"Não deu para montar o mosaico ({str(exc).rstrip('.')})."
    if mode != "single":
        try:
            if mode == "lunar":
                return lunar.stack_lunar(inp.lights, inp.calibration(0), work, progress, sigma=inp.sigma_high, rejection=inp.rejection,
                                         keep_pct=int(p.get("keep_pct") or lunar.KEEP_PCT), debayer=inp.debayer), "lunar", None
            return st.stack(inp, work, progress), "deep_sky", None
        except st.StackError as exc:
            log.warning("empilhamento virou melhor foto: %s", exc)
            reason = f"Não deu para empilhar ({str(exc).rstrip('.')})."
    progress("Usando a melhor foto", 0.9)
    base = {**_NO_STACK, "debayer": inp.debayer}
    if lunar_target:
        fid, img, info = lunar.best_single(inp.lights, inp.debayer)
        return {**base, "image": img, "used": [fid], "reference_id": fid, "lunar": info}, "lunar", reason
    fid, img = st.single_frame(inp)
    return {**base, "image": img, "used": [fid], "reference_id": fid}, "deep_sky", reason


# ------------------------------------------------------------------ análise do empilhamento (tratamento inteligente)

def _analysis(img, hints: dict, rel: str, mode: str = "deep_sky") -> dict:
    """Medidas + plate solving (se houver centro e escala) + estrelas do catálogo Gaia para a calibração fotométrica."""
    import json

    import numpy as np

    from ..services.imaging import analysis as an
    from ..services.imaging import astrometry

    scale = hints.get("scale_arcsec")
    if mode in ("lunar", "planet"):
        return {**(an.analyze_lunar if mode == "lunar" else an.analyze_planet)(img, scale), "hints": hints}
    out = an.analyze(img, scale)
    out["hints"] = hints
    h, w = img.shape[:2]
    if hints.get("ra_deg") is None or not scale:
        out["astrometry"] = {"error": "Sem centro aproximado (alvo da sessão) ou sem escala (câmera e focal do kit): sem plate solving."}
        return out
    try:
        half_diag = 0.5 * float(np.hypot(w, h)) * scale / 3600
        catalog = astrometry.query_gaia_rgb(hints["ra_deg"], hints["dec_deg"], half_diag * 1.25, max_rows=1500, max_mag=15.5)
        sol = astrometry.solve(img.mean(axis=2), hints["ra_deg"], hints["dec_deg"], scale, catalog=catalog)
    except astrometry.AstrometryError as exc:
        out["astrometry"] = {"error": str(exc)}
        return out
    summary = sol["summary"]
    path = f"{rel}/astrometry.json"
    storage.ensure_parent(path).write_text(json.dumps({
        "header": sol["header"], "width": w, "height": h,
        "catalog": [[round(float(r["ra"]), 7), round(float(r["dec"]), 7), float(r["b"]), float(r["g"]), float(r["r"])] for r in catalog],
    }), encoding="utf-8")
    out["astrometry"] = {"summary": summary, "file": path}
    out["scale_arcsec"] = summary["scale_arcsec"]
    out["fov_deg"] = summary["fov_deg"]
    if out["stars"].get("fwhm_px"):
        out["stars"]["fwhm_arcsec"] = round(out["stars"]["fwhm_px"] * summary["scale_arcsec"], 2)
    return out


@celery_app.task(name="src.workers.processing_tasks.run_analysis", time_limit=1800, soft_time_limit=1740)
def run_analysis(job_id: str) -> str:
    jid = uuid.UUID(job_id)
    ctx = _start(jid)
    if ctx is None:
        return "skipped"
    job: ProcessingJob = ctx["job"]
    source: ProcessingJob | None = ctx["source"]

    def body():
        from ..services.imaging import stack as st

        if source is None or source.status != "done" or "fits" not in (source.result.get("files") or {}):
            raise st.StackError("O empilhamento de origem não está disponível.")
        progress = jobs.ProgressReporter(jid)
        progress("Abrindo o empilhamento", 0.05)
        img = st.load_fits(storage.abs_path(source.result["files"]["fits"]))
        progress("Medindo e resolvendo a posição no céu", 0.3)
        rel = storage.job_rel(job.user_id, job.session_id, jid)
        result = {"analysis": _analysis(img, job.params.get("hints") or {}, rel, required_preset(source.result) or "deep_sky")}
        _finish(jid, result, rel)

    return _guard(jid, body)


def _astrometry_context(params: dict, width: int) -> dict:
    import json

    path = params.get("astrometry_file")
    if not path:
        return {}
    try:
        data = json.loads(storage.abs_path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {"astrometry": {"header": data["header"], "catalog": data["catalog"]}, "factor": width / max(int(data["width"]), 1)}


# ------------------------------------------------------------------ tratamento (preview na light, final na heavy)

@celery_app.task(name="src.workers.processing_tasks.run_process", time_limit=2 * 3600, soft_time_limit=2 * 3600 - 60)
def run_process(job_id: str) -> str:
    jid = uuid.UUID(job_id)
    ctx = _start(jid)
    if ctx is None:
        return "skipped"
    job: ProcessingJob = ctx["job"]
    source: ProcessingJob | None = ctx["source"]

    def body():
        from ..services.imaging import process as pr
        from ..services.imaging import stack as st
        from ..services.imaging import stretch

        if source is None or source.status != "done" or "fits" not in (source.result.get("files") or {}):
            raise st.StackError("O empilhamento de origem não está disponível.")
        progress = jobs.ProgressReporter(jid)
        progress("Abrindo o empilhamento", 0.02)
        sfiles = source.result["files"]
        q = source.result.get("quality") or {}
        want = job.params.get("source", "auto")
        chosen = q.get("winner", "stack") if want == "auto" else want
        if "frame_fits" not in sfiles:
            chosen = "stack"
        img = st.load_fits(storage.abs_path(sfiles["frame_fits" if chosen == "frame" else "fits"]))
        preview = job.kind == "process_preview"
        full_width = img.shape[1]
        if preview:
            img = pr.downscale(img, stretch.PREVIEW_SIDE)
        context = _astrometry_context(job.params, img.shape[1])
        if context and context["factor"] != 1.0 and full_width != img.shape[1]:
            context["factor"] = img.shape[1] / full_width
        params = {**job.params, "target_key": ((source.params or {}).get("hints") or {}).get("target_key")}
        final, report = _treat(img, params, source.result, chosen, progress, context, img.shape[1] / full_width)
        report["source"] = chosen
        rel = storage.job_rel(job.user_id, job.session_id, jid)
        files = {}
        progress("Gravando", 0.96)
        stretch.save_previews(final, storage.ensure_parent(f"{rel}/after.jpg"), storage.ensure_parent(f"{rel}/thumb.jpg"))
        files["after"], files["thumb"] = f"{rel}/after.jpg", f"{rel}/thumb.jpg"
        if not preview:
            max_px = job.params.get("max_export_px")
            out = pr.downscale(final, max_px) if max_px else final
            ext = {"jpg": "jpg", "png": "png", "tiff": "tif", "fits": "fits"}
            for fmt in job.params.get("formats", ["jpg"]):
                path = f"{rel}/final.{ext[fmt]}"
                pr.export(out, fmt, storage.ensure_parent(path), {"SOFTWARE": "SmartCosmos"})
                files[fmt] = path
            report["export_size"] = [int(out.shape[1]), int(out.shape[0])]
        _finish(jid, {"files": files, "report": report}, rel)

    return _guard(jid, body)


def _treat(img, params: dict, stack_result: dict, chosen: str, progress, context: dict, scale: float):
    """Trata e confere o resultado (quality.check_render). Se saiu com defeito, refaz com valores suaves; se ainda assim
    ficar com defeito, o relatório avisa e a tela recomenda a foto sem tratamento."""
    import numpy as np

    from ..services.imaging import lunar, quality
    from ..services.imaging import process as pr

    img = np.asarray(img, np.float32)
    is_lunar = params.get("preset") == "lunar"
    is_planet = params.get("preset") == "planet"
    if is_planet:
        from ..services.imaging import planetary

        img, shifts = planetary.align_channels(img)
        region = planetary.region(img, params.get("target_key"))
        up = (stack_result.get("planetary") or {}).get("upscale", 1)
    before = _display(img, params["preset"] if is_lunar or is_planet else "deep_sky")

    def once(values: dict):
        if is_planet:
            st = stack_result.get("stack_stats" if chosen == "stack" else "frame_stats") or {}
            noise = float(st.get("noise") or 0.0) * float(img.mean(axis=2)[region["mask"]].mean())
            out, rep = lunar.treat(img, pr.resolve_params("planet", values), progress, noise=noise * scale, scale=scale, region=region, psf=1.5 * up)
            rep.update(method="planet", channel_shift_px=shifts)
            check = quality.check_render(out, before)
            check["issues"] = [i for i in check["issues"] if not i.startswith("fundo")]   # recorte cheio de planeta: a cor é dele
            return out, rep, check
        if not is_lunar:
            out, rep = pr.run(img, values, progress, context)
            return out, rep, quality.check_render(out, before)
        st = stack_result.get("stack_stats" if chosen == "stack" else "frame_stats") or {}
        out, rep = lunar.treat(img, pr.resolve_params("lunar", values), progress, noise=_noise_abs(img, st) * scale, scale=scale)
        return out, rep, quality.check_render(out, before, lunar.find_disk(before.mean(axis=2)))

    out, report, check = once(params["params"])
    if check["issues"]:
        progress("Refazendo com ajustes mais suaves", 0.5)
        v = params["params"]
        soft = {**v, "stretch": v["stretch"] * 0.7, "saturation": min(v["saturation"], 1.0), "deconvolution": v["deconvolution"] * 0.5,
                "local_contrast": v["local_contrast"] * 0.5, "contrast": v["contrast"] * 0.5}
        out2, report2, check2 = once(soft)
        if len(check2["issues"]) < len(check["issues"]):
            out, report, check = out2, report2, {**check2, "softened": True, "first_issues": check["issues"]}
    report["quality"] = check
    return out, report


def _noise_abs(img, stats: dict) -> float:
    """O ruído medido é relativo ao brilho da Lua; o tratamento precisa dele na escala da imagem."""
    from ..services.imaging import lunar

    lum = img.mean(axis=2)
    d = lunar.find_disk(lum)
    if d is None or not stats.get("noise"):
        return 0.0
    m = lunar.lit_mask(lum, d["cx"], d["cy"], d["r"])
    return float(stats["noise"]) * float(lum[m].mean()) if m.any() else 0.0


# ------------------------------------------------------------------ Copiloto IA (fila ai)

COPILOT_SYSTEM = (
    "Você é o Copiloto do SmartCosmos, um assistente de astrofotografia para iniciantes. Escreva em português do Brasil, "
    "de forma clara, gentil e prática. Use SOMENTE os fatos medidos que receber: não invente números, equipamentos, alvos "
    "nem causas que os dados não mostrem. Quando um dado não existir, diga que não foi medido. Estrutura: 1) Como foi a "
    "noite (2 a 3 frases); 2) O que mais pesou no resultado; 3) Três ações concretas para a próxima sessão; 4) Uma "
    "sugestão de ajuste no tratamento, se fizer sentido. No máximo 300 palavras, sem tabelas."
)


@celery_app.task(name="src.workers.processing_tasks.run_copilot", time_limit=900, soft_time_limit=870)
def run_copilot(job_id: str) -> str:
    jid = uuid.UUID(job_id)
    ctx = _start(jid)
    if ctx is None:
        return "skipped"
    job: ProcessingJob = ctx["job"]

    async def call(db):
        from ..services.ai.router import AIUnavailable, generate_for_task

        user = await db.get(User, job.user_id)
        try:
            task = job.params.get("ai_task", "copilot_report")
            from ..services.night_copilot import NIGHT_SYSTEM

            system = {"treatment_advice": TREATMENT_SYSTEM, "session_advice": NIGHT_SYSTEM}.get(task, COPILOT_SYSTEM)
            for wait in (*AI_RETRY_WAITS_S, None):
                try:
                    res = await generate_for_task(db, user, task, system=system, prompt=job.params["prompt"])
                    break
                except AIUnavailable as exc:
                    if wait is None or not getattr(exc, "busy", False):
                        raise
                    await db.commit()
                    await asyncio.sleep(wait)
        except AIUnavailable as exc:
            await db.commit()  # o registro de uso com erro fica
            await jobs.fail(db, jid, str(exc))
            return "failed"
        await db.commit()
        await jobs.finish(db, jid, {"text": res.text.strip(), "model": res.model, "ai_generated": True})
        return "done"

    try:
        return _db(call)
    except Exception:
        log.exception("copilot %s", job_id)
        _fail(jid, "O provedor de IA não respondeu. Tente de novo em instantes.")
        return "failed"


# ------------------------------------------------------------------ retenção dos originais (beat, diário)

@celery_app.task(name="src.workers.processing_tasks.apply_raw_retention")
def apply_raw_retention() -> int:
    """Apaga o ORIGINAL dos frames mais velhos que `retention_days_raw` do plano, só em sessões que já têm um
    empilhamento pronto. Miniatura, prévia, métricas, empilhamentos e tratamentos ficam. A tela avisa antes
    (`expires_at` em cada frame)."""
    from ..services.retention import archive_expired

    return _db(archive_expired)


# ------------------------------------------------------------------ lembretes de eventos (beat, de 15 em 15 min)

@celery_app.task(name="src.workers.processing_tasks.send_event_alerts")
def send_event_alerts() -> int:
    from ..services.notifications import send_due_alerts

    return _db(send_due_alerts)


# ------------------------------------------------------------------ limpeza (beat)

@celery_app.task(name="src.workers.processing_tasks.clean_tmp")
def clean_tmp(max_age_hours: int = 12) -> int:
    """Apaga rascunhos de jobs e uploads interrompidos com mais de `max_age_hours`."""
    import time

    base = storage.root() / "tmp"
    if not base.exists():
        return 0
    limit = time.time() - max_age_hours * 3600
    upload_limit = time.time() - 24 * 3600  # envio retomável: 24 h para continuar
    removed = 0
    for p in base.iterdir():
        try:
            if p.stat().st_mtime < (upload_limit if p.name.startswith("up-") else limit):
                shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
                removed += 1
        except OSError:
            continue
    return removed
