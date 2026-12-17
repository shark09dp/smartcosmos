# backend/src/api

## Propósito
Rotas FastAPI, todas sob `/api/v1` (exceto `/health/ready` na raiz, usado pelo healthcheck do Docker).

## Arquivos
| Arquivo | Rotas |
|---|---|
| `auth_routes.py` | `POST /auth/register`, `/auth/login`, `/auth/refresh` (cookie httpOnly, rotação, reuso derruba a família), `/auth/logout` |
| `me_routes.py` | `GET /me`, `GET /me/usage` |
| `equipment_routes.py` | `/equipment` e `/rigs` (CRUD do próprio usuário; de outro = 404), `GET /camera-catalog`, `POST /calculators/exposure` |
| `admin_routes.py` | `/admin/users`, `/admin/plans`, `/admin/audit` (só superadmin) |
| `admin_ai_routes.py` | `/admin/ai` (visão geral), `PUT /admin/ai/providers/{p}`, `POST .../test`, `PUT /admin/ai/general`, `/admin/ai/routing`, `/admin/ai/usage` |
| `system_routes.py` | `/health`, `/health/ready`, `/meta`, `/meta/licenses`, `/admin/system`, `/admin/system/ping-queues`, `/admin/system/tasks/{id}` |
