"""Tratamento inteligente: passos novos, análise do empilhamento, plate solving + PCC (catálogo simulado, sem rede)
e o recomendador determinístico."""
import numpy as np
import pytest

from src.services import treatment_advisor, treatment_knowledge
from src.services.imaging import analysis, astrometry, process
from tests import synthetic as syn


def _rgb(h=400, w=600, seed=1, sigma=1.6, n=150, bg=0.05, noise=0.003, gradient=0.0, tint=(1.0, 1.0, 1.0)):
    stars = syn.star_positions(n, h, w, seed=seed)
    mono = syn.render(stars, h, w, sigma=sigma, background=bg, noise=noise, seed=seed, gradient=gradient)
    return np.dstack([mono * t for t in tint]).astype(np.float32)


def _fwhm(img):
    return process._star_fwhm(img.mean(axis=2))


# ------------------------------------------------------------------ passos novos

def test_scnr_limita_o_verde_a_media_de_vermelho_e_azul():
    img = np.dstack([np.full((10, 10), 0.3), np.full((10, 10), 0.6), np.full((10, 10), 0.2)]).astype(np.float32)
    out = process.scnr(img, 1.0)
    assert np.allclose(out[..., 1], 0.25)
    assert np.allclose(out[..., [0, 2]], img[..., [0, 2]])
    assert np.allclose(process.scnr(img, 0.0), img)


def test_deconvolucao_afina_estrelas_sem_mexer_no_fundo():
    img = _rgb(sigma=2.6, noise=0.0015)
    out, rep = process.deconvolve(img, 0.8)
    assert rep and rep["iterations"] >= 20
    assert _fwhm(out) < 0.92 * _fwhm(img)
    bg_in, bg_out = np.median(img), np.median(out)
    assert abs(bg_out - bg_in) < 0.002


def test_deconvolucao_pula_estrelas_ja_pequenas():
    img = _rgb(sigma=0.5)
    out, rep = process.deconvolve(img, 0.8)
    assert np.array_equal(out, img) and "skipped" in rep


def test_reducao_de_estrelas_encolhe_as_estrelas_e_preserva_o_fundo():
    img = np.clip(_rgb(sigma=2.2) * 3, 0, 1)
    out, rep = process.reduce_stars(img, 0.8)
    thr = 0.4
    assert (out.mean(axis=2) > thr).sum() < 0.75 * (img.mean(axis=2) > thr).sum()
    assert abs(float(np.median(out)) - float(np.median(img))) < 0.01
    assert rep["kernel_px"] >= 1


def test_hdr_comprime_o_nucleo_e_mantem_o_fundo():
    h, w = 300, 300
    yy, xx = np.mgrid[0:h, 0:w]
    r2 = (xx - 150) ** 2 + (yy - 150) ** 2
    lum = 0.1 + 0.85 * np.exp(-r2 / (2 * 25 ** 2)) + 0.3 * np.exp(-r2 / (2 * 80 ** 2))
    img = np.dstack([lum] * 3).astype(np.float32)
    out = process.hdr(img, 0.8)
    core_ratio_in = img[150, 150, 0] / img[150, 230, 0]
    core_ratio_out = out[150, 150, 0] / out[150, 230, 0]
    assert core_ratio_out < core_ratio_in
    assert out.max() <= 1.0


def test_contraste_local_fica_na_faixa_e_aumenta_variacao():
    h, w = 200, 300
    yy, xx = np.mgrid[0:h, 0:w]
    lum = 0.3 + 0.05 * np.sin(xx / 6.0) * np.exp(-((yy - 100) / 60) ** 2)
    img = np.dstack([lum] * 3).astype(np.float32)
    out = process.local_contrast(img, 0.8)
    assert 0 <= out.min() and out.max() <= 1
    assert out[..., 0].std() > img[..., 0].std()


