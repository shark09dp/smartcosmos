# backend/src/services

## Propósito
Regras de negócio usadas pelas rotas e pelos workers.

## Arquivos
| Arquivo | Responsabilidade |
|---|---|
| `quota_service.py` | **única porta** das cotas: `reserve` (trava `FOR UPDATE`, confere limite do plano), `commit`, `release`, `expire_reservations`, `usage_summary` |
| `equipment_calc.py` | funções puras: NPF simples e completa, regra dos 500, FOV, escala de pixel, `exposure_report` |
| `camera_catalog_seed.py` | 40 câmeras (sensor, pixel), carga idempotente por modelo |
| `audit.py` | `record(db, actor, action, target, details)`: chamar antes do commit; nunca passar segredo |
| `ai/` | IA (ver README da pasta) |
