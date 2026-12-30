"""Recomendação determinística de tratamento a partir das medidas do empilhamento (imaging/analysis.py).

Puro Python (roda na API): recebe as medidas e o contexto (tipo do alvo, calibração usada, frames, o que está instalado
no worker) e devolve os problemas encontrados, o preset e cada parâmetro com o motivo. A IA só explica isto depois.
Limites escolhidos para câmeras de amador (DSLR, câmeras astronômicas e smart telescopes) e conferidos com as imagens
sintéticas dos testes; ajuste fino com sessões reais está no BL-013.
"""
from .imaging_options import PRESETS, normalize_params

TARGET_PRESET = {"galaxy": "galaxy", "nebula": "nebula", "planetary": "nebula", "dark_nebula": "nebula", "region": "nebula",
                 "milky_way": "milky_way", "cluster": "natural", "globular": "natural"}
AI_DENOISE_MAX_MP = 12  # acima disso a IA do GraXpert só com CPU fica lenta demais (BL-013)
BM3D_MAX_MP = 24


def _problem(key: str, severity: str, title: str, fact: str, fix: str) -> dict:
    return {"key": key, "severity": severity, "title": title, "fact": fact, "fix": fix}


def _fmt(v, nd=1) -> str:
    return f"{v:.{nd}f}".replace(".", ",")


def choose_preset(a: dict, ctx: dict) -> tuple[str, str]:
    kind = ctx.get("target_kind")
    if kind in TARGET_PRESET:
        return TARGET_PRESET[kind], f"alvo do tipo {ctx.get('target_kind_label') or kind}"
    fov = max(a.get("fov_deg") or [0])
    sig = a.get("signal") or {}
    if fov >= 8:
        return "milky_way", f"campo largo ({_fmt(fov)}°)"
    if (sig.get("extended_area_pct") or 0) > 25:
        return "nebula", "sinal estendido ocupando boa parte do campo"
    if (sig.get("dynamic_range") or 0) > 6 and (sig.get("extended_area_pct") or 0) < 12:
        return "galaxy", "objeto compacto com núcleo bem mais brilhante que o resto"
    return "natural", "sem um tipo de objeto dominante"


def advise_lunar(a: dict, ctx: dict) -> dict:
    """Lua: a nitidez depende de quanto ruído o empilhamento tirou."""
    p = dict(PRESETS["lunar"])
    m = a.get("moon") or {}
    q = ctx.get("quality") or {}
    gain = q.get("noise_gain") or 1.0
    use_frame = q.get("winner") == "frame"
    reasons = {"preset": "Preset Lua: superfície brilhante com fundo preto, sem os passos de nebulosa."}
    problems, tips = [], []
    if use_frame:
        p["deconvolution"], p["denoise"], p["denoise_strength"] = 0.35, "wavelet", 0.4
        problems.append(_problem("best_frame", "warning", "A melhor foto venceu o empilhamento", "Motivo: " + "; ".join(q.get("reasons") or []).rstrip(".") + ".",
                                 "O tratamento parte da melhor foto, com nitidez moderada para não realçar o ruído."))
        reasons["denoise"] = "Uma foto só tem mais ruído: wavelet leve."
    else:
        p["deconvolution"] = 0.75 if gain >= 4 else 0.6 if gain >= 2.5 else 0.45
        problems.append(_problem("stack_ok", "success", "O empilhamento venceu a melhor foto", "; ".join(q.get("reasons") or ["ruído menor"]).capitalize() + ".",
                                 "Dá para recuperar mais nitidez sem realçar ruído."))
        reasons["denoise"] = "O empilhamento já reduziu o ruído: não precisa de mais."
    reasons["deconvolution"] = f"Ruído {_fmt(gain)}x menor que o de uma foto: nitidez {_fmt(p['deconvolution'], 2)}."
    if (m.get("color_cast_pct") or 0) > 5:
        problems.append(_problem("moon_cast", "info", "Lua com cor puxada", f"Os canais diferem {_fmt(m['color_cast_pct'])}% entre si (balanço de branco ou atmosfera).",
                                 "Cor neutra pela própria Lua; a saturação realça só as diferenças reais do solo."))
    if (m.get("clipped_pct") or 0) > 0.5:
        p["stretch"] = 0.35
        problems.append(_problem("moon_clipped", "warning", "Partes da Lua estouradas", f"{_fmt(m['clipped_pct'])}% sem detalhe.", "Brilho menor. O que estourou na captura não volta."))
        tips.append("Use uma exposição mais curta: a Lua não pode encostar no lado direito do histograma.")
    if (m.get("lit_pct") or 0) > 90:
        p["local_contrast"] = 0.4
        reasons["local_contrast"] = "Lua cheia tem poucas sombras: contraste local maior."
        tips.append("Perto do quarto crescente ou minguante, as sombras mostram muito mais relevo que na Lua cheia.")
    if (ctx.get("frames") or 0) < 30:
        tips.append("Faça 50 a 100 fotos seguidas com a mesma exposição: dá para ficar só com as mais nítidas.")
    if "flat" not in (ctx.get("calibration") or []):
        tips.append("Fotografe em RAW: guarda mais tons que o JPG e permite usar flats.")
    return {"preset": "lunar", "params": normalize_params(p), "reasons": reasons, "problems": problems, "next_session": tips[:4]}


