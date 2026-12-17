# backend/src/workers

## Propósito
Celery: tudo que é lento ou pesado sai da API e vem para cá.

## Filas
| Fila | Container | Uso |
|---|---|---|
| `light` | `worker-light` (concorrência 4) | diagnóstico de frames, previews (Fase 3) |
| `heavy` | `worker-heavy` (1 por vez, 6 GB, processo novo a cada tarefa) | empilhamento e tratamento (Fase 4) |
| `ai` | `worker-ai` (concorrência 8) | chamadas a Gemini/Claude |

## Arquivos
| Arquivo | Responsabilidade |
|---|---|
| `celery_app.py` | app, filas, rotas por nome de tarefa, `acks_late`, agenda do beat (`expire_quota_reservations` de hora em hora; `ensure_reference_data` todo dia 1 às 03:20) e gancho `worker_ready` do worker `light` |
| `tasks.py` | `ping_light/heavy/ai` (teste das filas no Admin › Sistema), `expire_quota_reservations`, `generate_events(year)`, `load_geonames`, `ensure_reference_data` (ano atual e seguinte + cidades, só o que falta) |
