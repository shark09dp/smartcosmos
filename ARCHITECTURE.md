# Arquitetura do SmartCosmos

Ponto de partida para entender o código. As regras ficam em [CLAUDE.md](CLAUDE.md) e os detalhes no README de cada pasta.

## Serviços (docker-compose.yml)

```
navegador ──► frontend (Next.js, :3030)
                 │  fetch com Bearer (token em memória) + cookie httpOnly de renovação
                 ▼
              backend (FastAPI, :8030) ──► db (Postgres 16, :5433)
                 │ envia tarefas                 ▲
                 ▼                               │
              redis (:6380) ──► worker-light  (concorrência 4: diagnósticos, previews)
                           ├──► worker-heavy  (1 tarefa por vez, 6 GB, processo novo por tarefa: empilhamento)
                           ├──► worker-ai     (concorrência 8: chamadas ao Gemini/Claude)
                           └──◄ beat          (agenda limpezas: reservas de cota vencidas, temporários)
              volume cosmos_storage: arquivos do usuário (backend e workers)
```

- A API **nunca** processa imagem: cria o job, reserva a cota e devolve na hora; o worker faz o trabalho e confirma ou libera a cota.
- Ao subir, a API roda `alembic upgrade head` e a carga idempotente (catálogo de câmeras).

## Backend (`backend/src`)
| Pasta | Papel |
|---|---|
| `core/` | configuração, banco, segurança (JWT, bcrypt), criptografia de campos, `LICENSE_MODE`, dependências de auth |
| `models/` | tabelas SQLAlchemy |
| `schemas/` | entrada e saída Pydantic (`extra="forbid"`) |
| `services/` | regras: cotas, calculadoras, auditoria, catálogo, roteador de IA |
| `api/` | rotas FastAPI sob `/api/v1` |
| `workers/` | app Celery, filas, tarefas e agenda |
| `cli.py` | `seed` e `create-admin` |

### Tabelas (Fase 1)
- **Usuários e sessão:** `users`, `refresh_tokens`.
- **Planos e cotas:** `plans` (free, pro, personal), `usage_counters` (uso por período) e `quota_reservations` (reservas em andamento).
- **Equipamentos:** `equipment_profiles` (câmera, ótica, montagem, filtro; specs em JSONB validado por tipo), `equipment_rigs` (kit) e `camera_catalog` (40 câmeras).
- **IA:** `ai_providers` (chave criptografada), `ai_task_routing`, `ai_usage_log` e `app_settings`.
- **Auditoria:** `audit_log`.

Próximas fases: `imaging_sessions`, `astro_frames`, `processing_jobs`, `astro_events`, `tutorials` e `locations`.

### Autenticação
- Token de acesso JWT (15 min) que o front guarda só em memória.
- Token de renovação opaco num cookie httpOnly (`path=/api/v1/auth`), girado a cada uso. Quem reutiliza um token antigo derruba todas as sessões da pessoa.
- Cadastro exige 18+ e aceite dos termos.
- `is_superadmin` libera `/admin/*`.

### Cotas
`QuotaService.reserve(user, recurso, quantidade)` trava a linha do contador (`FOR UPDATE`), confere o limite do plano (`NULL` = ilimitado) e cria a reserva. Depois vem `commit` (soma ao uso) ou `release`. As reservas vencidas são liberadas pelo beat a cada hora.

### IA
`services/ai/router.generate_for_task(task, prompt)` segue estes passos:
1. Confere a chave geral `ai_enabled`.
2. Escolhe o provedor e o modelo pela tabela de roteamento.
3. Confere o bloqueio (sem chave, desativado ou Gemini grátis em modo comercial) e o teto mensal.
4. Chama o adaptador (`gemini_provider`, `anthropic_provider`).
5. Se der erro, cai para o provedor de reserva.
6. Grava o uso e o custo estimado.

## Frontend (`frontend/src`)
| Pasta | Papel |
|---|---|
| `app/` | rotas: públicas (`login`, `cadastro`, `termos`, `creditos`) e `(app)/` com o shell autenticado |
| `components/ui` | design system (botões, campos, cartões, gavetas, avisos, toasts, confirmação) |
| `components/shell` | layout: menu lateral, paleta ⌘K, guarda do admin |
| `components/help` + `help/` | ajuda contextual (F1), registro de guias, busca |
| `modules/` | manifestos dos módulos (menu + ajuda): `core`, `admin` |
| `features/` | telas por domínio (equipamentos, admin de IA) |
| `providers/` | tema/modo vermelho e sessão |
| `services/` | `http.ts` (renovação automática do token) e tipos da API |

## Esteira
- Git: `develop` → PR → `main` (ver CLAUDE.md, seção 5).
- CI com 3 jobs:
  - backend: migrations, `alembic check`, seed duas vezes, pytest e license gate nos dois modos;
  - frontend: tipos, lint, ajuda, licenças e build;
  - docker: build das imagens.
