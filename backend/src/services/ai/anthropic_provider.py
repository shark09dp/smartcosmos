"""Adaptador Anthropic Claude (SDK anthropic). Commercial Terms D.3: a interface avisa que fatos gerados por IA precisam
ser conferidos (aviso no Copiloto, Fase 4)."""
import base64
import json

import anthropic

from .base import AIProviderError, GenerationResult, ImageResult, ModelInfo, mime_of


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str):
        self._client = anthropic.AsyncAnthropic(api_key=api_key, max_retries=2, timeout=60)

    async def list_models(self) -> list[ModelInfo]:
        try:
            out: list[ModelInfo] = []
            async for m in self._client.models.list(limit=100):
                out.append(ModelInfo(id=m.id, label=getattr(m, "display_name", None) or m.id))
            return sorted(out, key=lambda x: x.id)
        except anthropic.APIStatusError as exc:
            raise AIProviderError(f"Anthropic recusou a chave ou a requisição ({exc.status_code}).") from exc
        except anthropic.APIError as exc:
            raise AIProviderError("Não foi possível falar com a Anthropic (rede ou serviço indisponível).") from exc

    async def generate(self, *, model: str, system: str, prompt: str, max_output_tokens: int, temperature: float,
                       images: list[bytes] | None = None, schema: dict | None = None) -> GenerationResult:
        if schema:
            prompt += "\n\nResponda só com um JSON válido neste esquema, sem texto em volta:\n" + json.dumps(schema, ensure_ascii=False)
        content = prompt if not images else [
            *({"type": "image", "source": {"type": "base64", "media_type": mime_of(b), "data": base64.b64encode(b).decode()}} for b in images),
            {"type": "text", "text": prompt}]
        try:
            resp = await self._client.messages.create(
                model=model,
                system=system,
                max_tokens=max_output_tokens,
                temperature=temperature,
                messages=[{"role": "user", "content": content}],
            )
        except anthropic.APIStatusError as exc:
            raise AIProviderError(f"Anthropic recusou a requisição ({exc.status_code}).") from exc
        except anthropic.APIError as exc:
            raise AIProviderError("Não foi possível falar com a Anthropic.") from exc
        text = "".join(block.text for block in resp.content if getattr(block, "type", "") == "text")
        return GenerationResult(text=text, model=model, tokens_in=resp.usage.input_tokens, tokens_out=resp.usage.output_tokens)

    async def generate_image(self, *, model: str, prompt: str, images: list[bytes], aspect_ratio: str | None, image_size: str) -> ImageResult:
        raise AIProviderError("O Claude não gera imagens: use um modelo de imagem do Gemini nesta tarefa.", "blocked")
