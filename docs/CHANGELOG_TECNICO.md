# Changelog técnico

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
