"""Presets do tratamento "Auto-Cosmos" (sem dependência científica: a API lista e valida, o worker executa).

Cada valor tem faixa validada em schemas/processing.py (ProcessOverrides). Significado em services/imaging/process.py.
"""

PRESETS: dict[str, dict] = {
    "natural": {"gradient": "auto", "gradient_strength": 1.0, "color_calibration": True, "stretch": 0.5, "background_level": 0.12,
                "denoise": "wavelet", "denoise_strength": 0.4, "contrast": 0.1, "saturation": 1.2, "crop_pct": 1.0},
    "nebula": {"gradient": "auto", "gradient_strength": 1.0, "color_calibration": True, "stretch": 0.7, "background_level": 0.13,
               "denoise": "wavelet", "denoise_strength": 0.55, "contrast": 0.15, "saturation": 1.5, "crop_pct": 1.0},
    "galaxy": {"gradient": "auto", "gradient_strength": 1.0, "color_calibration": True, "stretch": 0.55, "background_level": 0.1,
               "denoise": "wavelet", "denoise_strength": 0.45, "contrast": 0.25, "saturation": 1.3, "crop_pct": 1.0},
    "milky_way": {"gradient": "auto", "gradient_strength": 0.8, "color_calibration": True, "stretch": 0.45, "background_level": 0.14,
                  "denoise": "wavelet", "denoise_strength": 0.35, "contrast": 0.2, "saturation": 1.35, "crop_pct": 1.5},
}
PRESET_LABELS = {"natural": "Natural", "nebula": "Nebulosa", "galaxy": "Galáxia", "milky_way": "Via Láctea"}


def resolve_params(preset: str, overrides: dict | None) -> dict:
    base = dict(PRESETS.get(preset, PRESETS["natural"]))
    base.update({k: v for k, v in (overrides or {}).items() if v is not None and k in base})
    return base
