# backend/src/services

## Propósito
Regras de negócio usadas pelas rotas e pelos workers.

## Arquivos
| Arquivo | Responsabilidade |
|---|---|
| `quota_service.py` | **única porta** das cotas: `reserve` (trava `FOR UPDATE`, confere limite do plano), `commit`, `release`, `expire_reservations`, `usage_summary` |
| `equipment_calc.py` | funções puras: NPF simples e completa, regra dos 500, FOV, escala de pixel, `exposure_report` |
| `catalog/` | catálogo de equipamentos (um arquivo por grupo: câmeras, óticas, montagens, filtros, oculares e acessórios, smart telescopes). `seed_equipment_catalog` valida cada item pelo schema do tipo, atualiza por tipo + marca + modelo e apaga o que saiu da lista |
| `audit.py` | `record(db, actor, action, target, details)`: chamar antes do commit; nunca passar segredo |
| `ai/` | IA (ver README da pasta) |
| `astro/` | efemérides, catálogo de alvos e chuvas, perfil da noite, eventos do ano e circunstâncias locais (ver README da pasta) |
| `planner.py` | recomendação da noite (modo, exposição, ISO, lights, calibração, enquadramento) e checklist |
| `weather.py` | previsão MET Norway (cache no Redis pelo `Expires`), horas da noite e veredito (limpo/parcial/encoberto, orvalho, vento) |
| `geonames.py` | download e carga do `cities1000`, busca por prefixo e cidade mais próxima (fuso de coordenadas soltas) |
