# CLAUDE.md — SmartCosmos

Base de contexto para todo o desenvolvimento. Leia por inteiro antes de agir; mantenha este arquivo atualizado quando stack, estrutura ou regras mudarem. Padrões herdados do `mestre_erp` (Summa ERP), adaptados.

---

## 1. Projeto

**SmartCosmos:** plataforma web de astrofotografia para amadores e iniciantes:
1. pipeline de processamento e empilhamento com preview e IA;
2. equipamentos e planejador de sessões;
3. calendário de eventos astronômicos;
4. tutoriais e fichas de campo imprimíveis.

Hoje o uso é **pessoal** (`LICENSE_MODE=personal`): veja [docs/DECISOES.md](docs/DECISOES.md) e o item BL-001 do [docs/BACKLOG.md](docs/BACKLOG.md) antes de abrir para outras pessoas.

### Stack
| Camada | Tecnologia |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 **Async** (`asyncpg`), Alembic, Pydantic 2 |
| Fila | Celery 5 + Redis 7: filas `light`, `heavy`, `ai` + beat |
| Banco | PostgreSQL 16, PKs `UUID`, `user_id` em toda entidade do usuário |
| Frontend | Next.js 16 (App Router) + React 19 + TypeScript + Tailwind 4 + lucide-react |
| Infra | Docker Compose com **tudo** (8 serviços); repositório **público** |

### Portas (diferentes dos outros projetos da máquina)
| Serviço | Host |
|---|---|
| Web | http://localhost:3030 |
| API | http://localhost:8030 (docs em `/docs`) |
| Postgres | 127.0.0.1:5433 (db `cosmos_db`) |
| Redis | 127.0.0.1:6380 |

### Mapa
Ponto de partida: [ARCHITECTURE.md](ARCHITECTURE.md); detalhes no README de cada pasta.

### Execução local
- Tudo: `iniciar.bat` ou `docker compose up -d --build`. Passo a passo em [docs/AMBIENTE_LOCAL.md](docs/AMBIENTE_LOCAL.md).
- Desenvolvimento com recarga:
  - banco e Redis: `docker compose up -d db redis`;
  - backend: `cd backend; .\venv\Scripts\Activate; uvicorn src.main:app --reload --port 8030`;
  - frontend: `cd frontend; npm run dev`.
- Único venv válido: `backend\venv` (Python 3.12).

---

## 2. Disciplina de contexto e entrega
- **Leitura cirúrgica:** nunca varrer `node_modules`, `venv`, `.next` ou `storage`.
- **Planejar antes de codar** quando a tarefa tocar mais de 2 arquivos ou mudar schema, cota ou pipeline de imagem.
- **Mudanças cirúrgicas:** sem refatorar ou reformatar o que não foi pedido.
- **Sem dependências novas sem aprovação.** Toda dependência nova passa pelo `license-gate` (seção 3).
- **Idioma:** conversa, UI e documentação em pt-BR; identificadores em inglês.

---

## 3. Regras inegociáveis

### Isolamento por usuário
1. Toda consulta de dado do usuário filtra por `user_id` vindo do token, nunca do payload.
2. Registro de outra pessoa responde **404** (não 403: não revela que existe). Há teste para isso (`test_isolation.py`).

### Backend
3. Async de ponta a ponta. Processamento pesado de imagem **só no worker** (`heavy`), nunca na API.
4. Schema só por migration Alembic; `alembic check` precisa passar. Seeds idempotentes (`python -m src.cli seed`).
5. Cotas sempre pelo `QuotaService`: reservar → confirmar ou liberar (com `SELECT ... FOR UPDATE`).
6. Auditoria (`services/audit.record`) antes do commit em toda ação de admin; **nunca** gravar segredo na auditoria ou em log.

### Segredos (repositório público)
7. `.env`, `backend/.env`, `storage/`, `models/`, `*.onnx` e dumps **nunca** sobem. `scripts/salvar.ps1` bloqueia.
8. Chaves de IA: só pelo painel do admin, criptografadas (Fernet, `FIELD_ENCRYPTION_KEYS`), somente escrita; a API devolve só os 4 últimos caracteres.

### Licenças
9. `LICENSE_MODE=personal|commercial`. Componente de uso não comercial (modelos GraXpert, `bm3d`) só entra atrás de `require_noncommercial(...)` (`core/license_mode.py`) e listado em `NONCOMMERCIAL_COMPONENTS`.
10. Créditos obrigatórios na página `/creditos`: IMO ("Source: International Meteor Organization (IMO) – www.imo.net"), JPL DE421 via Skyfield (efemérides), MET Norway (CC BY 4.0) e GeoNames (CC BY 4.0). Eclipses são calculados por nós (D-007): não exibir dados da NASA sem atualizar os créditos. Sem logos, sem sugerir endosso, nunca atribuir texto da IA a essas fontes.

