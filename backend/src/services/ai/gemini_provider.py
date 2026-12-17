"""Adaptador Google Gemini (SDK google-genai). No plano gratuito o Google pode usar os dados para treino e revisão humana:
por isso o prompt nunca leva GPS, número de série nem a foto (docs/DECISOES.md D-006)."""
from google import genai
from google.genai import errors, types

from .base import AIProviderError, GenerationResult, ModelInfo


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str):
        self._client = genai.Client(api_key=api_key)

    async def list_models(self) -> list[ModelInfo]:
        try:
            pager = await self._client.aio.models.list()
            out: list[ModelInfo] = []
            async for m in pager:
                actions = getattr(m, "supported_actions", None) or []
                if "generateContent" not in actions:
                    continue
                model_id = (m.name or "").removeprefix("models/")
                if model_id:
                    out.append(ModelInfo(id=model_id, label=m.display_name or model_id))
            return sorted(out, key=lambda x: x.id)
        except errors.APIError as exc:
            raise AIProviderError(f"Gemini recusou a chave ou a requisição ({exc.code}).") from exc
        except Exception as exc:  # rede, DNS, timeout
            raise AIProviderError("Não foi possível falar com o Gemini (rede ou serviço indisponível).") from exc

    async def generate(self, *, model: str, system: str, prompt: str, max_output_tokens: int, temperature: float) -> GenerationResult:
        try:
            resp = await self._client.aio.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system, max_output_tokens=max_output_tokens, temperature=temperature
                ),
            )
        except errors.APIError as exc:
            raise AIProviderError(f"Gemini recusou a requisição ({exc.code}).") from exc
        except Exception as exc:
            raise AIProviderError("Não foi possível falar com o Gemini.") from exc
        usage = resp.usage_metadata
        return GenerationResult(
            text=resp.text or "",
            model=model,
            tokens_in=int(getattr(usage, "prompt_token_count", 0) or 0),
            tokens_out=int(getattr(usage, "candidates_token_count", 0) or 0),
        )
