# Changelog técnico

## [2026-12-30] Vídeo planetário, mosaico da Lua, avaliação visual e modo criativo

**Objetivo:** melhorar a qualidade real (vídeo, mosaico, RAW), deixar a IA olhar o resultado e criar peças para compartilhar sem alterar o tratamento.

**Arquivos:**
- `services/imaging/video.py` e `planetary.py`: leitura de SER/AVI/MP4/MOV, seleção dos quadros mais nítidos, alinhamento, canais realinhados e preset `planet`.
- `services/imaging/mosaic.py`: encaixe das partes da Lua (SIFT, ajuste conjunto, brilho igualado) e comparação de área com a melhor foto.
- `services/photo_review.py`, `services/creative.py`, `workers/visual_tasks.py`, `api/visual_routes.py`: avaliação visual e modo criativo (fila `ai`).
- `services/ai/`: imagens na entrada, resposta em JSON com esquema, geração de imagem com preço por imagem e teto; tarefas `photo_review` e `creative_image`.
- Telas: `ReviewPanel.tsx`, `CreativeTab.tsx`, `RegionPicker.tsx`, `StackTab`, `ProcessTab`, `FramesTab`, `UploadPanel`, `RoutingTable`. Guia novo `modo-criativo`.

**Regras:** sem dependência nova e sem mudança de schema. Decisão D-012 (foto enviada à IA). Vídeo de até `MAX_VIDEO_MB` (4000).

**Como validar:** `pytest tests/test_planetary.py tests/test_visual.py tests/test_lunar.py`. Na tela: Tratar › Avaliar com IA; aba Criativo › Criar peça.

## [2026-12-30] Processamento lunar, conferência prévia e Gemini configurado

**Objetivo:** o resultado nunca ser pior que a foto sozinha. A Lua era alinhada por estrelas e tratada como nebulosa; agora tem método próprio, e o sistema sugere o método e avisa antes de iniciar.

**Arquivos:**
- `services/imaging/lunar.py`: disco da Lua, alinhamento pela superfície (global e por regiões), integração com rejeição e tratamento "Lua".
- `services/imaging/quality.py`: comparação do empilhamento com a melhor foto e conferência do tratamento.
- `services/frames/preflight.py` e `GET /sessions/{id}/stack/preflight`: método sugerido, frames que entram e avisos.
- `services/frames/diagnosis.py`: diagnóstico próprio para a Lua. Ação em lote `reanalyze` ("Medir de novo").
- `workers/processing_tasks.py`: métodos `lunar`, `deep_sky` e `single`; a melhor foto fica guardada (`frame.fits`) e assume se o empilhamento perder ou falhar.
- `services/ai/recommend.py`, `POST /admin/ai/providers/{p}/probe` e `/recommended`: testa os modelos e preenche o roteamento.
- `services/ai/gemini_provider.py`: folga para modelos que raciocinam antes de responder, só modelos de texto na lista e erros traduzidos.
- Telas: `PreflightPanel.tsx`, `StackTab`, `ProcessTab`, `FramesTab`, `ProviderCard`, `RoutingTable`.

**Regras:** sem dependência nova e sem mudança de schema. Nenhuma foto vai para a IA (D-006). Decisões em D-011.

**Como validar:** `pytest tests/test_lunar.py tests/test_processing.py tests/test_admin_ai.py`. Na tela, abra uma sessão da Lua: Empilhar mostra "Antes de empilhar" com o método Lua; em Tratar, compare com a melhor foto.

## [2026-12-18] Tratamento inteligente e melhorias maiores (BL-007, BL-010, BL-011, BL-013)

**Objetivo:** facilitar ao máximo o tratamento. O SmartCosmos identifica o que a imagem tem de problema, recomenda o tratamento (um clique aplica) e a IA explica. Além disso:
- novos algoritmos de empilhamento e tratamento;
- calendário e planejador mais completos;
- ajuda com tour e perguntas;
- ficha de campo em PDF.

