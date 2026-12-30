# backend/src/services

## Propósito
Regras de negócio usadas pelas rotas e pelos workers.

## Arquivos
| Arquivo | Responsabilidade |
|---|---|
| `quota_service.py` | **única porta** das cotas: `reserve` (trava `FOR UPDATE`, confere limite do plano), `commit`, `record` (uso sem reserva, só quando a reserva venceu), `release`, `expire_reservations`, `usage_summary` |
| `equipment_calc.py` | funções puras: NPF simples e completa, regra dos 500, FOV, escala de pixel, `exposure_report` |
| `catalog/` | catálogo de equipamentos (um arquivo por grupo: câmeras, óticas, montagens, filtros, oculares e acessórios, smart telescopes). `seed_equipment_catalog` valida cada item pelo schema do tipo, atualiza por tipo + marca + modelo e apaga o que saiu da lista |
| `audit.py` | `record(db, actor, action, target, details)`: chamar antes do commit; nunca passar segredo |
| `ai/` | IA (ver README da pasta) |
| `astro/` | efemérides, catálogo de alvos e chuvas, perfil da noite, eventos do ano e circunstâncias locais (ver README da pasta) |
| `planner.py` | recomendação da noite (modo, exposição, ISO, lights, calibração, enquadramento) e checklist |
| `weather.py` | previsão MET Norway (cache no Redis pelo `Expires`), horas da noite e veredito (limpo/parcial/encoberto, orvalho, vento) |
| `storage.py` | arquivos do usuário no volume (`u/<user>/s/<sessão>/...`), caminhos sempre relativos e presos ao `STORAGE_ROOT`, links assinados (`sign`/`verify`, JWT `typ=file`) |
| `jobs.py` | fila de processamento: `enqueue` (tarefa + fila certa), progresso e cancelamento no Redis (`ProgressReporter` no worker), `start`/`finish`/`fail` com confirmação ou liberação das cotas |
| `frames/` | sem dependência científica (a API usa): `formats.py` (extensões aceitas) `preflight.py` (conferência antes de empilhar: método sugerido, frames que entram, avisos) e `diagnosis.py` (diagnóstico determinístico da sessão: nota, avisos e sugestão por frame; achados da noite) |
| `imaging/` | **só nos workers** (imagem científica): EXIF, leitura de RAW/FITS/TIFF/JPG, métricas (SEP), stretch e previews, empilhamento (masters com flat-darks, calibração, correção cosmética, debayer Malvar-He-Cutler, alinhamento, integração com rejeição, drizzle 2x, várias noites), Lua (`lunar.py`), mosaico da Lua (`mosaic.py`), vídeo e planetas (`video.py`, `planetary.py`), comparação com a melhor foto (`quality.py`), análise da imagem (`analysis.py`), plate solving e cor fotométrica (`astrometry.py`), tratamento Auto-Cosmos (com deconvolução, redução de estrelas, HDR, contraste local e SCNR) e adaptador do GraXpert |
| `imaging_options.py` | presets do Auto-Cosmos (a API lista e valida; o worker executa) |
| `treatment_advisor.py` | problemas da imagem empilhada (fato medido + correção) e parâmetros recomendados do tratamento; determinístico |
| `treatment_knowledge.py` | base de conhecimento (fontes em `FONTES`) e prompt da explicação do tratamento pela IA |
| `photo_review.py` | avaliação visual: imagens reduzidas sem EXIF, esquema da resposta e `parse` (limita cada ajuste sugerido) |
| `creative.py` | modo criativo: cartões e pôster (Pillow) e limpeza da paisagem (só os pixels marcados vêm da IA) |
| `retention.py` | retenção dos originais pelo plano (só com empilhamento pronto; aviso no sino) |
| `custom_targets.py` | alvos personalizados (`custom:<id>`): carregar só do dono e converter para o cálculo da noite |
| `notifications.py` | avisos do app e lembretes de eventos (beat a cada 15 min) |
| `night_copilot.py` | prompt do Copiloto da noite (só o plano: sem coordenadas nem nome do local) |
| `help_answer.py` | prompt do "Pergunte ao manual" (só a pergunta e o texto dos guias) |
| `field_sheet.py` | ficha de campo em PDF A4 (ReportLab) |
| `copilot.py` | fatos que o Copiloto IA recebe (só números e achados; sem coordenada, nome de local, nome de arquivo ou imagem) |
| `geonames.py` | download e carga do `cities1000`, busca por prefixo e cidade mais próxima (fuso de coordenadas soltas) |
