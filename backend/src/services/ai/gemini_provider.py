"""Adaptador Google Gemini (SDK google-genai). No plano gratuito o Google pode usar os dados para treino e revisão humana:
por isso o prompt nunca leva GPS, número de série nem a foto (docs/DECISOES.md D-006).

Os modelos atuais "pensam" antes de responder, e os tokens do raciocínio saem do mesmo limite da resposta. Por isso o
limite pedido ganha uma folga (`THINKING_ALLOWANCE`): sem ela, o texto chegava cortado ou vazio."""
from google import genai
from google.genai import errors, types

from .base import AIProviderError, GenerationResult, ModelInfo

THINKING_ALLOWANCE = 4096
TIMEOUT_MS = 90_000
# Modelos que aceitam generateContent mas não servem para escrever texto (imagem, voz, música, agentes, robótica).
NOT_TEXT = ("image", "banana", "tts", "lyria", "omni", "transcribe", "antigravity", "deep-research", "computer-use", "robotics", "veo", "live", "audio")


def is_text_model(model_id: str) -> bool:
    return not any(word in model_id for word in NOT_TEXT)


def _translate(exc: errors.APIError) -> AIProviderError:
    """Erro da API em mensagem segura (o texto original não é repassado) e no tipo que o painel mostra."""
    raw = str(getattr(exc, "details", "") or "") + str(exc)
    free = "FreeTier" in raw
    if exc.code == 429:
        return AIProviderError("Gemini: cota esgotada ou modelo sem cota " + ("no plano gratuito" if free else "nesta conta") + " (429).", "no_quota", free)
    if exc.code in (500, 502, 503, 504):
        return AIProviderError(f"Gemini sobrecarregado no momento ({exc.code}).", "busy")
    if exc.code == 404:
        return AIProviderError("Modelo do Gemini indisponível para esta conta (404).", "blocked")
    return AIProviderError(f"Gemini recusou a chave ou a requisição ({exc.code}).")


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, timeout_ms: int = TIMEOUT_MS):
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=timeout_ms))

    async def list_models(self) -> list[ModelInfo]:
        try:
            pager = await self._client.aio.models.list()
            out: list[ModelInfo] = []
            async for m in pager:
                actions = getattr(m, "supported_actions", None) or []
                model_id = (m.name or "").removeprefix("models/")
                if "generateContent" in actions and model_id and is_text_model(model_id):
                    out.append(ModelInfo(id=model_id, label=m.display_name or model_id))
            return sorted(out, key=lambda x: x.id)
        except errors.APIError as exc:
            raise _translate(exc) from exc
        except Exception as exc:  # rede, DNS, timeout
            raise AIProviderError("Não foi possível falar com o Gemini (rede ou serviço indisponível).") from exc

    async def generate(self, *, model: str, system: str, prompt: str, max_output_tokens: int, temperature: float) -> GenerationResult:
        try:
            resp = await self._client.aio.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system, max_output_tokens=max_output_tokens + THINKING_ALLOWANCE, temperature=temperature
                ),
            )
        except errors.APIError as exc:
            raise _translate(exc) from exc
        except Exception as exc:
            raise AIProviderError("O Gemini não respondeu a tempo.", "busy") from exc
        text = (resp.text or "").strip()
        if not text:
            raise AIProviderError("O Gemini devolveu uma resposta vazia.")
        usage = resp.usage_metadata
        # O raciocínio é cobrado como saída.
        t_out = int(getattr(usage, "candidates_token_count", 0) or 0) + int(getattr(usage, "thoughts_token_count", 0) or 0)
        return GenerationResult(text=text, model=model, tokens_in=int(getattr(usage, "prompt_token_count", 0) or 0), tokens_out=t_out)