**Arquivos:**
- Tratamento inteligente:
  - `services/imaging/analysis.py`: medidas da imagem empilhada, entre elas gradiente, vinheta, cor do fundo, verde, ruído, SNR do objeto, FWHM e alongamento das estrelas, núcleos estourados e pixels quentes.
  - `services/treatment_advisor.py`: problemas, com fato e correção para cada um, e parâmetros recomendados.
  - `services/treatment_knowledge.py`: base de conhecimento e prompt.
  - Rotas `GET /jobs/{id}/advice`, `POST /jobs/{id}/analyze` e `POST /jobs/{id}/advice/ai`.
  - Tela: `features/processing/AdvicePanel.tsx`.
- Astrometria:
  - `services/imaging/astrometry.py`: plate solving com dica (astroalign sobre as estrelas do Gaia) e calibração de cor fotométrica.
  - Catálogo VizieR II/374, com espelhos em `VIZIER_MIRRORS`.
- Novos passos do tratamento (`process.py`): deconvolução Richardson-Lucy, redução de estrelas, HDR, contraste local (CLAHE) e SCNR. A calibração de cor passa a ter `none|stars|photometric`.
- Empilhamento (`stack.py`):
  - debayer Malvar-He-Cutler;
  - correção cosmética;
  - flat-darks;
  - drizzle 2x (Bayer);
  - várias noites (`extra_session_ids`), cada uma com a própria calibração.
- Upload retomável:
  - API: `POST /sessions/{id}/uploads`, `PUT /uploads/{id}?offset=` e `DELETE /uploads/{id}`;
  - frontend: `uploadResumable` em `http.ts`.
- Retenção dos originais: `services/retention.py`, com beat diário às 04:50 e aviso no sino.
- BL-011:
  - Migration `0005`: `custom_targets`, `event_alerts`, `notifications` e `help_guide_views`; `imaging_sessions.target_key` passa a 60 caracteres.
  - `services/custom_targets.py` e as rotas `/custom-targets`. Os alvos personalizados entram em `/targets`, no planejador e no plate solving.
  - `services/notifications.py` (beat a cada 15 min) e `api/notification_routes.py`. Na tela: `components/shell/NotificationBell.tsx` e "Lembrar-me" no `EventDrawer`.
  - `events.solar_eclipse_path` e `GET /events/{id}/path`. Na tela: `features/sky/EclipseMap.tsx`, com os continentes em `public/geo/land-110m.json` (Natural Earth).
  - Copiloto da noite:
    - backend: `services/night_copilot.py` e `GET|POST /sessions/{id}/night-copilot`, job `night_copilot` na fila `ai`;
    - tela: `NightCopilotCard.tsx`.
- BL-007:
  - `components/help/FirstRunTour.tsx`.
  - `help/ask.ts` e `components/help/AskManual.tsx`, com a rota `POST /help/ask` (tarefa `help_answer`).
  - Métricas: `POST /help/views`, `GET /admin/help-stats` e `HelpStatsCard` em Admin › Sistema.
- BL-010: `services/field_sheet.py` (ReportLab), a rota `GET /sessions/{id}/field-sheet.pdf` e o botão "Baixar PDF".
- Guias de ajuda atualizados:
  - tratamento, empilhamento, envio, calendário, planejador, sessões, primeiros passos e atalhos;
  - os créditos ganharam Gaia/ESA, VizieR/CDS e Natural Earth.
- Testes: `test_treatment.py`, `test_stack_extras.py`, `test_alvos_alertas.py`, `test_ajuda.py` e casos novos em `test_processing.py` (165 no total).

**Regras:**
- A IA só explica. Os valores do tratamento e o roteiro da noite vêm do cálculo, e toda saída de IA vem marcada como gerada por IA.
- **O que vai para fora:**
  - ao VizieR, só as coordenadas do centro da foto;
  - aos prompts, nada de coordenadas do local, nome do local, nome de arquivo ou número de série.
- Isolamento:
  - alvo, lembrete, aviso e sessão de outra pessoa respondem 404;
  - um alvo personalizado de outra pessoa é tratado como "alvo desconhecido" (422).
- Cotas:
  - Copiloto da noite, explicação do tratamento e Pergunte ao manual reservam `ai_reports`;
  - o upload retomável reserva o armazenamento por 26 h.
- Dependência nova: `reportlab==5.1.3` (BSD). O license-gate passa nos modos pessoal e comercial.

