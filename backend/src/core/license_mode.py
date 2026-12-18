"""Modo de licenciamento (docs/DECISOES.md D-001; desligamento em docs/BACKLOG.md BL-001).

Componentes de uso NÃO COMERCIAL só podem ser carregados por `require_noncommercial(...)`: em `commercial` eles ficam
indisponíveis em tempo de execução, e o CI (`scripts/license_gate.py`) barra a build se estiverem instalados.
"""
from .config import settings

# Pacote/arquivo -> licença e motivo. Mesma lista usada pelo license_gate do CI.
NONCOMMERCIAL_COMPONENTS: dict[str, str] = {
    "bm3d": "Tampere University: uso não comercial (denoise)",
    "bm4d": "Tampere University: uso não comercial (dependência do bm3d)",
    "graxpert-models": "GraXpert AI models: CC BY-NC-SA 4.0 (gradiente, denoise, deconvolução)",
}


class NonCommercialBlocked(RuntimeError):
    pass


def mode() -> str:
    return settings.LICENSE_MODE


def noncommercial_allowed() -> bool:
    return settings.LICENSE_MODE == "personal"


def require_noncommercial(component: str) -> None:
    """Chame antes de importar/carregar um componente de uso não comercial."""
    if component not in NONCOMMERCIAL_COMPONENTS:
        raise ValueError(f"Componente desconhecido: {component} (declare-o em NONCOMMERCIAL_COMPONENTS)")
    if not noncommercial_allowed():
        raise NonCommercialBlocked(
            f"{component} é de uso não comercial ({NONCOMMERCIAL_COMPONENTS[component]}) e está bloqueado com LICENSE_MODE=commercial."
        )
