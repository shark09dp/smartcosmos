"""Astrometria (plate solving com dica) e calibração de cor fotométrica (PCC) pelo catálogo Gaia RGB.

Plate solving "com dica": precisamos de um centro aproximado (alvo da sessão, cabeçalho do FITS ou RA/Dec digitados) e
da escala aproximada (câmera + focal do kit). As estrelas mais brilhantes da imagem são casadas com as do catálogo por
triângulos (astroalign, o mesmo do alinhamento), testando as duas orientações do espelho; com os pares, ajustamos um
WCS tangente (astropy). Sem dica não há solução: a busca "cega" no céu inteiro exigiria índices de vários GB.

Catálogo: "RGB photometric calibration of 213 million Gaia stars" (Cardiel et al. 2021, VizieR II/374), que traz
magnitudes B, G e R já no sistema RGB. Consulta simples por cone no VizieR (só coordenadas do céu saem do servidor;
nada do usuário). Espelhos em `settings.VIZIER_MIRRORS`.

PCC: para cada estrela casada, medimos o fluxo em R, G e B na imagem linear e comparamos com o fluxo do catálogo.
A mediana das razões dá o fator de cada canal. O branco de referência é o Sol (estrela G2V), como no "branco médio"
dos programas de astrofotografia: estrelas tipo Sol ficam brancas, as quentes azuladas e as frias alaranjadas.
"""
from __future__ import annotations

import logging

import numpy as np

log = logging.getLogger(__name__)

# Cores do Sol no sistema RGB do catálogo (aprox. Johnson B-V = 0,65 e V-Rc = 0,36; o RGB de Cardiel et al. segue
# de perto B, V e Rc). Usadas para que uma estrela G2V vire branca.
SOLAR_B_MINUS_G = 0.65
SOLAR_G_MINUS_R = 0.36
SOLVE_STARS = 60
MIN_MATCHES = 8


class AstrometryError(ValueError):
    pass


# ------------------------------------------------------------------ catálogo

def query_gaia_rgb(ra_deg: float, dec_deg: float, radius_deg: float, max_rows: int = 2000, max_mag: float = 16.0) -> np.ndarray:
    """Estrelas do Gaia RGB num cone: array estruturado (ra, dec, b, g, r), da mais brilhante para a mais fraca."""
    import httpx

    from ...core.config import settings

    params = {
        "-source": "II/374", "-out": "RA_ICRS DE_ICRS Brgb Grgb Rrgb qlflag", "-out.max": str(max_rows),
        "-c": f"{ra_deg:.6f} {dec_deg:+.6f}", "-c.rd": f"{radius_deg:.4f}", "-sort": "Grgb", "Grgb": f"<{max_mag}",
        "qlflag": "0",
    }
    last: Exception | None = None
    for base in settings.VIZIER_MIRRORS:
        try:
            r = httpx.get(f"{base.rstrip('/')}/viz-bin/asu-tsv", params=params, timeout=40,
                          headers={"User-Agent": "SmartCosmos (astrofotografia pessoal)"})
            r.raise_for_status()
            rows = _parse_tsv(r.text)
            if rows is not None:
                return rows
        except Exception as exc:  # espelho fora do ar: tenta o próximo
            last = exc
            log.info("VizieR %s falhou: %s", base, exc)
    raise AstrometryError("O catálogo de estrelas (VizieR) não respondeu. Tente de novo mais tarde.") from last


def _parse_tsv(text: str) -> np.ndarray | None:
    lines = [ln for ln in text.splitlines() if ln and not ln.startswith("#")]
    if not lines or "RA_ICRS" not in lines[0]:
        return None
    header = lines[0].split("\t")
    idx = {name: header.index(name) for name in ("RA_ICRS", "DE_ICRS", "Brgb", "Grgb", "Rrgb")}
    out = []
    for ln in lines[3:]:  # cabeçalho, unidades e separador
        parts = ln.split("\t")
        try:
            out.append(tuple(float(parts[idx[k]]) for k in ("RA_ICRS", "DE_ICRS", "Brgb", "Grgb", "Rrgb")))
        except (ValueError, IndexError):
            continue
    return np.array(out, dtype=[("ra", "f8"), ("dec", "f8"), ("b", "f8"), ("g", "f8"), ("r", "f8")])


# ------------------------------------------------------------------ plate solving

