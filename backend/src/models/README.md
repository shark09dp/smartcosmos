# backend/src/models

## Propósito
Tabelas SQLAlchemy 2 (tipadas, `Mapped[...]`). Mudou aqui? Gere migration (`alembic revision --autogenerate`) e confira `alembic check`.

## Arquivos
| Arquivo | Tabelas |
|---|---|
| `base.py` | `Base`, mixins de `id` UUID e datas |
| `user.py` | `users` (18+ confirmado, aceite de termos, `is_superadmin`, plano), `refresh_tokens` (hash, família, revogação) |
| `plan.py` | `plans` (limites; `NULL` = ilimitado), `usage_counters` (uso por recurso e período; `total` para armazenamento), `quota_reservations` |
| `equipment.py` | `equipment_profiles` (tipo + specs JSONB validados por `schemas/equipment.py`), `equipment_rigs` (kit: câmera + ótica + montagem + filtro), `equipment_catalog` (global; único por tipo + marca + modelo) |
| `sky.py` | `locations` (do usuário), `geo_places` (GeoNames), `astro_events` (eventos do ano, `code` único), `imaging_sessions` (sessão planejada e foto do plano) |
| `processing.py` | `astro_frames` (arquivo enviado a uma sessão: tipo light/dark/flat/bias, caminho relativo no volume, sha256 único por sessão, EXIF, métricas do worker, decisão da pessoa) e `processing_jobs` (empilhamento, prévia e versão final do tratamento, Copiloto: parâmetros, resultado, reservas de cota a confirmar, `source_job_id`) |
| `ai.py` | `ai_providers` (chave cifrada, teto mensal, último teste), `ai_task_routing`, `ai_usage_log`, `app_settings`, `audit_log` |
