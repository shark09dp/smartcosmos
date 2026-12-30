"""Conferência ANTES de processar: que método serve para estas fotos e o que pode dar errado (puro Python, roda na API).

Sinais: o alvo da sessão (Lua, planeta ou céu profundo) e o disco medido em cada light (metrics.disk). Quando o alvo e as
fotos discordam, vale o que as fotos mostram, com aviso. A pessoa sempre pode trocar o método.
"""
from collections import defaultdict

MODES = {
    "lunar": "Lua (superfície)",
    "mosaic": "Mosaico da Lua",
    "planetary": "Vídeo ou planeta",
    "deep_sky": "Céu profundo (estrelas)",
    "single": "Só a melhor foto",
}
LUNAR_RADIUS = 0.03     # raio do disco / menor lado da foto: acima disto dá para alinhar pela superfície
FLAT_MAX, FLAT_MIN = 0.95, 0.03
CUT_PCT = 1.5


def has_disk(f: dict) -> bool:
    return ((f.get("metrics") or {}).get("disk") or {}).get("radius_frac", 0) >= LUNAR_RADIUS


def video(f: dict) -> dict | None:
    return (f.get("metrics") or {}).get("video")


def _cut(f: dict) -> bool:
    return ((f.get("metrics") or {}).get("disk") or {}).get("cut_pct", 0) > CUT_PCT


def subject(lights: list[dict], target_kind: str | None) -> tuple[str, str]:
    """(método sugerido, motivo)."""
    ready = [f for f in lights if f.get("status") in ("ready", "archived")]
    disks = sum(has_disk(f) for f in ready)
    share = disks / len(ready) if ready else 0.0
    if any(video(f) for f in ready):
        return "planetary", "há vídeo na sessão: os quadros mais nítidos são escolhidos e somados"
    measured = any("disk" in (f.get("metrics") or {}) for f in ready)
    cut, whole = sum(_cut(f) for f in ready if has_disk(f)), sum(not _cut(f) for f in ready if has_disk(f))
    if cut >= 2 and whole == 0:
        return "mosaic", f"a Lua está cortada em todas as {cut} fotos: juntas elas podem mostrar mais"
    if target_kind == "moon" and measured and len(ready) >= 2 and not disks:
        return "mosaic", "o alvo é a Lua e nenhuma foto mostra o disco inteiro: parecem closes de partes dela"
    if share >= 0.5:
        why = f"o disco da Lua aparece em {disks} de {len(ready)} fotos"
        return "lunar", why + (" e o alvo da sessão é a Lua" if target_kind == "moon" else "")
    if target_kind == "moon":
        return "lunar", "o alvo da sessão é a Lua" + ("" if not measured else f", mas o disco só foi achado em {disks} de {len(ready)} fotos")
    if target_kind == "planet":
        return ("planetary", "o alvo é um planeta: o alinhamento é pelo disco dele") if len(ready) >= 2 else ("single", "o alvo é um planeta e só há uma foto")
    return "deep_sky", "não há disco da Lua nas fotos: o alinhamento é pelas estrelas"


def _group_key(f: dict) -> tuple:
    e = f.get("exif") or {}
    return e.get("exposure_s"), e.get("iso"), e.get("width"), e.get("height"), e.get("color")


