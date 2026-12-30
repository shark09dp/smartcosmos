"""Diagnóstico DETERMINÍSTICO de uma sessão a partir das métricas dos frames (sem IA e sem ler arquivos).

Cada light é comparado com a mediana da própria sessão: o que importa é "pior que os outros desta noite". Saem:
- por frame: nota de 0 a 100, avisos e a sugestão (usar ou descartar). A decisão da pessoa vale mais que a sugestão;
- da sessão: achados com o que fazer (faltam flats, darks com exposição diferente, foco, rastro, nuvem...).

Os limites estão aqui em cima, documentados. O Copiloto IA só reescreve estes fatos.
"""
from statistics import median

from . import preflight

MIN_STARS_TO_ALIGN = 15     # menos que isso: o alinhamento por triângulos de estrelas não é confiável
BLUR_WARN = 1.3             # HFR 30% acima da mediana da sessão
BLUR_REJECT = 1.5
TRAIL_ECC = 0.55            # excentricidade (0 = redonda, 1 = risco); acima disto e bem acima da mediana: rastro
TRAIL_MARGIN = 0.12
CLOUD_STARS = 0.5           # metade das estrelas da mediana: nuvem, neblina ou orvalho
BRIGHT_BG = 1.5             # fundo 50% mais claro que a mediana: nuvem iluminada, Lua, farol de carro, amanhecer
SATURATED_WARN_PCT = 1.0
FLAT_LOW, FLAT_HIGH = 0.15, 0.85   # nível médio do flat (fração da saturação)
BAD_FOCUS_HFR = 5.0         # HFR mediano em pixels acima disto: foco ruim ou seeing muito ruim

SEV_ORDER = {"danger": 0, "warning": 1, "info": 2}


def _flag(code: str, severity: str, label: str) -> dict:
    return {"code": code, "severity": severity, "label": label}


def _med(values: list[float]) -> float | None:
    vals = [v for v in values if v is not None]
    return float(median(vals)) if vals else None


