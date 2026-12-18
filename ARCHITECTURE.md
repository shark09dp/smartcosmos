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
                           ├──► worker-heavy  (1 tarefa por vez, 6 GB, processo novo por tarefa: empilhamento e versão final)
                           ├──► worker-ai     (concorrência 8: chamadas ao Gemini/Claude)
                           └──◄ beat          (agenda limpezas: reservas de cota vencidas, temporários)
              volume cosmos_storage: arquivos do usuário (backend e workers)
              pasta ./models (só leitura, fora do Git): modelos do GraXpert para os workers light/heavy
```

- **Duas imagens do backend:** `Dockerfile` (leve: API, beat e worker de IA) e `Dockerfile.worker` (científica: workers light e heavy, com astropy, rawpy, sep, astroalign, scipy, scikit-image, OpenCV e onnxruntime; com `LICENSE_MODE=personal`, também o bm3d). A API não carrega nenhuma biblioteca de imagem.

- A API **nunca** processa imagem: cria o job, reserva a cota e devolve na hora; o worker faz o trabalho e confirma ou libera a cota.
- Ao subir, a API roda `alembic upgrade head` e a carga idempotente (catálogo de equipamentos).

## Backend (`backend/src`)
| Pasta | Papel |
|---|---|
| `core/` | configuração, banco, segurança (JWT, bcrypt), criptografia de campos, `LICENSE_MODE`, dependências de auth |
| `models/` | tabelas SQLAlchemy |
| `schemas/` | entrada e saída Pydantic (`extra="forbid"`) |
| `services/` | regras: cotas, calculadoras, auditoria, catálogo, roteador de IA, astronomia, tempo, cidades, planejador |
| `api/` | rotas FastAPI sob `/api/v1` |
| `workers/` | app Celery, filas, tarefas e agenda |
| `cli.py` | `seed`, `create-admin`, `events <anos>` e `geonames` |

### Tabelas (Fase 1)
- **Usuários e sessão:** `users`, `refresh_tokens`.
- **Planos e cotas:** `plans` (free, pro, personal), `usage_counters` (uso por período) e `quota_reservations` (reservas em andamento).
- **Equipamentos:** `equipment_profiles` (câmera, ótica, montagem, filtro, ocular, acessório; specs em JSONB validado por tipo), `equipment_rigs` (kit) e `equipment_catalog` (catálogo global de todos os tipos e smart telescopes, carregado de `services/catalog/`).
- **IA:** `ai_providers` (chave criptografada), `ai_task_routing`, `ai_usage_log` e `app_settings`.
- **Auditoria:** `audit_log`.

### Tabelas (Fase 2)
- **Céu:** `locations` (locais do usuário, com fuso e Bortle), `geo_places` (cidades GeoNames, carregadas pelo worker), `astro_events` (eventos por ano, chave estável `code`) e `imaging_sessions` (sessão planejada: local, kit, alvo, checklist e foto do plano em JSONB).

### Tabelas (Fases 3 e 4)
- **Frames:** `astro_frames` (arquivo enviado a uma sessão; tipo, caminho relativo no volume, sha256 único por sessão, EXIF, métricas e decisão da pessoa).
- **Processamento:** `processing_jobs` (empilhamento, prévia e versão final do tratamento, Copiloto; parâmetros, resultado, reservas de cota e o job de origem).

### Tabelas (melhorias de 2026-12-18)
- **Céu:** `custom_targets` (alvos por RA/Dec do usuário, chave `custom:<id>`), `event_alerts` (lembrete por evento, antecedência e quando foi avisado) e `notifications` (avisos do sino).
- **Ajuda:** `help_guide_views` (só o id do guia e a origem: F1, página, pergunta).

Os tutoriais ficam no frontend (`content/tutorials`), versionados com o código.

### Processamento (Fases 3 e 4)
```
upload cru (streaming) ─► volume ─► analyze_frame (light): EXIF, estrelas/HFR/excentricidade/fundo, previews
                                         │
             diagnóstico determinístico (API, services/frames/diagnosis.py): nota, avisos, sugestão
                                         │