**Como validar:**
- `cd backend`:
  - `.\venv\Scripts\python -m pytest`;
  - `.\venv\Scripts\alembic check`;
  - `.\venv\Scripts\python -m scripts.license_gate --mode commercial`.
- `cd frontend`: `npx tsc --noEmit`, `npm run lint`, `npm run check:help`, `npm run check:licenses` e `npm run build`.
- Na tela:
  - **Processar › Tratar:** empilhe uma sessão e confira o quadro "O que a imagem tem", depois "Aplicar o tratamento recomendado" e "Explicar com IA". A IA precisa de rota para `treatment_advice` em Admin › IA.
  - **Calendário:** abra um eclipse solar total (por exemplo, 12/08/2026) para ver o mapa da faixa, depois use "Lembrar-me" e confira o sino.
  - **Planejador:**
    - no botão de mira, cadastre um alvo por RA/Dec e calcule a noite;
    - salve a sessão e use "Explicar a noite" (a IA precisa de rota para `session_advice`);
    - na ficha, use "Baixar PDF".
  - **Ajuda:** F1, digite uma pergunta e use "Perguntar ao manual" (a IA precisa de rota para `help_answer`).

## [2026-12-18] Fases 3 e 4: frames, diagnóstico, empilhamento, Auto-Cosmos e Copiloto

**Objetivo:** enviar os frames de uma sessão (RAW, FITS, TIFF, JPEG), ver o diagnóstico frame a frame, empilhar com calibração, tratar a imagem com antes/depois e pedir ao Copiloto de IA uma explicação em linguagem simples.

**Arquivos:**
- Infra:
  - `backend/Dockerfile.worker` e `requirements-worker.txt`: imagem científica só para `worker-light` e `worker-heavy`. A API, o beat e o `worker-ai` continuam na imagem leve.
  - `requirements-noncommercial.txt` (bm3d e bm4d): só entra com `LICENSE_MODE=personal`. O `license_gate` roda dentro do build.
  - `docker-compose.yml`: `MODELS_DIR=/models` e a pasta `./models` montada só para leitura nos workers. O CI agora também constrói a imagem do worker.
- Backend:
  - Migration `0004_fase3_frames_e_jobs`: tabelas `astro_frames` e `processing_jobs`.
  - `services/storage.py`: caminhos por usuário e links assinados (`/files/{token}`, JWT `typ=file`, 30 min).
  - `services/frames/`: formatos e diagnóstico determinístico (nitidez, rastro, nuvem, fundo, exposições misturadas, darks e flats compatíveis).
  - `services/imaging/` (só no worker):
    - leitura (`io`, `exif`), métricas (`sep`) e stretch;
    - empilhamento (`stack`): masters por mediana, calibração no CFA, debayer, alinhamento com astroalign, cubo float16 em disco e integração por blocos com rejeição mediana/MAD;
    - tratamento (`process`): gradiente, neutralização, calibração de cor por estrelas, stretch, denoise, contraste e saturação, exportação JPG/PNG16/TIFF16/FITS;
    - adaptador próprio do GraXpert (`graxpert`).
  - `services/imaging_options.py` (presets), `services/jobs.py` (fila, progresso e cancelamento no Redis), `services/copilot.py` (fatos para a IA, sem local nem nomes de arquivo).
  - `workers/processing_tasks.py`: `analyze_frame`, `run_stack`, `run_process`, `copilot_report` e a limpeza de rascunhos (beat, de hora em hora).
  - `api/processing_routes.py` e `schemas/processing.py`.
  - Sessão sem local (`location_id` opcional), só para processamento. Apagar a sessão apaga frames, jobs e arquivos, e devolve a cota.
  - Testes: `tests/synthetic.py` (céu sintético), `test_imaging.py` e `test_processing.py`.
- Frontend:
  - `/processar` (lista de sessões) e `/processar/[id]` com as abas Frames, Diagnóstico, Empilhar, Tratar e Copiloto (`features/processing/`).
  - `components/ui/media.tsx`: `Photo`, `BeforeAfter` (slider antes/depois), `Slider` e `Checkbox`. `Modal` ganhou o tamanho `lg`.
  - Módulo `processar` no menu, com 4 guias de ajuda. O `check:help` aceita abas de rotas dinâmicas.
  - O planejador aceita sessão sem local e leva às "Fotos da noite".