def advise_planet(a: dict, ctx: dict) -> dict:
    p, m, q = dict(PRESETS["planet"]), a.get("planet") or {}, ctx.get("quality") or {}
    gain, frame = q.get("noise_gain") or 1.0, q.get("winner") == "frame"
    why = "; ".join(q.get("reasons") or []).rstrip(".")
    problems, tips = [], []
    reasons = {"preset": "Preset Planeta: fundo preto, disco pequeno e muito detalhe fino.",
               "saturation": "A cor parte da cor típica do planeta, porque câmera planetária grava sem balanço de branco."}
    if frame:
        p["deconvolution"], p["denoise"], p["denoise_strength"] = 0.35, "wavelet", 0.5
        problems.append(_problem("best_frame", "warning", "O melhor quadro venceu a soma", f"Motivo: {why}.", "O tratamento parte do melhor quadro, com nitidez moderada."))
    else:
        p["deconvolution"] = 0.9 if gain >= 10 else 0.7 if gain >= 5 else 0.5
        problems.append(_problem("stack_ok", "success", "A soma dos quadros venceu o melhor quadro", (why or "ruído menor").capitalize() + ".", "Dá para recuperar bastante nitidez."))
    reasons["deconvolution"] = f"Ruído {_fmt(gain)}x menor que o de um quadro: nitidez {_fmt(p['deconvolution'], 2)}."
    if (m.get("dispersion_px") or 0) > 0.5:
        problems.append(_problem("dispersion", "info", "Cores deslocadas pela atmosfera", f"Vermelho e azul fora do lugar em até {_fmt(m['dispersion_px'])} px.", "Os canais são realinhados antes da nitidez."))
        tips.append("Filme quando o planeta estiver alto no céu: há menos atmosfera no caminho.")
    if (m.get("clipped_pct") or 0) > 0.5:
        p["stretch"] = 0.35
        problems.append(_problem("moon_clipped", "warning", "Planeta estourado", f"{_fmt(m['clipped_pct'])}% sem detalhe.", "Brilho menor. O que estourou na captura não volta."))
    if (m.get("diameter_px") or 999) < 80:
        tips.append("Use uma Barlow 2x ou 3x: o planeta está pequeno no quadro.")
    tips += ["Grave em SER ou AVI sem compressão, com recorte (ROI) em volta do planeta para ganhar quadros por segundo.",
             "Faça vídeos de 1 a 2 minutos e fique com 10% a 30% dos quadros."]
    return {"preset": "planet", "params": normalize_params(p), "reasons": reasons, "problems": problems, "next_session": tips[:4]}