def lunar_group(lights: list[dict]) -> tuple[list[dict], list[dict]]:
    """Um só grupo de exposição: sem estourar e com mais luz somada (exposição x número de fotos). (usar, deixar fora)."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for f in lights:
        groups[_group_key(f)].append(f)

    def score(item):
        key, fs = item
        clipped = [((f.get("metrics") or {}).get("disk") or {}).get("clipped_pct", 0) for f in fs]
        ok = sum(c or 0 for c in clipped) / len(clipped) < 1.0
        return len(fs) >= 2, ok, (key[0] or 0.01) * (key[1] or 100) * len(fs), len(fs)

    if not groups:
        return [], []
    best = max(groups.items(), key=score)[0]
    chosen = groups[best]
    ids = {f["id"] for f in chosen}
    return chosen, [f for f in lights if f["id"] not in ids]


def bad_flats(flats: list[dict]) -> list[dict]:
    """Flats sem informação (tudo branco ou tudo preto)."""
    out = []
    for f in flats:
        med = (f.get("metrics") or {}).get("median")
        if med is not None and not FLAT_MIN <= med <= FLAT_MAX:
            out.append(f)
    return out


def _exp(v) -> str:
    if not v:
        return "exposição não informada"
    return f"1/{round(1 / v)} s" if v < 0.4 else f"{v:g} s".replace(".", ",")


def _check_video(videos: list[dict], use: list[dict], target_kind: str | None, warn) -> None:
    if not videos:
        warn("no_video", "info", "Sem vídeo", "Dá para somar fotos, mas um vídeo curto (1 a 2 minutos, 1000 quadros ou mais) rende muito mais em planetas.")
        return
    v = [video(f) for f in videos]
    if min(x.get("frames") or 0 for x in v) < 200:
        warn("short_video", "warning", "Vídeo com poucos quadros", "Com menos de 200 quadros sobra pouco para escolher. Prefira 1000 ou mais.")
    if any((x.get("found_pct") or 0) < 70 for x in v):
        warn("lost", "warning", "O planeta some em parte do vídeo", "Os quadros sem o planeta são ignorados. Confira o acompanhamento e as nuvens.")
    if any((x.get("clipped_pct") or 0) > 1 for x in v):
        warn("clipped", "warning", "Vídeo estourado", "Há áreas brancas sem detalhe: use menos ganho ou exposição mais curta.")
    if target_kind == "planet" and any((x.get("duration_s") or 0) > 180 for x in v):
        warn("rotation", "warning", "Vídeo longo para um planeta", "Júpiter e Saturno giram rápido: acima de 3 minutos o detalhe começa a borrar. Prefira vídeos de 1 a 2 minutos.")
    if any(not x.get("surface") and (x.get("diameter_px") or 99) < 40 for x in v):
        warn("small", "info", "Planeta pequeno no quadro", "Menos de 40 pixels de diâmetro mostram pouco detalhe. Uma Barlow 2x ou 3x ajuda.")


def check(frames: list[dict], accepted: list[dict], target_kind: str | None, mode: str = "auto") -> dict:
    """`accepted`: lights aceitos no diagnóstico. Devolve o método, os frames previstos e os avisos."""
    lights = [f for f in frames if f["frame_type"] == "light"]
    suggested, reason = subject(lights, target_kind)
    chosen = suggested if mode == "auto" else mode
    warnings: list[dict] = []

    def warn(code: str, severity: str, title: str, detail: str) -> None:
        warnings.append({"code": code, "severity": severity, "title": title, "detail": detail})

    if chosen != suggested:
        warn("mode", "danger", f"Método diferente do sugerido ({MODES[suggested]})",
             f"Sugestão: {MODES[suggested]}, porque {reason}. Com o método errado o resultado costuma ficar pior que a foto sozinha.")
    videos = [f for f in accepted if video(f)]
    use, left = ([f for f in accepted if not video(f)], []) if chosen != "planetary" else (videos or accepted, [])
    if videos and chosen != "planetary":
        warn("video_ignored", "warning", f"{len(videos)} vídeo(s) fora deste método", "Vídeos só entram no método Vídeo ou planeta.")
    accepted = [f for f in accepted if not video(f)] if chosen != "planetary" else accepted
    if chosen == "lunar":
        use, left = lunar_group(accepted)
        exps = sorted({(f.get("exif") or {}).get("exposure_s") or 0 for f in accepted})
        if left:
            warn("mixed_exposure", "info", "Exposições diferentes não são misturadas",
                 f"Encontrei {', '.join(_exp(e) for e in exps)}. Uso as {len(use)} fotos de {_exp((use[0].get('exif') or {}).get('exposure_s'))}; as outras {len(left)} ficam de fora.")
        cut = [f for f in lights if ((f.get("metrics") or {}).get("disk") or {}).get("cut_pct", 0) > CUT_PCT]
        if cut:
            warn("cut", "warning", f"Lua cortada em {len(cut)} foto(s)", "Essas fotos não entram. Na próxima vez, deixe uma folga em volta da Lua.")
        if any("disk" not in (f.get("metrics") or {}) for f in accepted):
            warn("reanalyze", "warning", "Fotos medidas antes do método lunar", "Clique em \"Medir de novo\" para o sistema achar a Lua e a nitidez de cada foto antes de processar.")
        clipped = [f for f in use if (((f.get("metrics") or {}).get("disk") or {}).get("clipped_pct") or 0) > 1]
        if clipped:
            warn("clipped", "warning", "Lua estourada", f"{len(clipped)} foto(s) com partes brancas sem detalhe: use uma exposição mais curta.")
        if use and all((f.get("exif") or {}).get("color") == "rgb" and (f.get("exif") or {}).get("linear") is False for f in use):
            warn("jpg", "info", "Fotos em JPG", "Funciona, mas o RAW guarda mais tons e detalhe. Darks e flats não se aplicam a JPG e serão ignorados.")
        if 2 <= len(use) < 10:
            warn("few", "info", f"Poucas fotos da mesma exposição ({len(use)})", "Com 30 ou mais, o ruído cai bem mais e dá para recuperar mais nitidez.")
    elif chosen == "mosaic":
        # Aqui a Lua cortada é bem-vinda: entram todas as fotos que a pessoa não descartou.
        use = [f for f in lights if f.get("status") == "ready" and f.get("user_decision") != "reject" and not video(f)]
        if use and not any(_cut(f) or not has_disk(f) for f in use):
            warn("mosaic_whole", "warning", "A Lua já está inteira nas fotos", "O mosaico serve para closes. Com a Lua inteira, o método Lua dá menos ruído.")
        warn("mosaic", "info", "As fotos precisam se sobrepor", "Cada foto deve ter pelo menos 20% em comum com a vizinha. As que não encaixarem ficam de fora, e a área sem foto fica preta.")
    elif chosen == "planetary":
        _check_video(videos, use, target_kind, warn)
    elif chosen == "deep_sky":
        stars = [(f.get("metrics") or {}).get("stars") or 0 for f in accepted]
        if stars and sum(s < 15 for s in stars) > len(stars) / 2:
            warn("no_stars", "danger", "Poucas estrelas para alinhar", "A maioria das fotos tem menos de 15 estrelas: o empilhamento deve falhar e a melhor foto será usada.")
        if len({(f.get("exif") or {}).get("exposure_s") for f in accepted}) > 1:
            warn("mixed_exposure", "warning", "Lights com exposições diferentes", "Misturar exposições pode deixar costuras no fundo. Se puder, descarte as que destoam na aba Frames.")
    else:
        if suggested == "lunar":
            use, left = lunar_group(accepted)  # a nitidez só se compara entre fotos da mesma exposição
        warn("single", "info", "Sem empilhamento", "O sistema escolhe a foto mais nítida e o tratamento parte dela.")
    ignored = bad_flats([f for f in frames if f["frame_type"] == "flat"])
    if ignored:
        warn("bad_flats", "warning", f"{len(ignored)} flat(s) sem informação", "Estão totalmente brancos ou pretos, então não corrigem vinheta nem poeira e serão ignorados. Refaça com o nível entre 30% e 60%.")
    need = 1 if chosen == "single" or (chosen == "planetary" and videos) else 2
    if len(use) < need:
        warn("not_enough", "danger", "Fotos insuficientes", f"Este método precisa de pelo menos {need} foto(s) aceita(s)" + (" da mesma exposição." if chosen == "lunar" else " (ou 1 vídeo)." if chosen == "planetary" else "."))
    order = {"danger": 0, "warning": 1, "info": 2}
    warnings.sort(key=lambda x: order[x["severity"]])
    return {
        "mode": chosen, "mode_label": MODES[chosen], "suggested": suggested, "suggested_label": MODES[suggested], "reason": reason,
        "modes": [{"key": k, "label": v} for k, v in MODES.items()],
        "use_ids": [str(f["id"]) for f in use], "left_ids": [str(f["id"]) for f in left], "ignored_flat_ids": [str(f["id"]) for f in ignored],
        "warnings": warnings, "can_start": len(use) >= need,
        "needs_confirmation": any(w["severity"] in ("danger", "warning") for w in warnings),
    }