**Regras:**
- Processamento de imagem só nos workers; a API só grava o upload em streaming e enfileira.
- Upload:
  - a cota de armazenamento é reservada pelo `Content-Length` e confirmada com o tamanho real;
  - o mesmo arquivo enviado de novo na sessão não duplica (sha256);
  - limite `MAX_UPLOAD_MB` (400).
- Empilhamento e tratamento passam pelo `QuotaService`: reserva no pedido, confirmação no fim, liberação se falhar ou for cancelado.
- Frame, job e arquivo de outra pessoa respondem 404, inclusive pelo link assinado (teste).
- GraXpert e bm3d só com `LICENSE_MODE=personal`. Em modo comercial ou sem modelo, o tratamento usa os métodos estatísticos e avisa no resultado.
- Copiloto: a IA só reescreve o diagnóstico calculado. O prompt não leva GPS, nome do local, número de série nem nome de arquivo (teste). A resposta aparece marcada como gerada por IA.

**Como validar:**
1. `docker compose up -d --build`: 8 serviços `healthy`.
2. Processar fotos › Nova sessão.
3. Envie lights, darks e flats e veja as miniaturas e notas de cada frame.
4. Na aba Diagnóstico, confira os avisos e os frames recusados.
5. Na aba Empilhar, inicie o empilhamento e baixe o FITS.
6. Na aba Tratar, escolha um preset, veja a prévia no slider antes/depois e exporte.
7. Copiloto: exige uma rota de IA para a tarefa `copilot_report` em Admin › IA.
8. Opcional: modelos do GraXpert em `models/graxpert/bge/<versão>/model.onnx` e `models/graxpert/denoise/<versão>/model.onnx`.

## [2026-12-18] Catálogo de equipamentos para todos os tipos, oculares, acessórios e smart telescopes

**Objetivo:** cadastrar qualquer equipamento escolhendo no catálogo, inclusive os antigos e de entrada (ex.: Canon Rebel T3i), e registrar o que vai na maleta (oculares, Barlow, adaptadores, intervalômetro).

**Arquivos:**
- Backend:
  - `models/equipment.py` e migration `0003_catalogo_equipamentos`: tabela `equipment_catalog` (tipo, marca, modelo, categoria, ano, specs JSONB, notas; única por tipo + marca + modelo), que substitui `camera_catalog`. Novos tipos `eyepiece` e `accessory`.
  - `schemas/equipment.py`: `EyepieceSpecs`, `AccessorySpecs`, `SmartTelescopeSpecs`, `CatalogItemOut`, `SmartTelescopeIn/Out`.
  - `services/catalog/` (substitui `camera_catalog_seed.py`): 374 itens: 133 câmeras (DSLRs desde a 300D/D90, mirrorless, astro, smartphones Galaxy S23–S25), 40 lentes, 60 telescópios (incl. os de loja e de kit), 34 montagens e tripés, 27 filtros, 32 oculares, 33 acessórios e 15 smart telescopes (Seestar, Dwarf, Vespera, Stellina, Origin, eVscope/eQuinox).
  - `api/equipment_routes.py`: `GET /equipment-catalog?kind=&q=` (substitui `/camera-catalog`) e `POST /smart-telescopes`.
  - `cli.py seed` usa o catálogo novo. Testes em `test_equipment.py`.
- Frontend:
  - `EquipmentForm`: "Escolher no catálogo" para todos os tipos; preenche specs e copia as dicas para Observações.
  - Aba "Oculares e acessórios"; `specs.ts` com campos e resumo dos tipos novos.
  - `SmartTelescopeForm` na aba Kits: "Adicionar smart telescope".
  - Guia de ajuda `equipamentos-e-kits` atualizado.

