"""Adaptador Google Gemini (SDK google-genai). No plano gratuito o Google pode usar os dados para treino e revisão humana:
por isso o prompt nunca leva GPS nem número de série. Fotos só vão nas tarefas visuais (docs/DECISOES.md D-012).

Os modelos atuais "pensam" antes de responder, e os tokens do raciocínio saem do mesmo limite da resposta. Por isso o
limite pedido ganha uma folga (`THINKING_ALLOWANCE`): sem ela, o texto chegava cortado ou vazio."""
import asyncio
import base64

from google import genai
from google.genai import errors, types

from .base import AIProviderError, GenerationResult, ImageResult, ModelInfo, mime_of

THINKING_ALLOWANCE = 4096
TIMEOUT_MS = 90_000
IMAGE_TIMEOUT_S = 180
IMAGE_WORDS = ("image", "banana")
# Modelos que aceitam generateContent mas não servem para escrever texto (imagem, voz, música, agentes, robótica).
NOT_TEXT = ("image", "banana", "tts", "lyria", "omni", "transcribe", "antigravity", "deep-research", "computer-use", "robotics", "veo", "live", "audio")


def is_text_model(model_id: str) -> bool:
    return not any(word in model_id for word in NOT_TEXT)


def _translate(exc) -> AIProviderError:
    """Erro da API em mensagem segura (o texto original não é repassado) e no tipo que o painel mostra."""
    raw = str(getattr(exc, "details", "") or "") + str(getattr(exc, "body", "") or "") + str(exc)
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
                elif model_id and any(word in model_id for word in IMAGE_WORDS) and "live" not in model_id:
                    out.append(ModelInfo(id=model_id, label=m.display_name or model_id, kind="image"))
            return sorted(out, key=lambda x: x.id)
        except errors.APIError as exc:
            raise _translate(exc) from exc
        except Exception as exc:  # rede, DNS, timeout
            raise AIProviderError("Não foi possível falar com o Gemini (rede ou serviço indisponível).") from exc

    async def generate(self, *, model: str, system: str, prompt: str, max_output_tokens: int, temperature: float,
                       images: list[bytes] | None = None, schema: dict | None = None) -> GenerationResult:
        contents = [*(types.Part.from_bytes(data=b, mime_type=mime_of(b)) for b in images), prompt] if images else prompt
        extra = {"response_mime_type": "application/json", "response_json_schema": schema} if schema else {}
        try:
            resp = await self._client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system, max_output_tokens=max_output_tokens + THINKING_ALLOWANCE, temperature=temperature, **extra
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

    async def generate_image(self, *, model: str, prompt: str, images: list[bytes], aspect_ratio: str | None, image_size: str) -> ImageResult:
        """Imagem nova ou editada (API `interactions`). Sem proporção, o modelo segue a da primeira imagem enviada."""
        content = [{"type": "text", "text": prompt}]
        content += [{"type": "image", "data": base64.b64encode(b).decode(), "mime_type": mime_of(b)} for b in images]
        fmt = {"type": "image", "mime_type": "image/jpeg", "image_size": image_size, **({"aspect_ratio": aspect_ratio} if aspect_ratio else {})}
        try:
            # O limite é nosso: o SDK repete sozinho em 429 e 503 e pode demorar minutos para desistir.
            resp = await asyncio.wait_for(self._client.aio.interactions.create(model=model, input=content, response_format=fmt), IMAGE_TIMEOUT_S)
        except TimeoutError as exc:
            raise AIProviderError("O modelo de imagem não respondeu a tempo.", "busy") from exc
        except Exception as exc:
            code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
            if isinstance(code, int):
                exc.code = code
                raise _translate(exc) from exc
            raise AIProviderError("Não foi possível falar com o modelo de imagem.", "busy") from exc
        image = getattr(resp, "output_image", None)
        data = getattr(image, "data", None)
        if not data:
            raise AIProviderError("O modelo não devolveu imagem (o pedido pode ter sido recusado pelo filtro do Google).")
        return ImageResult(data=base64.b64decode(data) if isinstance(data, str) else data, model=model,
                           tokens_in=int(getattr(getattr(resp, "usage", None), "total_input_tokens", 0) or 0))
