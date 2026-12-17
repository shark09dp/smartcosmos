# backend/src/services/astro

## Propósito
Cálculos astronômicos com **Skyfield + JPL DE421** (válido de 1900 a 2053), sem serviço externo. Funções síncronas e pesadas: a API chama via `asyncio.to_thread` e a geração do ano roda no worker `light`.

## Arquivos
| Arquivo | Responsabilidade |
|---|---|
| `ephemeris.py` | carrega a DE421 (`EPHEMERIS_DIR`, baixa no primeiro uso fora do Docker), escala de tempo, corpos, observador, janela da noite (meio-dia a meio-dia local) |
| `catalog.py` | 34 alvos (Messier, NGC, Via Láctea) com dica e faixa de focal; 14 chuvas da IMO (radiante, ZHR, longitude solar do pico) |
| `night.py` | `night_profile` (crepúsculos, Lua, horas escuras e sem Lua, alvo, núcleo da Via Láctea, nota, série para o gráfico, resumo em pt-BR) e `rank_targets` |
| `events.py` | eventos do ano: fases (superlua), estações, oposições, elongações, conjunções, eclipses solares (geometria da sombra, conferido com NASA/Espenak) e lunares, chuvas (pico pela longitude solar). `VERSION` muda quando o cálculo muda e força a regeneração |
| `local.py` | circunstâncias locais: eclipse solar (contatos, % do Sol coberto), altitude de corpos, taxa estimada da chuva, planetas na noite |
| `store.py` | gravação idempotente em `astro_events` (upsert por `code`), anos gerados em `app_settings`, consulta por período |

## Regras
- Códigos de evento são estáveis (`kind:ano:...`): regenerar mantém os ids, e as sessões vinculadas continuam válidas.
- Testes de referência em `tests/test_astro.py` (eclipses 2026–2030 contra o catálogo NASA/Espenak).