def _tangent(ra: np.ndarray, dec: np.ndarray, ra0: float, dec0: float) -> tuple[np.ndarray, np.ndarray]:
    """Projeção gnomônica em graus (ξ para o leste, η para o norte)."""
    ra, dec, ra0, dec0 = map(np.radians, (ra, dec, ra0, dec0))
    cosc = np.sin(dec0) * np.sin(dec) + np.cos(dec0) * np.cos(dec) * np.cos(ra - ra0)
    xi = np.cos(dec) * np.sin(ra - ra0) / cosc
    eta = (np.cos(dec0) * np.sin(dec) - np.sin(dec0) * np.cos(dec) * np.cos(ra - ra0)) / cosc
    return np.degrees(xi), np.degrees(eta)


def image_stars(lum: np.ndarray, n: int = SOLVE_STARS) -> np.ndarray:
    """(x, y, fluxo) das estrelas mais brilhantes e bem formadas."""
    from .metrics import detect, good_stars

    _, bkg, objs, _ = detect(np.ascontiguousarray(lum, dtype=np.float32))
    stars = good_stars(objs, 0.95 - float(np.median(bkg.back())))
    if len(stars) == 0:
        return np.zeros((0, 3))
    order = np.argsort(-stars["flux"])[:n]
    return np.column_stack([stars["x"][order], stars["y"][order], stars["flux"][order]])


def solve(lum: np.ndarray, ra_deg: float, dec_deg: float, scale_arcsec: float, catalog: np.ndarray | None = None) -> dict:
    """Resolve a imagem. Devolve o cabeçalho WCS (dict) e um resumo (centro, escala, rotação, pares, erro)."""
    import astroalign
    from astropy.coordinates import SkyCoord
    from astropy.wcs.utils import fit_wcs_from_points, proj_plane_pixel_scales

    h, w = lum.shape
    pts = image_stars(lum, 300)
    if len(pts) < MIN_MATCHES:
        raise AstrometryError("Estrelas insuficientes na imagem para resolver a posição no céu.")
    half_diag_deg = 0.5 * np.hypot(w, h) * scale_arcsec / 3600
    if catalog is None:
        catalog = query_gaia_rgb(ra_deg, dec_deg, half_diag_deg * 1.2, max_rows=400)
    if len(catalog) < MIN_MATCHES:
        raise AstrometryError("O catálogo tem poucas estrelas nesta região.")
    # Os dois conjuntos num círculo central (raio = metade do lado menor): não depende da rotação, que é desconhecida.
    radius_px = 0.5 * min(w, h)
    pts = pts[np.hypot(pts[:, 0] - w / 2, pts[:, 1] - h / 2) < radius_px][:40]
    if len(pts) < MIN_MATCHES:
        raise AstrometryError("Estrelas insuficientes no centro da imagem para resolver a posição no céu.")
    xi, eta = _tangent(catalog["ra"], catalog["dec"], ra_deg, dec_deg)
    inside = np.hypot(xi, eta) * 3600 / scale_arcsec < radius_px
    cat = catalog[inside][: int(len(pts) * 1.3)]
    cxi, ceta = xi[inside][: len(cat)], eta[inside][: len(cat)]
    best = None
    for parity in (1, -1):
        # Escala aproximada: graus -> pixels, com o centro da imagem no centro da dica.
        cx = w / 2 - parity * cxi * 3600 / scale_arcsec
        cy = h / 2 - ceta * 3600 / scale_arcsec
        ref = np.column_stack([cx, cy])
        try:
            _, (src_m, dst_m) = astroalign.find_transform(pts[:, :2], ref, max_control_points=40)
        except Exception:
            continue
        if best is None or len(src_m) > len(best[0]):
            best = (src_m, dst_m, ref)
    if best is None or len(best[0]) < MIN_MATCHES:
        raise AstrometryError(
            "Não foi possível casar as estrelas com o catálogo. Confira o alvo (centro) e a escala (câmera e focal do kit)."
        )
    src_m, dst_m, ref = best
    # Para cada par, a estrela do catálogo correspondente (a mais próxima do ponto projetado).
    idx = [int(np.argmin(np.hypot(ref[:, 0] - d[0], ref[:, 1] - d[1]))) for d in dst_m]
    sky = SkyCoord(cat["ra"][idx], cat["dec"][idx], unit="deg")
    wcs = fit_wcs_from_points((src_m[:, 0], src_m[:, 1]), sky, projection="TAN")
    px, py = wcs.world_to_pixel(sky)
    rms = float(np.sqrt(np.mean((px - src_m[:, 0]) ** 2 + (py - src_m[:, 1]) ** 2)))
    if rms > 3.0:
        raise AstrometryError("A solução ficou imprecisa (erro alto); a imagem pode estar muito distorcida.")
    center = wcs.pixel_to_world(w / 2, h / 2)
    scales = proj_plane_pixel_scales(wcs) * 3600
    cd = wcs.wcs.cd if wcs.wcs.has_cd() else wcs.pixel_scale_matrix
    rotation = float(np.degrees(np.arctan2(cd[0, 1], cd[1, 1])))
    header = {k: (v if not isinstance(v, np.generic) else v.item()) for k, v in wcs.to_header(relax=True).items()}
    return {
        "header": header,
        "summary": {
            "ra_deg": round(float(center.ra.deg), 5), "dec_deg": round(float(center.dec.deg), 5),
            "scale_arcsec": round(float(np.mean(scales)), 3), "rotation_deg": round(rotation, 2),
            "fov_deg": [round(w * float(np.mean(scales)) / 3600, 3), round(h * float(np.mean(scales)) / 3600, 3)],
            "matches": int(len(src_m)), "rms_px": round(rms, 2), "mirrored": bool(np.linalg.det(cd) > 0),
        },
    }


