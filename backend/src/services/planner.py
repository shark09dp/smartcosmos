"""Recomendações da sessão: modo de foto, exposição, ISO, quantidade de frames, calibração, enquadramento e checklist.

Regras simples e explicáveis (o iniciante vê o porquê de cada número na ficha de campo). Funções puras.
"""
import math

from . import equipment_calc as calc
from .astro.catalog import TARGETS_BY_KEY

CALIBRATION = {
    "darks": (20, "Mesmo ISO, exposição e temperatura das lights, com a tampa na lente. Faça no fim da sessão, no mesmo lugar."),
    "flats": (25, "Mesmo foco e abertura, sem mexer na câmera: camiseta branca esticada ou tela branca na frente da lente, modo Av."),
    "bias": (30, "Tampa na lente, ISO das lights, menor tempo de exposição possível. Pode ser feito em casa."),
}


def mode_for(target: dict | None, rig: dict | None) -> str:
    kind = (target or {}).get("kind")
    if kind == "moon":
        return "moon"
    if kind == "planet":
        return "planet"
    if kind == "milky_way" or (kind in (None, "region", "dark_nebula") and rig and rig["focal_mm"] <= 35):
        return "landscape"
    return "deep_sky"


def framing(target: dict | None, rig: dict | None) -> dict | None:
    if not target or not rig or target.get("key") not in TARGETS_BY_KEY:
        return None
    size_deg = TARGETS_BY_KEY[target["key"]].size_arcmin / 60
    fov_w = calc.fov_deg(rig["sensor_w_mm"], rig["focal_mm"])
    fov_h = calc.fov_deg(rig["sensor_h_mm"], rig["focal_mm"])
    ratio = size_deg / min(fov_w, fov_h)
    if ratio > 1:
        verdict, text = "nao_cabe", "O alvo é maior que o quadro: use uma focal menor ou faça um mosaico."
    elif ratio < 0.1:
        verdict, text = "pequeno", "O alvo fica pequeno no quadro: dá para recortar depois, mas uma focal maior mostraria mais detalhe."
    else:
        verdict, text = "bom", "O alvo ocupa bem o quadro."
    return {"fov_w_deg": round(fov_w, 2), "fov_h_deg": round(fov_h, 2), "target_size_deg": round(size_deg, 2),
            "ratio": round(ratio, 2), "verdict": verdict, "text": text}


