# Changelog técnico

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