POST /stack ─► run_stack (heavy): masters (+flat-darks) ─► calibração no Bayer por noite ─► pixels quentes ─► debayer MHC
               ─► alinhamento ─► integração com rejeição (ou drizzle 2x) ─► stack.fits + before.jpg ─► análise da imagem
               (analysis.py) ─► plate solving com dica (astrometry.py, Gaia via VizieR) ─► astrometry.json
GET /advice ─► treatment_advisor (API, determinístico): problemas + parâmetros recomendados ─► "Aplicar" na tela
POST /advice/ai ─► run_copilot (ai): explica, não decide
POST /process ─► run_process (prévia na light, final na heavy): gradiente ─► cor (estrelas ou fotométrica) ─► deconvolução
               ─► stretch ─► ruído ─► redução de estrelas ─► HDR ─► contraste local ─► contraste/saturação ─► SCNR ─► exportação
POST /copilot ─► run_copilot (ai): só os fatos (services/copilot.py) ─► texto marcado como IA
```
- **Upload:** corpo cru (sem multipart), gravado em blocos de 1 MB; cota reservada pelo `Content-Length` e confirmada pelo tamanho real; arquivo repetido na sessão (mesmo sha256) não duplica. O envio em partes (`/uploads`, 8 MB por parte) retoma do ponto onde parou por até 24 h.
- **Retenção:** beat diário (`apply_raw_retention`) apaga o original dos frames mais velhos que `retention_days_raw` em sessões já empilhadas; o frame vira `archived` e um aviso vai para o sino.
- **Imagens no navegador:** links assinados `/files/<token>` (JWT curto, só o dono), porque `<img>` não manda o token.
- **Progresso e cancelamento:** no Redis (`job:<id>`); a tela atualiza a cada 3 s enquanto há algo rodando.
- **Cotas:** armazenamento (frames e saídas), `full_stacks` por empilhamento, `max_lights_per_stack` (usa os de melhor nota), `max_export_px` na versão final e `ai_reports` no Copiloto.
- **Uso não comercial:** GraXpert (modelos em `models/graxpert/<bge|denoise>/<versão>/model.onnx`) e bm3d só com `LICENSE_MODE=personal`; sem eles, método estatístico e wavelet.

### Céu e planejamento (Fase 2)
- `services/astro/` calcula tudo com **Skyfield + JPL DE421** (1900–2053), sem serviço externo:
  - perfil da noite (crepúsculos, Lua, janela sem Lua, alvo e núcleo da Via Láctea);
  - ranking de alvos;
  - eventos do ano (fases, estações, oposições, elongações, conjunções, eclipses e chuvas de meteoros);
  - circunstâncias locais de cada evento.
- **Eventos:** são gerados pelo worker `light` (`generate_events`) e guardados em `astro_events`. Se o ano pedido ainda não existe, a API enfileira a geração e responde `generating: true`, e a tela consulta de novo. Ao subir, o worker roda `ensure_reference_data` (ano atual e o seguinte, mais as cidades); o beat repete todo dia 1.
- **Previsão do tempo:** MET Norway, com cache no Redis até o `Expires` da resposta.
- **Lembretes e eclipses:** o beat roda `send_event_alerts` a cada 15 min (avisos no sino); `events.solar_eclipse_path` calcula a faixa de totalidade/anel na hora em que o mapa é aberto.
- **Planejador:** `services/planner.py` sugere modo, exposição (NPF no tripé fixo), ISO, nº de lights, calibração e checklist a partir do perfil da noite e do kit.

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
| `modules/` | manifestos dos módulos (menu + ajuda): `core`, `ceu`, `processar`, `admin` |
| `features/` | telas por domínio (equipamentos, céu/planejador, processamento, admin de IA) |
| `content/` | tutoriais (texto versionado, imprimíveis) |
| `providers/` | tema/modo vermelho e sessão |
| `services/` | `http.ts` (renovação automática do token) e tipos da API |

## Esteira
- Git: `develop` → PR → `main` (ver CLAUDE.md, seção 5).
- CI com 3 jobs:
  - backend: migrations, `alembic check`, seed duas vezes, pytest e license gate nos dois modos;
  - frontend: tipos, lint, ajuda, licenças e build;
  - docker: build das imagens.