def advise(a: dict, ctx: dict | None = None) -> dict:
    ctx = ctx or {}
    if a.get("kind") == "planet":
        return advise_planet(a, ctx)
    if a.get("kind") == "lunar":
        return advise_lunar(a, ctx)
    preset, why_preset = choose_preset(a, ctx)
    p = dict(PRESETS[preset])
    reasons: dict[str, str] = {"preset": f"Preset {preset}: {why_preset}."}
    problems: list[dict] = []
    tips: list[str] = []
    caps = a.get("capabilities") or {}
    color = a.get("channels", 3) == 3
    grad = a.get("gradient") or {}
    sig = a.get("signal") or {}
    stars = a.get("stars") or {}
    snr = sig.get("object_snr") or 0.0
    mp = (a.get("width") or 0) * (a.get("height") or 0) / 1e6
    wide = max(a.get("fov_deg") or [0]) >= 5

    # ---- gradiente e vinheta
    amp = grad.get("amplitude_pct") or 0.0
    if amp < 2:
        p["gradient_strength"] = 0.5
        reasons["gradient"] = f"Fundo quase uniforme (variação de {_fmt(amp)}%): remoção leve."
    else:
        sev = "danger" if amp > 15 else "warning"
        p["gradient"] = "ai" if caps.get("gradient_ai") and (amp > 15 or wide) else "auto"
        p["gradient_strength"] = 0.7 if preset == "milky_way" else 1.0
        problems.append(_problem("gradient", sev, "Gradiente no fundo",
                                 f"O céu varia {_fmt(amp)}% de um lado ao outro, mais claro no {grad.get('brightest_side', 'campo')}.",
                                 "Remoção do gradiente " + ("pela IA do GraXpert" if p["gradient"] == "ai" else "automática") + "."))
        reasons["gradient"] = f"Gradiente de {_fmt(amp)}%" + (", complexo ou em campo largo: IA." if p["gradient"] == "ai" else ": modelo polinomial.")
        if preset == "milky_way":
            reasons["gradient_strength"] = "Força 0,7 para não apagar a nebulosidade que ocupa o campo todo."
    vig = grad.get("vignetting_pct") or 0.0
    if vig > 8 and (grad.get("radial_share") or 0) > 0.5 and not ctx.get("has_flats"):
        problems.append(_problem("vignetting", "warning", "Cantos escuros (vinheta)",
                                 f"Os cantos estão {_fmt(vig)}% mais escuros que o centro e não houve flats.",
                                 "A remoção de gradiente atenua; só os flats corrigem de verdade."))
        tips.append("Faça flats na próxima sessão (sem mexer no foco): eles corrigem a vinheta e a poeira.")

    # ---- cor
    if color:
        c = a.get("color") or {}
        rg, bg_ = c.get("bg_r_over_g") or 1.0, c.get("bg_b_over_g") or 1.0
        if max(abs(rg - 1), abs(bg_ - 1)) > 0.15:
            tint = "alaranjada" if rg > 1.15 else "azulada" if bg_ > 1.15 else "esverdeada"
            problems.append(_problem("color_cast", "info", f"Céu com cor {tint}",
                                     f"No fundo, vermelho/verde = {_fmt(rg, 2)} e azul/verde = {_fmt(bg_, 2)}.",
                                     "Neutralização do fundo e calibração de cor."))
        solved = bool((a.get("astrometry") or {}).get("summary"))
        p["color_calibration"] = "photometric" if solved else "stars"
        reasons["color_calibration"] = ("Imagem resolvida no céu: calibração fotométrica pelo catálogo Gaia." if solved else
                                        "Sem plate solving: cor pela média das estrelas. Defina o alvo e analise de novo para usar o catálogo Gaia.")
        green = c.get("green_excess_pct") or 0.0
        if green > 3:
            p["scnr"] = 0.8 if green > 8 else 0.5
            problems.append(_problem("green", "info", "Verde sobrando", f"O sinal tem {_fmt(green)}% mais verde que a média de vermelho e azul.",
                                     "SCNR (remoção do verde)."))
            reasons["scnr"] = f"Excesso de verde de {_fmt(green)}%."
        else:
            p["scnr"] = 0.2 if preset == "nebula" else 0.0
            reasons["scnr"] = "Sem excesso de verde medido" + ("; SCNR leve por segurança." if p["scnr"] else ".")
    else:
        p["color_calibration"], p["scnr"], p["saturation"] = "none", 0.0, 1.0
        reasons["color_calibration"] = "Imagem monocromática: sem passos de cor."

    # ---- sinal e ruído
    if snr < 3:
        p["denoise_strength"], p["stretch"], p["background_level"] = 0.75, 0.8, 0.11
        problems.append(_problem("noise", "danger", "Muito ruído para o sinal",
                                 f"O objeto está só {_fmt(snr)}x acima do ruído do céu.", "Stretch forte, redução de ruído forte e saturação contida."))
        problems.append(_problem("faint_object", "warning", "Objeto tênue", "Pouco sinal acima do fundo.", "Mais integração é o que mais ajuda."))
        p["saturation"] = min(p["saturation"], 1.2)
    elif snr < 10:
        p["denoise_strength"], p["stretch"] = 0.55, max(p["stretch"], 0.65)
        problems.append(_problem("noise", "warning", "Ruído aparente", f"Relação sinal/ruído do objeto: {_fmt(snr)}.", "Redução de ruído moderada."))
    elif snr < 30:
        p["denoise_strength"] = 0.4
    else:
        p["denoise_strength"] = 0.25
    reasons["denoise_strength"] = f"Sinal/ruído do objeto {_fmt(snr)}: força {_fmt(p['denoise_strength'], 2)}."
    if caps.get("denoise_ai") and mp <= AI_DENOISE_MAX_MP and snr < 30:
        p["denoise"] = "ai"
        reasons["denoise"] = "IA do GraXpert: preserva a textura (pode levar alguns minutos)."
    elif caps.get("bm3d") and mp <= BM3D_MAX_MP and snr < 10:
        p["denoise"] = "bm3d"
        reasons["denoise"] = "BM3D: melhor que wavelet com muito ruído (mais lento)."
    else:
        p["denoise"] = "wavelet"
        reasons["denoise"] = "Wavelet: rápida" + (f" (a IA ficaria lenta numa imagem de {_fmt(mp, 0)} MP)." if caps.get("denoise_ai") and mp > AI_DENOISE_MAX_MP else ".")
    integration = ctx.get("integration_s") or 0
    if integration and integration < 3600 and snr < 10:
        tips.append(f"A integração total foi de {round(integration / 60)} min: some mais noites no mesmo alvo (o empilhamento junta sessões).")

    # ---- estrelas
    fwhm = stars.get("fwhm_px")
    p["deconvolution"] = 0.0
    if fwhm is not None and fwhm < 1.8:
        problems.append(_problem("undersampled", "info", "Estrelas muito pequenas (subamostragem)",
                                 f"FWHM de {_fmt(fwhm, 2)} px: menos de 2 pixels por estrela.",
                                 "Sem deconvolução; no próximo empilhamento, experimente o drizzle 2x."))
        reasons["deconvolution"] = "Estrelas já pequenas em pixels: deconvolução não ajuda."
        if (ctx.get("frames") or 0) >= 15:
            tips.append("Com tantos frames, o drizzle 2x no empilhamento pode ganhar resolução (precisa de dithering).")
    elif fwhm is not None and fwhm > 3.5 and snr >= 10:
        p["deconvolution"] = 0.5 if fwhm > 5 else 0.3
        problems.append(_problem("soft_stars", "warning", "Estrelas grandes",
                                 f"FWHM de {_fmt(fwhm, 2)} px" + (f" ({_fmt(stars['fwhm_arcsec'], 1)}\")" if stars.get("fwhm_arcsec") else "") + ".",
                                 "Deconvolução para recuperar nitidez."))
        reasons["deconvolution"] = f"FWHM de {_fmt(fwhm, 2)} px e sinal suficiente: deconvolução {_fmt(p['deconvolution'], 2)}."
        tips.append("Confira o foco com a máscara de Bahtinov durante a noite: a temperatura muda o foco.")
    elif fwhm is not None and fwhm > 3.5:
        reasons["deconvolution"] = "Estrelas grandes, mas pouco sinal: deconvolução realçaria o ruído."
    else:
        reasons["deconvolution"] = "Estrelas com tamanho normal."
    elong = stars.get("elongation") or 0.0
    star_red = PRESETS[preset]["star_reduction"]
    if elong > 0.2:
        star_red = max(star_red, 0.35)
        problems.append(_problem("elongated", "warning", "Estrelas ovais",
                                 f"Alongamento médio de {_fmt(elong * 100, 0)}%.", "Redução de estrelas para disfarçar."))
        tips.append("Estrelas ovais: exposições mais curtas, alinhamento polar e balanceamento da montagem.")
    density = stars.get("count_per_mp") or 0.0
    if density > 600 and preset in ("nebula", "milky_way"):
        star_red = max(star_red, 0.4)
        problems.append(_problem("many_stars", "info", "Campo cheio de estrelas", f"{_fmt(density, 0)} estrelas por megapixel.",
                                 "Redução de estrelas para destacar a nebulosidade."))
    p["star_reduction"] = round(star_red, 2)
    reasons["star_reduction"] = "Sem redução de estrelas." if not star_red else f"Redução {_fmt(star_red, 2)}."

    # ---- núcleos e contraste
    sat = stars.get("saturated_pct") or 0.0
    dyn = sig.get("dynamic_range") or 0.0
    if sat > 0.05 or dyn > 8:
        p["hdr"] = 0.5 if dyn > 15 else 0.3
        problems.append(_problem("saturated_cores", "info", "Núcleo muito brilhante",
                                 f"Alcance dinâmico {_fmt(dyn)}x" + (f", {_fmt(sat, 2)}% de pixels saturados." if sat > 0.05 else "."),
                                 "HDR para mostrar o detalhe do núcleo."))
        reasons["hdr"] = f"Núcleo {_fmt(dyn)}x mais brilhante que o resto do objeto: HDR {_fmt(p['hdr'], 2)}."
    if snr < 5:
        p["local_contrast"] = min(p["local_contrast"], 0.1)
        reasons["local_contrast"] = "Pouco sinal: contraste local leve para não realçar o ruído."
    elif preset in ("nebula", "galaxy", "milky_way"):
        reasons["local_contrast"] = f"Realça as estruturas do objeto ({_fmt(p['local_contrast'], 2)})."

    # ---- defeitos
    clip = a.get("black_clip_pct") or 0.0
    if clip > 0.5:
        p["background_level"] = max(p["background_level"], 0.13)
        problems.append(_problem("black_clip", "warning", "Preto cortado", f"{_fmt(clip, 1)}% dos pixels estão zerados.",
                                 "Fundo um pouco mais claro para não piorar."))
        tips.append("Use darks com o mesmo ISO, exposição e temperatura dos lights.")
    hot = a.get("hot_pixels_per_mp") or 0.0
    if hot > 20:
        problems.append(_problem("hot_pixels", "warning", "Pixels quentes sobrando", f"{_fmt(hot, 0)} por megapixel.",
                                 "Empilhe de novo com correção cosmética ou com darks."))
        tips.append("Pixels quentes: ligue a correção cosmética no empilhamento ou faça darks.")

    if not problems:
        problems.append(_problem("ok", "success", "Nada grave encontrado", "Fundo, cor, ruído e estrelas dentro do esperado.",
                                 "O preset recomendado com ajustes finos deve bastar."))
    order = {"danger": 0, "warning": 1, "info": 2, "success": 3}
    problems.sort(key=lambda x: order[x["severity"]])
    return {"preset": preset, "params": normalize_params(p), "reasons": reasons, "problems": problems, "next_session": tips[:4]}
