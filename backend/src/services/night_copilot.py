"""Copiloto da noite: a IA reescreve, em linguagem de conversa, os fatos que o planejador calculou.

Fatos e números saem do cálculo (efemérides, recomendação de captura, kit). A IA não inventa horário nem ajuste.
Privacidade (D-006): sem coordenadas, sem nome do local, sem número de série; só data, Bortle, horários locais,
Lua, alvo, kit (nomes de modelo) e a recomendação.
"""
from ..services.astro.night import summarize

NIGHT_SYSTEM = (
    "Você é o Copiloto da noite do SmartCosmos, um assistente de astrofotografia para iniciantes, em português do Brasil. "
    "Use SOMENTE os fatos fornecidos: não invente horários, números, previsão do tempo nem equipamentos. Se faltar algo, diga "
    "que não sabe. Organize em: 1) Como vai ser a noite (2 a 3 frases); 2) Roteiro por horário (lista curta, do anoitecer "
    "ao amanhecer, só com os horários dos fatos); 3) Configuração da câmera para o alvo (repita os números da "
    "recomendação); 4) Três cuidados práticos para esta noite. No máximo 280 palavras, sem tabelas."
)


def _hm(iso: str | None) -> str | None:
    return iso[11:16] if iso else None


def build_prompt(session_title: str, night_date: str, plan: dict) -> str:
    night = plan.get("night") or {}
    rec = plan.get("recommendation") or {}
    rig = plan.get("rig") or {}
    where = plan.get("location") or {}
    lines = [f"Sessão: {session_title} — noite de {night_date}."]
    if where.get("bortle"):
        lines.append(f"Céu do local: Bortle {where['bortle']}.")
    if night:
        lines += [f"- {x}" for x in summarize(night)]
        sun = night.get("sun") or {}
        times = {k: _hm(sun.get(k)) for k in ("sunset", "astronomical_dusk", "astronomical_dawn", "sunrise")}
        lines.append("Horários (hora local): pôr do Sol {sunset}, noite astronômica {astronomical_dusk} a {astronomical_dawn}, "
                     "nascer do Sol {sunrise}.".format(**{k: v or "—" for k, v in times.items()}))
        moon = night.get("moon") or {}
        if moon:
            lines.append(f"Lua: {moon.get('phase_name')}, {round((moon.get('illumination') or 0) * 100)}% iluminada; "
                         f"nasce {_hm(moon.get('rise')) or '—'}, se põe {_hm(moon.get('set')) or '—'}.")
    if rig:
        lines.append(f"Kit: {rig.get('camera')} + {rig.get('optic')} (focal {rig.get('focal_mm')} mm, f/{rig.get('f_number')}); "
                     f"montagem: {rig.get('mount') or 'tripé fixo'}; acompanha o céu: {'sim' if rig.get('tracking') else 'não'}.")
    else:
        lines.append("Kit: não informado.")
    if rec:
        parts = [f"modo {rec.get('mode')}"]
        for key, label in (("iso", "ISO"), ("aperture", "abertura"), ("exposure", "exposição"), ("lights", "fotos (lights)"),
                           ("integration_min", "integração total (min)")):
            if rec.get(key) not in (None, "", {}):
                parts.append(f"{label}: {rec[key]}")
        lines.append("Recomendação calculada: " + "; ".join(parts) + ".")
        cal = rec.get("calibration") or {}
        if cal:
            lines.append("Calibração sugerida: " + ", ".join(f"{k} {v}" for k, v in cal.items()) + ".")
        for n in (rec.get("notes") or [])[:6]:
            lines.append(f"- Nota do planejador: {n}")
    lines.append("Não há previsão do tempo nestes fatos: lembre a pessoa de conferir nuvens antes de sair.")
    return "\n".join(lines)