def test_pipeline_com_todos_os_passos_novos():
    img = _rgb(gradient=0.03, tint=(1.0, 1.15, 0.9))
    params = process.resolve_params("nebula", {"deconvolution": 0.4, "star_reduction": 0.5, "hdr": 0.4, "local_contrast": 0.3, "scnr": 0.7})
    out, rep = process.run(img, params)
    assert out.shape == (img.shape[0] - 8, img.shape[1] - 12, 3)
    assert 0 <= out.min() and out.max() <= 1
    assert rep["color_calibration"] == "stars"
    assert "deconvolution" in rep and "star_reduction" in rep


def test_parametros_antigos_continuam_valendo():
    old = {"gradient": "auto", "gradient_strength": 1.0, "color_calibration": True, "stretch": 0.5, "background_level": 0.12,
           "denoise": "wavelet", "denoise_strength": 0.4, "contrast": 0.1, "saturation": 1.2, "crop_pct": 1.0}
    from src.services.imaging_options import normalize_params

    p = normalize_params(old)
    assert p["color_calibration"] == "stars" and p["scnr"] == 0.0 and p["hdr"] == 0.0


def test_pcc_sem_plate_solving_cai_nas_estrelas():
    img = _rgb(tint=(1.2, 1.0, 0.8))
    out, rep = process.run(img, process.resolve_params("natural", {"color_calibration": "photometric"}))
    assert rep["color_calibration"] == "stars"
    assert "plate solving" in rep["color_note"]


# ------------------------------------------------------------------ plate solving + PCC

RESPONSE = {"r": 0.8, "g": 1.0, "b": 0.6}  # resposta da "câmera" por canal


def _sky(mirrored=False, rotation=25.0, n=400, seed=4, h=600, w=900, scale=3.0, ra0=83.8, dec0=-5.4):
    """Catálogo simulado + imagem renderizada com um WCS conhecido."""
    from astropy.wcs import WCS

    rng = np.random.default_rng(seed)
    half = 0.5 * np.hypot(w, h) * scale / 3600 * 1.3
    ra = ra0 + rng.uniform(-half, half, n) / np.cos(np.radians(dec0))
    dec = dec0 + rng.uniform(-half, half, n)
    g = rng.uniform(8.0, 12.5, n)
    color = rng.normal(0.5, 0.35, n)
    cat = np.zeros(n, dtype=[("ra", "f8"), ("dec", "f8"), ("b", "f8"), ("g", "f8"), ("r", "f8")])
    cat["ra"], cat["dec"], cat["g"] = ra, dec, g
    cat["b"], cat["r"] = g + color, g - 0.55 * color
    cat = cat[np.argsort(cat["g"])]
    wcs = WCS(naxis=2)
    wcs.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    wcs.wcs.crval = [ra0, dec0]
    wcs.wcs.crpix = [w / 2 + 0.5, h / 2 + 0.5]
    t = np.radians(rotation)
    s = scale / 3600
    cd = s * np.array([[-np.cos(t), np.sin(t)], [np.sin(t), np.cos(t)]])
    if mirrored:
        cd[:, 0] *= -1
    wcs.wcs.cd = cd
    x, y = wcs.world_to_pixel_values(cat["ra"], cat["dec"])
    chans = []
    for k in ("r", "g", "b"):
        flux = 10 ** (-0.4 * (cat[k] - 8.0)) * 0.5 * RESPONSE[k]
        stars = np.column_stack([x, y, flux])
        chans.append(syn.render(stars, h, w, sigma=1.5, background=0.03, noise=0.0008, seed=seed))
    return np.dstack(chans).astype(np.float32), cat, wcs


@pytest.mark.parametrize("mirrored", [False, True])
def test_plate_solving_com_dica_acha_centro_escala_e_rotacao(mirrored):
    img, cat, _ = _sky(mirrored=mirrored)
    sol = astrometry.solve(img.mean(axis=2), 83.8 + 0.04, -5.4 - 0.03, 3.1, catalog=cat)
    s = sol["summary"]
    assert s["matches"] >= 10 and s["rms_px"] < 1.0
    assert abs(s["ra_deg"] - 83.8) * 3600 * np.cos(np.radians(5.4)) < 6
    assert abs(s["dec_deg"] + 5.4) * 3600 < 6
    assert abs(s["scale_arcsec"] - 3.0) < 0.03
    assert s["mirrored"] == mirrored


