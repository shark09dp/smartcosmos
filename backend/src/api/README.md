# backend/src/api

## Propósito
Rotas FastAPI, todas sob `/api/v1` (exceto `/health/ready` na raiz, usado pelo healthcheck do Docker).

## Arquivos
| Arquivo | Rotas |
|---|---|
| `auth_routes.py` | `POST /auth/register`, `/auth/login`, `/auth/refresh` (cookie httpOnly, rotação, reuso derruba a família), `/auth/logout` |
| `me_routes.py` | `GET /me`, `GET /me/usage` |
| `equipment_routes.py` | `/equipment` e `/rigs` (CRUD do próprio usuário; de outro = 404), `GET /equipment-catalog?kind=&q=`, `POST /smart-telescopes` (smart telescope do catálogo vira câmera + ótica + montagem + kit), `POST /calculators/exposure` |
| `admin_routes.py` | `/admin/users`, `/admin/plans`, `/admin/audit` (só superadmin) |
| `admin_ai_routes.py` | `/admin/ai` (visão geral), `PUT /admin/ai/providers/{p}`, `POST .../test`, `PUT /admin/ai/general`, `/admin/ai/routing`, `/admin/ai/usage` |
| `system_routes.py` | `/health`, `/health/ready`, `/meta`, `/meta/licenses`, `/admin/system`, `/admin/system/ping-queues`, `/admin/system/tasks/{id}`, `/admin/system/reference` (+ recarregar cidades e recalcular ano) |
| `processing_routes.py` | Fases 3 e 4: `GET /processing/options`, `GET /processing/sessions`, `/sessions/{id}/frames` (lista; `POST` com o arquivo cru no corpo, `?filename=&frame_type=`), `PATCH/DELETE /frames/{id}`, `POST /frames/{id}/reanalyze`, `POST /sessions/{id}/frames/bulk`, `GET /sessions/{id}/diagnosis`, `GET /files/{token}` (link assinado, sem cabeçalho de auth), `/sessions/{id}/jobs`, `GET/DELETE /jobs/{id}`, `POST /sessions/{id}/stack`, `POST /jobs/{id}/process`, `POST /sessions/{id}/copilot`, `POST /jobs/{id}/cancel`; envio em partes `POST /sessions/{id}/uploads`, `GET/PUT/DELETE /uploads/{id}`; tratamento inteligente `GET /jobs/{id}/advice`, `POST /jobs/{id}/analyze`, `POST /jobs/{id}/advice/ai`; Copiloto da noite `GET/POST /sessions/{id}/night-copilot` |
| `visual_routes.py` | `GET /creative/options`, `POST /jobs/{id}/review` (avaliação visual), `POST /jobs/{id}/creative` (cartão, pôster ou limpeza da paisagem) |
| `sky_routes.py` | `/locations` (CRUD, máx. 50), `/geo/search`, `/geo/nearest`, `/geo/status`, `/targets`, `POST /planner/night`, `GET /planner/targets`, `/weather`, `/events` (+ `/upcoming`, `/{id}`, `/{id}/local`), `/sessions` (CRUD, `/recalculate`, `/night`, `/field-sheet.pdf`; sem `location_id` = sessão só para processar; apagar limpa fotos, resultados e cota), `/custom-targets` (CRUD; chave `custom:<id>`), `GET /events/{id}/path` (faixa do eclipse solar) |
| `notification_routes.py` | `GET /event-alerts`, `PUT/DELETE /events/{id}/alert`, `GET /notifications`, `POST /notifications/read-all`, `POST /notifications/{id}/read`, `DELETE /notifications/{id}` |
| `help_routes.py` | `POST /help/views` (só o id do guia), `POST /help/ask` (Pergunte ao manual, cota `ai_reports`), `GET /admin/help-stats` (superadmin) |
