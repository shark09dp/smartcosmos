# backend/src/workers

## Propósito
Celery: tudo que é lento ou pesado sai da API e vem para cá.

## Filas
| Fila | Container | Uso |
|---|---|---|
| `light` | `worker-light` (concorrência 4, imagem científica) | análise de frames (EXIF, métricas, previews), prévia do tratamento |
| `heavy` | `worker-heavy` (1 por vez, 6 GB, processo novo a cada tarefa, imagem científica) | empilhamento e versão final do tratamento |
| `ai` | `worker-ai` (concorrência 8, imagem leve) | chamadas a Gemini/Claude (Copiloto, avaliação visual e modo criativo) |

## Arquivos
| Arquivo | Responsabilidade |
|---|---|
| `celery_app.py` | app, filas, rotas por nome de tarefa, `acks_late`, agenda do beat (`expire_quota_reservations` de hora em hora; `ensure_reference_data` todo dia 1 às 03:20) e gancho `worker_ready` do worker `light` |
| `tasks.py` | `ping_light/heavy/ai` (teste das filas no Admin › Sistema), `expire_quota_reservations`, `generate_events(year)`, `load_geonames`, `ensure_reference_data` (ano atual e seguinte + cidades, só o que falta) |
| `visual_tasks.py` | `run_photo_review` e `run_creative` (ai): avaliação visual e modo criativo (D-012), com nova tentativa se o provedor estiver sobrecarregado |
| `processing_tasks.py` | Fases 3 e 4: `analyze_frame` (light), `run_stack` (heavy), `run_process` (light para prévia, heavy para a versão final), `run_copilot` (ai), `clean_tmp` (beat, de hora em hora). Bibliotecas científicas importadas dentro das tarefas: o beat e o worker de IA usam a imagem leve |

## Imagens
- `worker-light` e `worker-heavy` usam `backend/Dockerfile.worker` (astropy, rawpy, sep, astroalign, scipy, scikit-image, OpenCV, onnxruntime; com `LICENSE_MODE=personal`, também bm3d). O `license_gate` roda dentro do build.
- A pasta `./models` da máquina entra só leitura em `/models` (modelos do GraXpert, fora do Git).
