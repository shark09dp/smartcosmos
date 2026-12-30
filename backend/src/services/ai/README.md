# backend/src/services/ai

## Propósito
Acesso aos provedores de IA com **uma chave do sistema por provedor** (decisão D-002), configurada pelo admin.

## Arquivos
| Arquivo | Responsabilidade |
|---|---|
| `base.py` | interface `AIProvider` (`list_models`, `generate`), `AIResult` (texto, tokens), erros |
| `gemini_provider.py` | Google Gemini via `google-genai` (async) |
| `recommend.py` | testa os modelos preferidos com uma chamada mínima (`probe`) e preenche o roteamento (`apply`): a reserva precisa ter respondido; o preferido pode estar só ocupado no momento |
| `anthropic_provider.py` | Claude via `anthropic` (async) |
| `router.py` | `build_provider` (decifra a chave), `provider_blocker` (sem chave, desativado, Gemini grátis em modo comercial), `month_cost`/`estimate_cost` (preços em `app_settings.ai_prices`), `generate_for_task` (roteamento por tarefa → teto mensal → chamada → reserva → `ai_usage_log`; aceita imagens e esquema JSON), `generate_image_for_task` (preço por imagem, `IMAGE_PRICES`) e `image_blocker` (por que a geração de imagem não está disponível) |

## Regras
- Sobrecarga passageira (`AIUnavailable.busy`): o worker espera e tenta de novo até 2 vezes; as rotas da API não esperam.
- Nenhuma rota chama um provedor direto: sempre `generate_for_task`.
- A IA só reescreve fatos calculados; a UI marca o texto como gerado por IA.
- Testes trocam `build_provider` por um provedor falso (`tests/test_admin_ai.py`): nada sai para a internet no CI.