def recommend(profile: dict, rig: dict | None, max_lights: int | None) -> dict:
    target = profile.get("target")
    mode = mode_for(target, rig)
    out: dict = {"mode": mode, "notes": []}

    if mode == "moon":
        out.update(iso="100–200", aperture="f/8", exposure="1/125 a 1/500 s (ajuste pelo histograma: a Lua não pode estourar)",
                   lights=50, integration_min=None, calibration={},
                   notes=["Faça várias fotos rápidas (ou um vídeo curto) e empilhe: reduz o ruído e a turbulência do ar.",
                          "Foco manual com zoom no Live View, na borda entre a parte clara e a escura (terminador)."])
        return out
    if mode == "planet":
        out.update(iso="400–1600", aperture="aberta", exposure="vídeo de 60 a 120 s, o mais rápido possível sem escurecer demais",
                   lights=None, integration_min=None, calibration={},
                   notes=["Planetas pedem focal longa (telescópio + barlow). Grave vídeo e empilhe os melhores quadros.",
                          "Fotografe quando o planeta estiver mais alto: menos turbulência."])
        return out

    if rig is None:
        out["notes"].append("Escolha um kit para receber tempo de exposição, ISO e número de fotos calculados para o seu equipamento.")
        return out

    dec = (target or {}).get("dec_deg")
    if dec is None:
        dec = TARGETS_BY_KEY["milky-way-core"].dec_deg
    report = calc.exposure_report(
        sensor_w_mm=rig["sensor_w_mm"], sensor_h_mm=rig["sensor_h_mm"], pixel_um=rig["pixel_um"],
        focal_mm=rig["focal_mm"], f_number=rig["f_number"], declination_deg=dec, tracking=rig["tracking"],
    )
    if rig["tracking"]:
        exposure_s = 120 if rig["focal_mm"] <= 85 else (60 if rig["focal_mm"] <= 300 else 30)
        out["notes"].append("Com montagem que acompanha o céu, o limite é o alinhamento polar: comece pelo tempo sugerido, "
                            "confira as estrelas a 100% e aumente se estiverem redondas.")
    else:
        exposure_s = max(1, math.floor(report["recommended_s"]))
    iso = rig.get("best_iso") or (800 if rig["tracking"] else 1600)

    usable_h = (target or {}).get("hours_moonless") if mode == "deep_sky" else profile["milky_way_core"]["hours_moonless"]
    if not usable_h:
        usable_h = profile["moonless_dark_hours"] or profile["dark_hours"]
    if mode == "landscape":
        integration_min = min(15.0, max(5.0, usable_h * 60 * 0.15))
    else:
        integration_min = min(240.0, max(20.0, usable_h * 60 * 0.8))
    lights = max(10, math.ceil(integration_min * 60 / exposure_s))
    if max_lights is not None and lights > max_lights:
        out["notes"].append(f"Seu plano empilha até {max_lights} fotos por vez: tire as {lights}, mas o empilhamento usará as {max_lights} melhores.")

    out.update(
        exposure_s=exposure_s,
        exposure_math=report,
        iso=str(iso),
        aperture=f"f/{rig['f_number']:g} (aberta; feche 1/3 de ponto se as estrelas dos cantos ficarem deformadas)",
        lights=lights,
        integration_min=round(lights * exposure_s / 60),
        interval_s=2,
        white_balance="3900 K (ou automático: em RAW dá para ajustar depois)",
        calibration={k: {"count": n, "how": how} for k, (n, how) in CALIBRATION.items()},
        framing=framing(target, rig),
    )
    if mode == "landscape":
        out["notes"].append("Faça também uma foto do chão (primeiro plano) no crepúsculo ou com ISO alto e exposição longa: "
                            "juntar céu e chão depois deixa o resultado muito mais limpo.")
    return out


BASE_CHECKLIST = [
    "Baterias carregadas (e reservas no bolso, o frio descarrega mais rápido)",
    "Cartões de memória formatados e com espaço",
    "Câmera em RAW, modo manual (M) e foco manual",
    "Estabilização de imagem DESLIGADA (lente e câmera) no tripé",
    "Redução de ruído de longa exposição DESLIGADA (os darks fazem isso melhor)",
    "Intervalômetro ou disparador remoto",
    "Lanterna com luz vermelha",
    "Tripé firme (sem a coluna central levantada)",
    "Pano/flanela e aquecedor de lente ou aquecedores de mão (orvalho)",
    "Roupa quente, água e algo para comer",
    "Avisar alguém aonde você vai e a que horas volta",
    "Previsão de nuvens conferida no dia",
]
EXTRA = {
    "tracking": ["Montagem/rastreador com bateria carregada", "Bússola ou app para o alinhamento polar (polo sul celeste)",
                 "Contrapeso e chaves de ajuste"],
    "landscape": ["Primeiro plano escolhido de dia (árvore, rocha, construção)", "Foto do primeiro plano no crepúsculo"],
    "deep_sky": ["Mapa do céu / app para achar o alvo", "Filtro (se for usar) limpo e encaixado"],
    "calibration": ["Tampa da lente para os darks", "Camiseta branca ou tablet com tela branca para os flats"],
    "moon": ["Zoom no Live View para o foco"],
    "planet": ["Barlow e cabo para gravar vídeo"],
}


def checklist(mode: str, tracking: bool) -> list[dict]:
    items = list(BASE_CHECKLIST)
    if tracking:
        items += EXTRA["tracking"]
    items += EXTRA.get(mode, [])
    if mode in ("landscape", "deep_sky"):
        items += EXTRA["calibration"]
    return [{"id": f"c{i}", "text": text, "done": False} for i, text in enumerate(items, 1)]
