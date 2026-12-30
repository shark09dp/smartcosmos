"""Presets do tratamento "Auto-Cosmos" (sem dependência científica: a API lista e valida, o worker executa).

Cada valor tem faixa validada em schemas/processing.py (ProcessOverrides). Significado em services/imaging/process.py.
"""

_BASE = {"gradient": "auto", "gradient_strength": 1.0, "color_calibration": "stars", "scnr": 0.0, "deconvolution": 0.0,
         "stretch": 0.5, "background_level": 0.12, "denoise": "wavelet", "denoise_strength": 0.4, "star_reduction": 0.0,
         "local_contrast": 0.0, "hdr": 0.0, "contrast": 0.1, "saturation": 1.2, "crop_pct": 1.0}

PRESETS: dict[str, dict] = {
    "natural": dict(_BASE),
    "nebula": {**_BASE, "stretch": 0.7, "background_level": 0.13, "denoise_strength": 0.55, "star_reduction": 0.3,
               "local_contrast": 0.25, "contrast": 0.15, "saturation": 1.5, "scnr": 0.5},
    "galaxy": {**_BASE, "stretch": 0.55, "background_level": 0.1, "denoise_strength": 0.45, "deconvolution": 0.25,
               "hdr": 0.3, "local_contrast": 0.15, "contrast": 0.25, "saturation": 1.3},
    "milky_way": {**_BASE, "gradient_strength": 0.8, "stretch": 0.45, "background_level": 0.14, "denoise_strength": 0.35,
                  "star_reduction": 0.25, "local_contrast": 0.2, "contrast": 0.2, "saturation": 1.35, "crop_pct": 1.5},
    # Lua: outro tratamento (services/imaging/lunar.py). Só usa deconvolution (nitidez), stretch (brilho), denoise,
    # local_contrast, contrast e saturation (cor mineral); o resto fica desligado.
    "lunar": {**_BASE, "gradient": "none", "gradient_strength": 0.0, "color_calibration": "none", "deconvolution": 0.6, "stretch": 0.5,
              "denoise": "none", "denoise_strength": 0.3, "local_contrast": 0.3, "contrast": 0.2, "saturation": 1.3, "crop_pct": 0.0},
}
PRESET_LABELS = {"natural": "Natural", "nebula": "Nebulosa", "galaxy": "Galáxia", "milky_way": "Via Láctea", "lunar": "Lua"}


def resolve_params(preset: str, overrides: dict | None) -> dict:
    base = dict(PRESETS.get(preset, PRESETS["natural"]))
    base.update({k: v for k, v in (overrides or {}).items() if v is not None and k in base})
    return normalize_params(base)


def normalize_params(params: dict) -> dict:
    """Completa parâmetros antigos (antes dos passos novos) e converte `color_calibration` booleano."""
    out = {**_BASE, **params}
    cc = out.get("color_calibration")
    if cc is True:
        out["color_calibration"] = "stars"
    elif cc is False or cc is None:
        out["color_calibration"] = "none"
    return out
