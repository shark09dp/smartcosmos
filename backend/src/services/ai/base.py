"""Interface comum dos provedores de IA (docs/DECISOES.md D-002).

Todo adaptador recebe a chave já aberta (só em memória, durante a chamada) e devolve tipos simples. A lógica de qual
provedor/modelo usar, teto de gasto e registro de uso fica em `router.py`, nunca no adaptador.
"""
from dataclasses import dataclass, field
from typing import Protocol


class AIProviderError(RuntimeError):
    """Falha do provedor com mensagem segura para exibir (nunca contém a chave).

    `kind`: busy (sobrecarregado), no_quota (sem cota), blocked (modelo indisponível para a conta), error.
    `free_tier`: True se o provedor respondeu com a cota do plano gratuito."""

    def __init__(self, message: str, kind: str = "error", free_tier: bool = False):
        super().__init__(message)
        self.kind, self.free_tier = kind, free_tier


@dataclass
class ModelInfo:
    id: str
    label: str
    kind: str = "text"   # text | image (gera imagens)


@dataclass
class GenerationResult:
    text: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    raw_meta: dict = field(default_factory=dict)


@dataclass
class ImageResult:
    data: bytes
    model: str
    tokens_in: int = 0


def mime_of(data: bytes) -> str:
    return "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg"


class LLMProvider(Protocol):
    name: str

    async def list_models(self) -> list[ModelInfo]:
        """Modelos de texto disponíveis para a chave. Também serve de teste de conexão (não gasta tokens)."""
        ...

    async def generate(self, *, model: str, system: str, prompt: str, max_output_tokens: int, temperature: float,
                       images: list[bytes] | None = None, schema: dict | None = None) -> GenerationResult:
        """`images`: JPEG ou PNG para o modelo ver; `schema`: JSON Schema da resposta."""
        ...

    async def generate_image(self, *, model: str, prompt: str, images: list[bytes], aspect_ratio: str | None, image_size: str) -> ImageResult:
        ...