**Regras:**
- Valores nominais do fabricante; smart telescopes conferidos em fichas e revisões (2026-12). Sem marcas, logos ou textos de terceiros além do nome do modelo.
- Cada item do catálogo passa pelo mesmo schema do cadastro do usuário: dado inválido derruba o seed.
- O equipamento do usuário não aponta para o catálogo: recarregar ou apagar itens do catálogo não mexe em nada do usuário.
- Smart telescope vira 3 equipamentos + 1 kit do próprio usuário; kit de outra pessoa continua 404 (teste).
- Ocular e acessório não entram em kit (kit continua câmera + ótica + montagem + filtro).

**Como validar:**
1. `docker compose up -d --build`: o log do backend mostra "Catálogo de equipamentos conferido: ... camera 133 ...".
2. Equipamentos › Câmeras › Novo equipamento › Escolher no catálogo › Canon › "EOS Rebel T3i / 600D (2011)": pixel 4,3 µm.
3. Aba Oculares e acessórios: cadastrar uma ocular e a Barlow pelo catálogo.
4. Aba Kits › Adicionar smart telescope › Seestar S50: aparecem câmera, ótica, montagem e o kit; a calculadora abre pelo kit.
5. Backend: `pytest`, `alembic check`, `python -m src.cli seed` duas vezes.

## [2026-12-17] Fase 2: calendário astronômico, planejador, locais, fichas de campo e tutoriais

**Objetivo:** planejar a noite de foto de ponta a ponta:
- calendário com os eventos do ano;
- locais de observação;
- perfil da noite com Lua, crepúsculos e alvo;
- previsão do tempo;
- recomendação de exposição pelo kit;
- sessão salva com checklist;
- ficha de campo A4 e tutoriais imprimíveis.

**Arquivos:**
- Backend:
  - `models/sky.py` e migration `0002_fase2`: `locations`, `geo_places`, `astro_events`, `imaging_sessions`.
  - `services/astro/`: efemérides, catálogo, noite, eventos, circunstâncias locais, gravação.
  - `services/planner.py`, `services/weather.py`, `services/geonames.py`.
  - `schemas/sky.py`, `api/sky_routes.py`; `api/system_routes.py` ganhou "dados de referência".
  - `workers/`: `generate_events`, `load_geonames`, `ensure_reference_data` (ao subir o worker leve e todo dia 1).
  - `cli.py`: comandos `events` e `geonames`.
  - Dependências: `skyfield`, `jplephem`, `sgp4`, `numpy`, `tzdata` (todas MIT/BSD/Apache).
  - `Dockerfile` baixa a DE421 na imagem.
  - Testes `test_astro.py` e `test_sky.py`.
- Frontend:
  - Telas `/calendario`, `/planejador` (noite e sessões), `/planejador/[id]`, `/planejador/[id]/ficha`, `/locais`, `/tutoriais`, `/tutoriais/[slug]`.
  - `features/sky/`: gráfico da noite, visão geral, recomendação, tempo, formulários, gaveta do evento.
  - `content/tutorials/`: 6 tutoriais.
  - Módulo `ceu` com 5 guias de ajuda; blocos de ajuda `table` e `checklist`.
  - Paleta de gráfico `--viz-*` (validada para daltonismo, com variante do modo vermelho) e estilos de impressão A4.
  - Início com próximos eventos e "esta noite"; `/creditos` atualizado; card "Dados de referência" no Admin › Sistema.
- CI: cache da DE421 e geração de um ano duas vezes (idempotência).

**Regras:**
- Eclipses solares são calculados por nós e conferidos com NASA/Espenak em teste; não usamos dados da NASA (D-007).
- Créditos: IMO, JPL/Skyfield, MET Norway e GeoNames em `/creditos`.
- MET Norway: coordenadas com 2 casas, cache pelo `Expires`, `MET_USER_AGENT` com contato do dono (D-008).
- Busca de cidades é local: o texto digitado não sai do servidor.
- Locais e sessões seguem o isolamento por `user_id` (de outra pessoa = 404), com teste.
- Eventos têm `code` estável: recalcular o ano não quebra sessões ligadas.

**Como validar:**
1. `docker compose up -d --build` e esperar o worker leve gerar os eventos e carregar as cidades (Admin › Sistema › Dados de referência).
2. Locais: cadastrar uma cidade pela busca.
3. Planejador: escolher data, local e kit, conferir o gráfico, a recomendação e o tempo; salvar a sessão e abrir a ficha de campo (Imprimir → A4).
4. Calendário: abrir um eclipse e ver as circunstâncias locais; "Planejar sessão para este evento".
5. Tutoriais: abrir um e imprimir.
6. Backend: `pytest`, `alembic check`, `python -m src.cli events 2027` duas vezes.