def wcs_from_header(header: dict, factor: float = 1.0):
    """WCS do cabeçalho; `factor` < 1 para a imagem reduzida (prévia)."""
    from astropy.io.fits import Header
    from astropy.wcs import WCS

    wcs = WCS(Header(header))
    if factor != 1.0:
        wcs.wcs.crpix = (wcs.wcs.crpix - 0.5) * factor + 0.5
        if wcs.wcs.has_cd():
            wcs.wcs.cd = wcs.wcs.cd / factor
        else:
            wcs.wcs.cdelt = wcs.wcs.cdelt / factor
    return wcs


# ------------------------------------------------------------------ PCC

def photometric_factors(img: np.ndarray, wcs, catalog: np.ndarray, bg: np.ndarray | None = None) -> dict:
    """Fatores R, G, B (G = 1) pela comparação com o Gaia RGB, com o Sol como branco de referência."""
    import sep

    if img.ndim != 3 or img.shape[2] != 3:
        raise AstrometryError("A calibração fotométrica só vale para imagens coloridas.")
    h, w, _ = img.shape
    x, y = wcs.world_to_pixel_values(catalog["ra"], catalog["dec"])
    x, y = np.asarray(x), np.asarray(y)
    margin = 12
    inside = (x > margin) & (x < w - margin) & (y > margin) & (y < h - margin)
    if inside.sum() < 15:
        raise AstrometryError("Poucas estrelas do catálogo dentro da imagem.")
    cat, x, y = catalog[inside], x[inside], y[inside]
    if bg is None:
        bg = np.array([float(np.median(img[::4, ::4, k])) for k in range(3)])
    peak = float(np.percentile(img[::4, ::4].max(axis=2), 99.99))
    flux = []
    for k in range(3):
        ch = np.ascontiguousarray(img[..., k] - bg[k], dtype=np.float32)
        f, ferr, _ = sep.sum_circle(ch, x, y, 4.0, bkgann=(7.0, 11.0))
        flux.append(f)
    flux = np.asarray(flux)
    # Fora: saturadas (núcleo perto do máximo), fracas (fluxo baixo) e coladas a outra estrela do catálogo.
    core = np.array([img[int(round(yy)), int(round(xx))].max() for xx, yy in zip(x, y)])
    ok = np.all(flux > 0, axis=0) & (core < 0.85 * peak)
    if ok.sum() >= 30:
        ok &= flux[1] > np.percentile(flux[1][ok], 20)
    if ok.sum() < 12:
        raise AstrometryError("Estrelas não saturadas insuficientes para a calibração fotométrica.")
    ref = 10 ** (-0.4 * np.vstack([cat["r"], cat["g"], cat["b"]]))  # fluxo do catálogo por canal (R, G, B)
    ratio = (flux / ref)[:, ok]
    rel = ratio / ratio[1]  # resposta da câmera de cada canal em relação ao verde, estrela a estrela
    k = np.median(rel, axis=1)
    spread = float(np.median(np.abs(rel - k[:, None]), axis=1)[[0, 2]].mean() / max(k[[0, 2]].mean(), 1e-9))
    # Branco solar: fluxo relativo de uma estrela G2V no sistema do catálogo.
    solar = np.array([10 ** (0.4 * SOLAR_G_MINUS_R), 1.0, 10 ** (-0.4 * SOLAR_B_MINUS_G)])  # R/G, G/G, B/G
    factors = 1.0 / (k * solar)
    factors /= factors[1]
    return {"factors": [round(float(f), 4) for f in factors], "stars": int(ok.sum()), "spread": round(spread, 3)}