def test_plate_solving_sem_casamento_explica():
    img, cat, _ = _sky()
    with pytest.raises(astrometry.AstrometryError):
        astrometry.solve(img.mean(axis=2), 120.0, 30.0, 3.0, catalog=_sky(seed=9, ra0=120, dec0=30)[1])


def test_pcc_recupera_a_resposta_da_camera_com_branco_solar():
    img, cat, wcs = _sky()
    res = astrometry.photometric_factors(img, wcs, cat, np.array([0.03, 0.03, 0.03]))
    solar_r, solar_b = 10 ** (0.4 * astrometry.SOLAR_G_MINUS_R), 10 ** (-0.4 * astrometry.SOLAR_B_MINUS_G)
    expected = [1 / (RESPONSE["r"] * solar_r), 1.0, 1 / (RESPONSE["b"] * solar_b)]
    assert res["stars"] >= 20
    assert np.allclose(res["factors"], expected, rtol=0.05)


def test_pcc_no_pipeline_com_contexto_e_previa_reduzida():
    img, cat, wcs = _sky()
    header = dict(wcs.to_header(relax=True))
    catalog = [[float(r["ra"]), float(r["dec"]), float(r["b"]), float(r["g"]), float(r["r"])] for r in cat]
    small = process.downscale(img, 600)
    ctx = {"astrometry": {"header": header, "catalog": catalog}, "factor": small.shape[1] / img.shape[1]}
    _, rep = process.run(small, process.resolve_params("natural", {"color_calibration": "photometric", "crop_pct": 2}), context=ctx)
    assert rep["color_calibration"] == "photometric" and rep["pcc_stars"] >= 15


def test_leitura_do_tsv_do_vizier():
    text = "#coment\nRA_ICRS\tDE_ICRS\tBrgb\tGrgb\tRrgb\tqlflag\ndeg\tdeg\tmag\tmag\tmag\t\n---\t---\t---\t---\t---\t-\n" \
           "083.86\t-05.46\t 16.5\t 16.3\t 15.8\t0\n083.87\t-05.43\t9.3\t9.4\t9.5\t0\nlixo\n"
    rows = astrometry._parse_tsv(text)
    assert len(rows) == 2 and rows[1]["g"] == pytest.approx(9.4)
    assert astrometry._parse_tsv("<html>erro</html>") is None


# ------------------------------------------------------------------ análise e recomendação

def test_analise_mede_gradiente_verde_e_estrelas():
    img = _rgb(h=500, w=750, gradient=0.04, tint=(0.9, 1.25, 0.85), sigma=1.4)
    a = analysis.analyze(img, scale_arcsec=2.0)
    assert a["gradient"]["amplitude_pct"] > 20
    assert a["gradient"]["brightest_side"] in ("lado direito", "canto superior direito", "canto inferior direito")
    assert a["color"]["bg_r_over_g"] < 0.8
    assert a["stars"]["fwhm_px"] == pytest.approx(1.4 * 2.3548, rel=0.25)
    assert a["stars"]["fwhm_arcsec"] == pytest.approx(a["stars"]["fwhm_px"] * 2.0, rel=0.01)
    assert a["capabilities"].keys() == {"gradient_ai", "denoise_ai", "bm3d"}


def test_analise_conta_pixels_quentes():
    img = _rgb(h=400, w=600)
    rng = np.random.default_rng(3)
    ys, xs = rng.integers(5, 395, 300), rng.integers(5, 595, 300)
    img[ys, xs] = 0.9
    a = analysis.analyze(img)
    assert a["hot_pixels_per_mp"] > 500