## [2026-12-16] Fase 1: base, autenticação, cotas, equipamentos e admin de IA

**Objetivo:** deixar a fundação pronta para as fases de calendário, planejador e processamento de imagens:
- ambiente Docker completo;
- contas com isolamento;
- planos e cotas;
- equipamentos com calculadoras de exposição;
- IA configurável pelo administrador;
- interface com tema escuro, modo vermelho e ajuda contextual.

**Arquivos:**
- Infra:
  - `docker-compose.yml`: db, redis, backend, worker-light, worker-heavy, worker-ai, beat, frontend.
  - `iniciar.bat`, `.env.example`.
  - `.github/workflows/ci.yml`.
  - `scripts/salvar.ps1`.
- Backend:
  - `core/`: config, banco, JWT, Fernet, `license_mode`.
  - `models/`: usuários, planos e cotas, equipamentos, IA, auditoria.
  - `services/`: `quota_service`, `equipment_calc`, `camera_catalog_seed`, `audit`, `ai/router` com adaptadores para Gemini e Claude.
  - `api/`: auth, me, equipamentos, admin, admin de IA, sistema.
  - `workers/`: Celery com 3 filas e beat.
  - Migration `0001_fase1`.
  - `scripts/license_gate.py`.
  - Os testes.
- Frontend:
  - Design system em `components/ui`.
  - Shell (menu lateral, ⌘K, modo vermelho).
  - Ajuda (F1, guias por módulo, `check:help`).
  - Telas: login, cadastro, início, equipamentos (5 abas e a calculadora), conta, admin (usuários, planos, IA, sistema), termos, créditos.
  - `scripts/license-gate.mjs`.

**Regras:**
- Isolamento por `user_id`: o registro de outra pessoa responde 404.
- Cadastro só com confirmação de 18+ e aceite dos termos.
- Token de acesso fica só em memória. A renovação usa cookie httpOnly com rotação e detecção de reuso.
- Cotas por plano (`NULL` = ilimitado), com reserva → confirmar/liberar sob `FOR UPDATE`. O beat libera as reservas vencidas.
- Chaves de IA:
  - uma por provedor, do sistema, criptografadas e somente escrita (a resposta mostra só os 4 últimos caracteres);
  - nunca aparecem em log nem na auditoria.
- Roteamento de IA por tarefa, com provedor de reserva, teto mensal, chave geral de desligar e registro de uso e custo.
- Em modo `commercial`:
  - o Gemini só funciona com faturamento confirmado;
  - o `license-gate` reprova dependências não comerciais.
- Calculadoras:
  - NPF simples `(35N + 30p)/f`;
  - NPF completa (com declinação);
  - regra dos 500 com o crop;
  - campo de visão e escala de pixel.
  - A recomendação é a menor entre a NPF simples e a regra dos 500. Com rastreador, a regra deixa de limitar.
- Modo vermelho só por tokens de cor. Todo item de menu tem guia de ajuda.

**Como validar:**
1. `docker compose up -d --build`: os 8 serviços ficam `healthy`.
2. Crie o admin pela CLI e entre em http://localhost:3030.
3. Em Admin › Sistema › Testar filas, as filas leve, pesada e IA respondem `SUCCESS`.
4. Calculadora com sensor full frame, pixel de 4,3 µm e lente de 14 mm f/2.8:
   - NPF ≈ 16,2 s;
   - regra dos 500 ≈ 35,6 s;
   - recomendado 16,2 s.
5. Admin › IA: cole a chave do Gemini e clique em Testar conexão. A lista de modelos aparece e a chave nunca volta inteira.
6. Aperte R: tudo fica vermelho. Aperte F1: abre a ajuda da tela atual.
7. Testes:
   - Backend: `pytest` (49 testes), `alembic check` e o license gate nos dois modos.
   - Frontend: `tsc`, `lint`, `check:help`, `check:licenses` e `build`.
