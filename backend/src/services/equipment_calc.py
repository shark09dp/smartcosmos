"""Calculadoras de campo (funções puras, testadas em tests/test_calculators.py).

- Regra dos 500: t = 500 / (focal × fator de corte). Antiga, pensada para filme; em sensores com pixels pequenos ainda risca.
- NPF simplificada: t = (35·N + 30·p) / f   (N = abertura f/, p = pixel em µm, f = focal real em mm).
- NPF completa (Frédéric Michaud, Société Astronomique de France): t = (16,856·N + 0,0997·f + 13,713·p) / (f · cos δ),
  δ = declinação do alvo (0° no equador celeste = pior caso; perto do polo a exposição pode ser maior).
- Campo de visão: 2·atan(lado do sensor / 2f). Escala: 206,265 · p / f (segundos de arco por pixel).
"""
import math

FULL_FRAME_DIAGONAL_MM = math.hypot(36.0, 24.0)  # 43,27 mm


def crop_factor(sensor_w_mm: float, sensor_h_mm: float) -> float:
    return FULL_FRAME_DIAGONAL_MM / math.hypot(sensor_w_mm, sensor_h_mm)


def pixel_size_um(sensor_w_mm: float, resolution_x: int) -> float:
    return sensor_w_mm / resolution_x * 1000.0


def rule_500(focal_mm: float, crop: float) -> float:
    return 500.0 / (focal_mm * crop)


def npf_simple(focal_mm: float, f_number: float, pixel_um: float) -> float:
    return (35.0 * f_number + 30.0 * pixel_um) / focal_mm


def npf_full(focal_mm: float, f_number: float, pixel_um: float, declination_deg: float = 0.0) -> float:
    cos_d = max(math.cos(math.radians(declination_deg)), 0.05)  # perto do polo a fórmula diverge: limita
    return (16.856 * f_number + 0.0997 * focal_mm + 13.713 * pixel_um) / (focal_mm * cos_d)


def fov_deg(sensor_mm: float, focal_mm: float) -> float:
    return math.degrees(2.0 * math.atan(sensor_mm / (2.0 * focal_mm)))


def pixel_scale_arcsec(pixel_um: float, focal_mm: float) -> float:
    return 206.265 * pixel_um / focal_mm


def exposure_report(
    *,
    sensor_w_mm: float,
    sensor_h_mm: float,
    pixel_um: float,
    focal_mm: float,
    f_number: float,
    declination_deg: float = 0.0,
    tracking: bool = False,
) -> dict:
    crop = crop_factor(sensor_w_mm, sensor_h_mm)
    r500 = rule_500(focal_mm, crop)
    simple = npf_simple(focal_mm, f_number, pixel_um)
    full = npf_full(focal_mm, f_number, pixel_um, declination_deg)
    notes = [
        "Use a NPF como ponto de partida: amplie a foto a 100% e confira se as estrelas estão redondas.",
        "A regra dos 500 é mais permissiva e costuma riscar estrelas em sensores modernos.",
    ]
    if tracking:
        notes.append(
            "Com montagem que acompanha o céu (rastreador/equatorial), o limite passa a ser o alinhamento polar e o erro "
            "periódico da montagem, não estas fórmulas: teste exposições crescentes (ex.: 30, 60, 120 s) e confira o redondo das estrelas."
        )
    return {
        "crop_factor": round(crop, 2),
        "equivalent_focal_mm": round(focal_mm * crop, 1),
        "rule_500_s": round(r500, 1),
        "npf_simple_s": round(simple, 1),
        "npf_full_s": round(full, 1),
        # Recomendação: NPF simplificada (a mais usada). A completa é o limite rigoroso, para estrelas perfeitamente pontuais.
        "recommended_s": round(min(simple, r500), 1),
        "fov_w_deg": round(fov_deg(sensor_w_mm, focal_mm), 2),
        "fov_h_deg": round(fov_deg(sensor_h_mm, focal_mm), 2),
        "pixel_scale_arcsec": round(pixel_scale_arcsec(pixel_um, focal_mm), 2),
        "tracking": tracking,
        "notes": notes,
    }