def _fmt_s(seconds: float) -> str:
    seconds = int(round(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h} h {m:02d} min" if h else (f"{m} min {s:02d} s" if m else f"{s} s")


def _uniq(values) -> list:
    return sorted({v for v in values if v is not None})


def judge_lights(lights: list[dict]) -> tuple[dict[str, dict], dict]:
    """Avalia os lights já medidos. Devolve {id: {score, flags, suggested}} e as medianas."""
    measured = [f for f in lights if f.get("status") in ("ready", "archived") and f.get("metrics")]
    m = {
        "hfr_px": _med([f["metrics"].get("hfr_px") for f in measured]),
        "stars": _med([f["metrics"].get("stars") for f in measured]),
        "background": _med([f["metrics"].get("background") for f in measured]),
        "eccentricity": _med([f["metrics"].get("eccentricity") for f in measured]),
        "fwhm_px": _med([f["metrics"].get("fwhm_px") for f in measured]),
    }
    out: dict[str, dict] = {}
    for f in measured:
        x = f["metrics"]
        flags: list[dict] = []
        stars, hfr, ecc, bg = x.get("stars") or 0, x.get("hfr_px"), x.get("eccentricity"), x.get("background")
        if stars < MIN_STARS_TO_ALIGN:
            flags.append(_flag("no_stars", "danger", f"Só {stars} estrelas: não dá para alinhar"))
        if hfr and m["hfr_px"]:
            if hfr > m["hfr_px"] * BLUR_REJECT:
                flags.append(_flag("blur", "danger", f"Desfocado: HFR {hfr:.1f} px (mediana {m['hfr_px']:.1f})"))
            elif hfr > m["hfr_px"] * BLUR_WARN:
                flags.append(_flag("soft", "warning", f"Menos nítido: HFR {hfr:.1f} px (mediana {m['hfr_px']:.1f})"))
        if ecc is not None and ecc > TRAIL_ECC and ecc > (m["eccentricity"] or 0) + TRAIL_MARGIN:
            flags.append(_flag("trail", "danger", f"Estrelas alongadas (excentricidade {ecc:.2f}): rastro ou tremida"))
        if m["stars"] and stars < m["stars"] * CLOUD_STARS and stars >= MIN_STARS_TO_ALIGN:
            flags.append(_flag("cloud", "danger", f"Poucas estrelas ({stars} contra {m['stars']:.0f} na mediana): nuvem, neblina ou orvalho"))
        if bg is not None and m["background"] and bg > m["background"] * BRIGHT_BG:
            flags.append(_flag("bright_bg", "warning", "Fundo bem mais claro que os outros: nuvem iluminada, Lua ou luz"))
        if (x.get("saturated_pct") or 0) > SATURATED_WARN_PCT:
            flags.append(_flag("saturated", "warning", f"{x['saturated_pct']:.1f}% dos pixels estourados"))

        score = 100.0
        if hfr and m["hfr_px"]:
            score *= min(1.0, m["hfr_px"] / hfr) ** 1.5
        if m["stars"]:
            score *= min(1.0, stars / m["stars"]) ** 0.5
        if ecc is not None:
            score *= 1.0 - max(0.0, ecc - 0.35)
        suggested = "reject" if any(fl["severity"] == "danger" for fl in flags) else "accept"
        out[str(f["id"])] = {"score": round(score), "flags": flags, "suggested": suggested}
    return out, m


LUNAR_SOFT, LUNAR_BLUR = 0.8, 0.6   # nitidez em relação à mediana das fotos da mesma exposição


def judge_lunar(lights: list[dict]) -> tuple[dict[str, dict], dict]:
    """Lua: o que vale é o disco inteiro e a nitidez da superfície (estrelas e excentricidade não dizem nada aqui)."""
    measured = [f for f in lights if f.get("status") in ("ready", "archived") and f.get("metrics")]

    def disk(f):
        return f["metrics"].get("disk") or {}

    groups: dict = {}
    for f in measured:
        if disk(f).get("sharpness") and disk(f).get("cut_pct", 0) <= preflight.CUT_PCT:
            groups.setdefault(preflight._group_key(f), []).append(disk(f)["sharpness"])
    out: dict[str, dict] = {}
    for f in measured:
        d, flags = disk(f), []
        score = 100.0
        if "disk" not in f["metrics"]:
            flags.append(_flag("not_measured", "info", "Medida antiga: meça de novo para achar a Lua"))
        elif not d:
            flags.append(_flag("no_moon", "danger", "A Lua não foi encontrada nesta foto"))
            score = 0
        else:
            if d.get("cut_pct", 0) > preflight.CUT_PCT:
                flags.append(_flag("cut", "danger", f"Lua cortada: {d['cut_pct']:.0f}% fora da foto"))
                score *= 0.3
            med = _med(groups.get(preflight._group_key(f), []))
            if med and d.get("sharpness") is not None:
                rel = d["sharpness"] / med
                score *= min(1.0, rel / 1.1)
                if rel < LUNAR_BLUR:
                    flags.append(_flag("blur", "danger", "Bem menos nítida que as outras da mesma exposição"))
                elif rel < LUNAR_SOFT:
                    flags.append(_flag("soft", "warning", "Menos nítida que as outras da mesma exposição"))
            if (d.get("clipped_pct") or 0) > 1:
                flags.append(_flag("saturated", "warning", f"{d['clipped_pct']:.1f}% da Lua estourada"))
        suggested = "reject" if any(fl["severity"] == "danger" for fl in flags) else "accept"
        out[str(f["id"])] = {"score": round(score), "flags": flags, "suggested": suggested}
    return out, {"hfr_px": None, "stars": None, "background": None, "eccentricity": None, "fwhm_px": None,
                 "sharpness": _med([v for g in groups.values() for v in g])}


def judge_planetary(lights: list[dict]) -> tuple[dict[str, dict], dict]:
    """Vídeos e fotos de planeta: poucas estrelas é o normal. Vídeo sem o planeta sai; o resto a seleção de quadros resolve."""
    out: dict[str, dict] = {}
    for f in lights:
        if f.get("status") not in ("ready", "archived") or not f.get("metrics"):
            continue
        v, flags, score = preflight.video(f), [], 100.0
        if v:
            found = v.get("found_pct") or 0
            score = float(found)
            if found < 10:
                flags.append(_flag("no_planet", "danger", "O planeta não foi encontrado neste vídeo"))
            elif found < 70:
                flags.append(_flag("lost", "warning", f"O planeta aparece em {found}% dos quadros"))
            if (v.get("clipped_pct") or 0) > 1:
                flags.append(_flag("saturated", "warning", f"{v['clipped_pct']:.1f}% do planeta estourado"))
        out[str(f["id"])] = {"score": round(score), "flags": flags, "suggested": "reject" if any(x["severity"] == "danger" for x in flags) else "accept"}
    return out, {"hfr_px": None, "stars": None, "background": None, "eccentricity": None, "fwhm_px": None}


def final_decision(frame: dict, judged: dict | None) -> str | None:
    """"accept" | "reject" | None (ainda sem medida)."""
    if frame.get("user_decision") in ("accept", "reject"):
        return frame["user_decision"]
    return judged["suggested"] if judged else None


def diagnose(frames: list[dict], plan: dict | None = None, target_kind: str | None = None) -> dict:
    """`frames`: dicts com id, frame_type, status, exif, metrics, user_decision. `plan`: retrato do planejador (Fase 2)."""
    plan = plan or {}
    by_type = {t: [f for f in frames if f["frame_type"] == t] for t in ("light", "dark", "flat", "bias", "flat_dark")}
    lights = by_type["light"]
    mode, mode_reason = preflight.subject(lights, target_kind or (plan.get("target") or {}).get("kind"))
    lunar = mode == "lunar"
    surface = mode in ("lunar", "mosaic", "planetary")   # sem estrelas para medir e sem ruído térmico
    judged, medians = judge_planetary(lights) if mode == "planetary" else judge_lunar(lights) if surface else judge_lights(lights)
    if mode == "mosaic":  # partes da Lua: cortada é o esperado
        for j in judged.values():
            j["flags"] = [fl for fl in j["flags"] if fl["code"] not in ("cut", "no_moon")]
            j["suggested"], j["score"] = "accept", max(j["score"], 50)
    if mode == "single":  # planeta: poucas estrelas é o normal, não um defeito
        for j in judged.values():
            j["flags"] = [fl for fl in j["flags"] if fl["code"] not in ("no_stars", "cloud", "trail", "blur")]
            j["suggested"] = "accept"

    per_frame: dict[str, dict] = {}
    for f in frames:
        j = judged.get(str(f["id"]))
        per_frame[str(f["id"])] = {
            "score": j["score"] if j else None,
            "flags": j["flags"] if j else [],
            "suggested": j["suggested"] if j else None,
            "decision": final_decision(f, j) if f["frame_type"] == "light" else ("accept" if f.get("status") in ("ready", "archived") else None),
        }

    accepted = [f for f in lights if per_frame[str(f["id"])]["decision"] == "accept"]
    pending = [f for f in frames if f.get("status") in ("uploaded", "analyzing")]
    failed = [f for f in frames if f.get("status") == "failed"]
    exp_lights = _uniq([(f.get("exif") or {}).get("exposure_s") for f in lights])
    iso_lights = _uniq([(f.get("exif") or {}).get("iso") for f in lights])
    integration = sum(((f.get("exif") or {}).get("exposure_s") or 0) for f in accepted)

    findings: list[dict] = []

    def add(code: str, severity: str, title: str, detail: str) -> None:
        findings.append({"code": code, "severity": severity, "title": title, "detail": detail})

    if not lights:
        add("no_lights", "info", "Nenhum light ainda", "Envie as fotos do céu (lights) desta noite para começar o diagnóstico.")
    if pending:
        add("pending", "info", f"{len(pending)} arquivo(s) em análise", "As métricas aparecem assim que o worker terminar cada arquivo.")
    if failed:
        add("failed", "warning", f"{len(failed)} arquivo(s) não puderam ser lidos", "Confira se são RAW, FITS, TIFF ou JPG válidos; dá para excluir e enviar de novo.")

    measured = [f for f in lights if str(f["id"]) in judged]
    if measured:
        rejected = [f for f in measured if per_frame[str(f["id"])]["decision"] == "reject"]
        if rejected:
            codes: dict[str, int] = {}
            for f in rejected:
                for fl in per_frame[str(f["id"])]["flags"]:
                    if fl["severity"] == "danger":
                        codes[fl["code"]] = codes.get(fl["code"], 0) + 1
            reasons = ", ".join(f"{n} por {LABEL_REASON.get(c, c)}" for c, n in sorted(codes.items(), key=lambda x: -x[1]))
            add("rejected", "warning", f"{len(rejected)} de {len(measured)} lights fora do empilhamento",
                f"Sugestão automática: {reasons or 'decisão sua'}. Você pode mudar a decisão de cada frame.")
        if lunar:
            add("lunar", "info", "Sessão da Lua", f"Método sugerido: Lua (superfície), porque {mode_reason}. As fotos são avaliadas pelo disco inteiro e pela nitidez das crateras.")
        elif surface:
            add(mode, "info", preflight.MODES[mode], f"Método sugerido porque {mode_reason}.")
        if medians["hfr_px"] and medians["hfr_px"] > BAD_FOCUS_HFR:
            add("focus", "warning", f"Foco ou seeing ruim na sessão inteira (HFR mediano {medians['hfr_px']:.1f} px)",
                "Na próxima noite, foque com zoom no Live View numa estrela brilhante, de preferência com a máscara de Bahtinov, e confira de novo depois de 1 hora (a temperatura mexe no foco).")
        if medians["eccentricity"] is not None and medians["eccentricity"] > TRAIL_ECC:
            tracking = bool((plan.get("rig") or {}).get("tracking"))
            add("trail_all", "warning", f"Estrelas alongadas em quase todos os frames (excentricidade mediana {medians['eccentricity']:.2f})",
                "Com montagem que acompanha o céu: alinhamento polar, balanceamento ou vento. " if tracking else
                "Sem acompanhamento: a exposição passou do limite (regra NPF) para esta focal. Use exposições mais curtas. ")
        if len(exp_lights) > 1:
            add("mixed_exposure", "info", "Lights com exposições diferentes",
                f"Exposições encontradas: {', '.join(f'{e:g} s' for e in exp_lights)}. " + (
                    "O empilhamento da Lua usa só um grupo: o que soma mais luz sem estourar." if lunar else "Dá para empilhar, mas os darks precisam casar com cada grupo."))
        rec = plan.get("recommendation") or {}
        npf = ((rec.get("exposure_math") or {}).get("recommended_s"))
        if npf and not (plan.get("rig") or {}).get("tracking") and exp_lights and max(exp_lights) > npf * 1.25:
            add("over_npf", "warning", f"Exposição acima do limite do tripé fixo ({max(exp_lights):g} s contra {npf:.0f} s do NPF)",
                "Acima desse tempo a rotação da Terra vira rastro nas estrelas com este kit.")
        if len(accepted) < 10 and mode not in ("planetary", "mosaic"):
            add("few_lights", "info", f"Poucos lights para empilhar ({len(accepted)})",
                "Com 20 ou mais, o ruído cai bem mais. O ganho de sinal/ruído cresce com a raiz do número de fotos.")

    # Calibração
    darks, flats, bias = by_type["dark"], by_type["flat"], by_type["bias"]
    if surface and not darks:
        pass  # exposição de milésimos de segundo: o ruído térmico não aparece
    elif lights and not darks:
        add("no_darks", "warning", "Sem darks", "Sem darks, o ruído térmico e os pixels quentes ficam na imagem. Faça 15 a 20 com a tampa, mesma exposição, ISO e temperatura dos lights.")
    elif darks and lights:
        exp_d = _uniq([(f.get("exif") or {}).get("exposure_s") for f in darks])
        iso_d = _uniq([(f.get("exif") or {}).get("iso") for f in darks])
        if exp_lights and exp_d and not set(exp_d) & set(exp_lights):
            add("dark_exposure", "warning", "Darks com exposição diferente dos lights",
                f"Darks: {', '.join(f'{e:g} s' for e in exp_d)}; lights: {', '.join(f'{e:g} s' for e in exp_lights)}. O dark precisa ter a mesma exposição.")
        if iso_lights and iso_d and not set(iso_d) & set(iso_lights):
            add("dark_iso", "warning", "Darks com ISO diferente dos lights", f"Darks: ISO {', '.join(map(str, iso_d))}; lights: ISO {', '.join(map(str, iso_lights))}.")
        dark_lvl = _med([(f.get("metrics") or {}).get("median") for f in darks])
        if dark_lvl is not None and medians["background"] and dark_lvl > medians["background"] * 0.8:
            add("dark_leak", "warning", "Darks claros demais", "O nível dos darks está perto do fundo dos lights: entrou luz (tampa mal encaixada, visor aberto).")
    if mode == "planetary" and not flats:
        pass
    elif lights and not flats:
        add("no_flats", "warning", "Sem flats", "Sem flats, a vinheta (cantos escuros) e as manchas de poeira ficam visíveis e atrapalham o tratamento. Faça 20 a 30 com uma tela branca uniforme, sem mexer no foco.")
    elif flats:
        lvl = _med([(f.get("metrics") or {}).get("median") for f in flats])
        if lvl is not None and not FLAT_LOW <= lvl <= FLAT_HIGH:
            add("flat_level", "warning", "Flats escuros ou claros demais",
                f"Nível médio de {lvl * 100:.0f}% da saturação. O ideal é entre 30% e 60%: ajuste a exposição (ou use o modo Av da câmera).")
    if flats and not bias and not by_type["dark"] and not by_type["flat_dark"]:
        add("no_bias", "info", "Sem bias", "Os bias (exposição mais rápida, tampa fechada) ou flat-darks (mesma exposição dos flats, tampa fechada) melhoram a calibração dos flats. Sem eles, usamos uma estimativa do nível de preto.")

    findings.sort(key=lambda x: SEV_ORDER[x["severity"]])
    return {
        "frames": per_frame,
        "summary": {
            "counts": {t: len(v) for t, v in by_type.items()},
            "lights_measured": len(measured),
            "lights_accepted": len(accepted),
            "integration_s": integration,
            "integration_label": _fmt_s(integration),
            "exposures_s": exp_lights,
            "isos": iso_lights,
            "medians": medians,
            "mode": mode,
            "mode_label": preflight.MODES[mode],
            "mode_reason": mode_reason,
            "pending": len(pending),
            "failed": len(failed),
        },
        "findings": findings,
        "ready_to_stack": len(accepted) >= 2 and not pending,
    }


LABEL_REASON = {"no_stars": "falta de estrelas", "blur": "desfoque", "trail": "rastro", "cloud": "nuvem", "no_moon": "falta da Lua na foto",
                "cut": "Lua cortada"}
