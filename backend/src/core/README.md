# backend/src/core

## Propósito
Infraestrutura compartilhada pela API, pelos workers e pela CLI.

## Arquivos
| Arquivo | Responsabilidade |
|---|---|
| `config.py` | `Settings` (pydantic-settings, lê `.env`): banco, Redis, JWT, `FIELD_ENCRYPTION_KEYS`, `LICENSE_MODE`, CORS, `production_problems` (recusa subir em produção com segredo fraco) |
| `database.py` | engine async, `SessionLocal`, `get_db` |
| `security.py` | bcrypt, token de acesso JWT (`sub`, `sa`, `typ=access`), token de renovação opaco (`new_refresh_token`, `hash_token` sha256) |
| `crypto.py` | Fernet (MultiFernet: a primeira chave cifra, todas decifram) para segredos em banco; `last4`, `is_configured` |
| `license_mode.py` | `NONCOMMERCIAL_COMPONENTS` e `require_noncommercial(nome)`: lança erro em modo `commercial` |
| `auth.py` | dependências `CurrentUser`, `SuperAdmin`, `DB` |

## Armadilhas
- Trocar `FIELD_ENCRYPTION_KEYS` sem manter a antiga na lista torna ilegíveis as chaves de IA gravadas.