def _analysis(**over):
    base = {"width": 3000, "height": 2000, "channels": 3, "background_snr": 50,
            "gradient": {"amplitude_pct": 1.0, "brightest_side": "centro", "radial_share": 0.1, "vignetting_pct": 0},
            "signal": {"extended_area_pct": 5, "dynamic_range": 3, "object_snr": 20},
            "stars": {"count_per_mp": 200, "fwhm_px": 2.8, "fwhm_arcsec": 4.0, "elongation": 0.05, "saturated_pct": 0.01},
            "color": {"bg_r_over_g": 1.0, "bg_b_over_g": 1.0, "green_excess_pct": 0.5},
            "black_clip_pct": 0, "hot_pixels_per_mp": 2, "fov_deg": [2.0, 1.3], "capabilities": {"gradient_ai": False, "denoise_ai": False, "bm3d": False}}
    for k, v in over.items():
        base[k] = {**base[k], **v} if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return base


def test_recomendacao_para_imagem_boa():
    adv = treatment_advisor.advise(_analysis())
    assert adv["problems"][0]["key"] == "ok"
    assert adv["params"]["color_calibration"] == "stars"
    assert adv["params"]["deconvolution"] == 0.0


def test_recomendacao_para_imagem_problematica():
    a = _analysis(gradient={"amplitude_pct": 22, "brightest_side": "base", "radial_share": 0.7, "vignetting_pct": 14},
                  signal={"object_snr": 2.0}, color={"green_excess_pct": 9.0, "bg_r_over_g": 1.4},
                  stars={"elongation": 0.3}, black_clip_pct=1.2, hot_pixels_per_mp=80,
                  capabilities={"gradient_ai": True, "denoise_ai": True, "bm3d": True})
    a["width"], a["height"] = 3000, 2000
    adv = treatment_advisor.advise(a, {"has_flats": False, "integration_s": 1200})
    keys = {p["key"] for p in adv["problems"]}
    assert {"gradient", "vignetting", "color_cast", "green", "noise", "elongated", "black_clip", "hot_pixels"} <= keys
    assert adv["problems"][0]["severity"] == "danger"
    p = adv["params"]
    assert p["gradient"] == "ai" and p["scnr"] == 0.8 and p["denoise_strength"] == 0.75 and p["denoise"] == "ai"
    assert p["star_reduction"] >= 0.35 and p["background_level"] >= 0.13
    assert any("flats" in t for t in adv["next_session"])


def test_recomendacao_respeita_alvo_mono_e_tamanho():
    adv = treatment_advisor.advise(_analysis(channels=1), {"target_kind": "galaxy"})
    assert adv["preset"] == "galaxy" and adv["params"]["color_calibration"] == "none"
    big = _analysis(signal={"object_snr": 5}, capabilities={"gradient_ai": False, "denoise_ai": True, "bm3d": False})
    big["width"], big["height"] = 6000, 4000
    assert treatment_advisor.advise(big)["params"]["denoise"] == "wavelet"


def test_recomendacao_estrelas_grandes_e_subamostradas():
    soft = treatment_advisor.advise(_analysis(stars={"fwhm_px": 5.6}, signal={"object_snr": 25}))
    assert soft["params"]["deconvolution"] == 0.5
    small = treatment_advisor.advise(_analysis(stars={"fwhm_px": 1.4}), {"frames": 30})
    assert small["params"]["deconvolution"] == 0.0
    assert any(p["key"] == "undersampled" for p in small["problems"])
    assert any("drizzle" in t for t in small["next_session"])


def test_recomendacao_usa_pcc_quando_resolvida():
    a = _analysis()
    a["astrometry"] = {"summary": {"ra_deg": 10, "dec_deg": 41}}
    assert treatment_advisor.advise(a)["params"]["color_calibration"] == "photometric"


def test_prompt_do_assistente_so_tem_fatos_e_conhecimento_dos_problemas():
    a = _analysis(gradient={"amplitude_pct": 12})
    a["hints"] = {"ra_deg": 1.0, "center_source": "alvo M31"}
    adv = treatment_advisor.advise(a)
    prompt = treatment_knowledge.build_prompt(a, adv, {"target_name": "M31", "frames": 20})
    assert "gradient" in prompt and "Modelar o fundo" in prompt
    assert "Bahtinov" not in prompt  # só o conhecimento dos problemas achados
    assert "center_source" not in prompt and "hints" not in prompt
