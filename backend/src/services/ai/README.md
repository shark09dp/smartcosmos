# backend/src/services/ai

## Propósito
Acesso aos provedores de IA com **uma chave do sistema por provedor** (decisão D-002), configurada pelo admin.

## Arquivos
| Arquivo | Responsabilidade |
|---|---|
| `base.py` | interface `AIProvider` (`list_models`, `generate`), `AIResult` (texto, tokens), erros |
| `gemini_provider.py` | Google Gemini via `google-genai` (async) |
| `anthropic_provider.py` | Claude via `anthropic` (async) |
| `router.py` | `build_provider` (decifra a chave), `provider_blocker` (sem chave, desativado, Gemini grátis em modo comercial), `month_cost`/`estimate_cost` (preços em `app_settings.ai_prices`), `generate_for_task` (roteamento por tarefa → teto mensal → chamada → reserva → `ai_usage_log`) |

## Regras
- Nenhuma rota chama um provedor direto: sempre `generate_for_task`.
- A IA só reescreve fatos calculados; a UI marca o texto como gerado por IA.
- Testes trocam `build_provider` por um provedor falso (`tests/test_admin_ai.py`): nada sai para a internet no CI.
