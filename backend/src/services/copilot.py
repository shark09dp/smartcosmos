"""Fatos que o Copiloto IA recebe (regra 12 do CLAUDE.md: a IA só reescreve o diagnóstico determinístico).

Privacidade (docs/DECISOES.md D-006): vão só números, EXIF técnico e os achados. Nunca coordenadas, nome do local,
nome de arquivo, número de série nem a imagem.
"""
import json


def _num(v, nd=2):
    return round(v, nd) if isinstance(v, (int, float)) else v


def build_facts(session: dict, diagnosis: dict, stack: dict | None, process_report: dict | None) -> dict:
    plan = session.get("plan") or {}
    rig = plan.get("rig") or {}
    night = plan.get("night") or {}
    loc = plan.get("location") or {}
    summary = diagnosis["summary"]
    facts: dict = {
        "sessao": {"data": session.get("night_date"), "alvo": session.get("target_key")},
        "kit": {k: rig.get(k) for k in ("camera", "optic", "mount", "mount_type", "focal_mm", "f_number", "pixel_um", "tracking") if rig.get(k) is not None},
        "ceu": {k: v for k, v in {"bortle": loc.get("bortle"), "horas_escuras_sem_lua": night.get("moonless_dark_hours"),
                                  "lua_iluminada": (night.get("moon") or {}).get("illumination")}.items() if v is not None},
        "frames": {
            "quantidade_por_tipo": summary["counts"],
            "lights_medidos": summary["lights_measured"],
            "lights_aceitos": summary["lights_accepted"],
            "integracao_total": summary["integration_label"],
            "exposicoes_s": summary["exposures_s"],
            "isos": summary["isos"],
            "medianas": {k: _num(v) for k, v in summary["medians"].items() if v is not None},
        },
        "achados_do_diagnostico": [{"gravidade": f["severity"], "titulo": f["title"], "detalhe": f["detail"]} for f in diagnosis["findings"]],
    }
    if rig.get("pixel_um") and rig.get("focal_mm") and summary["medians"].get("hfr_px"):
        scale = 206.265 * rig["pixel_um"] / rig["focal_mm"]
        facts["frames"]["escala_arcsec_por_pixel"] = round(scale, 2)
        facts["frames"]["hfr_mediano_arcsec"] = round(summary["medians"]["hfr_px"] * scale, 2)
    if stack:
        facts["empilhamento"] = {
            "frames_usados": len(stack.get("used", [])),
            "frames_que_nao_alinharam": len(stack.get("dropped", [])),
            "integracao_s": stack.get("integration_s"),
            "calibracao_usada": list((stack.get("masters") or {}).keys()),
            "pixels_rejeitados_pct": stack.get("rejected_pct"),
            "ganho_de_ruido_vs_um_frame": stack.get("noise_gain"),
            "metodo": {"lunar": "Lua (alinhamento pela superfície)", "deep_sky": "céu profundo (alinhamento pelas estrelas)",
                       "mosaic": "mosaico da Lua (fotos de partes encaixadas)", "planetary": "vídeo (quadros mais nítidos somados)"}.get(stack.get("mode") or "deep_sky"),
            "comparacao_com_a_melhor_foto": stack.get("quality"),
            "video": stack.get("planetary"),
            "mosaico": stack.get("mosaic"),
            "tamanho_px": [stack.get("width"), stack.get("height")],
        }
    if process_report:
        facts["tratamento"] = process_report
    return facts


def build_prompt(facts: dict) -> str:
    return (
        "Fatos medidos pelo SmartCosmos nesta sessão de astrofotografia (JSON). Explique para um iniciante o que eles "
        "mostram e o que fazer na próxima noite.\n\n" + json.dumps(facts, ensure_ascii=False, indent=1, default=str)
    )