### IA
11. Uma chave **do sistema** por provedor (Gemini, Claude), cadastrada pelo admin. Toda chamada passa por `services/ai/router.generate_for_task` (roteamento por tarefa, fallback, teto mensal, chave geral de desligar, registro de uso).
12. A IA só **reescreve fatos calculados** (diagnóstico determinístico). Toda saída de IA aparece marcada como gerada por IA. Exceção (D-012): a avaliação visual vê a foto e **sugere** ajustes, limitados pelo código e aplicados só com o clique; no modo criativo a IA nunca redesenha o astro.

### Frontend
13. Só componentes de `components/ui`; cores só por tokens (`bg-surface`, `text-ink`, `border-line`, `success|warning|danger|info|neutral`). Nada de cor fixa: o **modo vermelho** (tecla R) precisa cobrir 100% das telas.
14. Sem `alert()`/`confirm()`: use `useToast`/`useConfirm`.
15. Toda tela tem estado vazio com próxima ação, carregando, erro em português e ajuda (F1). Item novo de menu exige guia de ajuda (`npm run check:help` falha sem ele).

---

## 4. Definition of Done
Uma entrega só está pronta com tudo abaixo verde:

Backend (`cd backend`):
- `.\venv\Scripts\python -m pytest`
- `.\venv\Scripts\alembic check`
- `.\venv\Scripts\python -m scripts.license_gate --mode personal` e `--mode commercial` (o modo `commercial` falha se entrar dependência não comercial).

Frontend (`cd frontend`):
- `npx tsc --noEmit`
- `npm run lint`
- `npm run check:help`
- `npm run check:licenses`
- `npm run build`

Além disso:
- `docker compose up -d --build` com os 8 serviços `healthy`, e "Testar filas" ok em Admin › Sistema.
- Entrada em [docs/CHANGELOG_TECNICO.md](docs/CHANGELOG_TECNICO.md) e README da pasta atualizado.

O CI (`.github/workflows/ci.yml`) roda o mesmo conjunto em todo push ou PR para `develop` e `main`.

---

## 5. Esteira Git
- `main` = estável; `develop` = trabalho do dia a dia; funcionalidade grande em `feat/<nome>` saindo de `develop`.
- Nunca commitar direto na `main`: ela só recebe PR de `develop` com o CI verde.
- Salvar: `.\scripts\salvar.ps1 "feat: descrição"` (commit + push da branch atual; recusa `main` e arquivos sensíveis).
- Mensagens no padrão `tipo: descrição` (`feat`, `fix`, `docs`, `chore`, `refactor`, `test`).

---

## 6. Documentação obrigatória
Toda entrega ganha uma entrada em `docs/CHANGELOG_TECNICO.md`:
```
## [AAAA-MM-DD] Nome da entrega
**Objetivo:** ...
**Arquivos:** ...
**Regras:** ...
**Como validar:** ...
```
Decisões de produto ou jurídicas vão em `docs/DECISOES.md`; pendências em `docs/BACKLOG.md`.

---

## 7. Status e roadmap
- **Fase 1 (concluída):** Docker, auth, cotas, equipamentos e calculadoras, admin de IA, shell com modo vermelho e ajuda.
- **Fase 2 (concluída):** calendário astronômico (efemérides com `skyfield` + JPL DE421, chuvas da IMO, eclipses calculados), locais (GeoNames), previsão do tempo (MET Norway), planejador de noite e sessões, fichas de campo e tutoriais imprimíveis.
- **Fase 3 (concluída):** upload em streaming, leitura de RAW/FITS/TIFF, diagnóstico de frames e previews (imagem científica separada, `Dockerfile.worker`).
- **Fase 4 (concluída):** empilhamento com calibração e rejeição, tratamento ("Auto-Cosmos"), slider antes/depois e Copiloto IA.
- **Melhorias maiores (2026-12-18, na `develop`):** tratamento inteligente (análise, recomendação, plate solving e cor fotométrica, IA que explica), debayer MHC, drizzle, várias noites, upload retomável, retenção dos originais, alvos personalizados, lembretes no sino, faixa do eclipse, Copiloto da noite, tour, Pergunte ao manual e ficha em PDF. Pendências em BL-011 e BL-013.
- **Processamento lunar (2026-12-30, em `feat/processamento-lunar`):** método próprio para a Lua, conferência antes de empilhar, comparação com a melhor foto (D-011) e configuração recomendada do Gemini. Pendências em BL-014.
- **Vídeo planetário, mosaico, avaliação visual e modo criativo (2026-12-30, em `feat/planetas-mosaico-ia-visual`):** D-012. Pendências em BL-014.

## 8. Pontos em aberto
- Adaptador do GraXpert validado com os modelos reais, mas a IA é lenta só com CPU; o diagnóstico e a recomendação de tratamento precisam de ajuste com sessões reais (BL-013).
- Lembrete por e-mail depende de SMTP (BL-011); drizzle ainda lento (~20 s por frame de 18 MP).
- Revisão jurídica dos termos antes de abrir para outras pessoas (BL-003).
