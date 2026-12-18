# Ambiente local

## 1. Primeira vez
1. Instale e abra o **Docker Desktop**.
2. Na raiz do projeto, crie o `.env`:
   ```powershell
   copy .env.example .env
   ```
3. Preencha no `.env`:
   - `SECRET_KEY`: `python -c "import secrets; print(secrets.token_urlsafe(48))"`
   - `FIELD_ENCRYPTION_KEYS`: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
     - **Guarde essa chave.** Sem ela, as chaves de IA gravadas no banco não podem ser lidas (basta cadastrá-las de novo).
4. Suba tudo:
   ```powershell
   docker compose up -d --build
   ```
   Ou dê dois cliques em `iniciar.bat`. A primeira vez demora alguns minutos.
5. Crie seu administrador (pede a senha no terminal):
   ```powershell
   docker compose exec backend python -m src.cli create-admin --email voce@exemplo.com --name "Seu Nome"
   ```
   Ele entra no plano **Personal** (sem limites).
6. Abra http://localhost:3030 e entre.
7. Em **Admin › Sistema**, clique em **Testar filas**: as três (leve, pesada, IA) devem responder.
8. Em **Admin › IA**:
   - cole a chave do Gemini (do Google AI Studio);
   - clique em **Testar conexão** e ative o provedor.

   A chave grátis do Gemini serve para validação: o Google pode usar o conteúdo enviado para treinar modelos. Não envie nada sensível.

## 2. Dia a dia
| Ação | Comando |
|---|---|
| Subir | `docker compose up -d` |
| Subir com código novo | `docker compose up -d --build` |
| Ver situação | `docker compose ps` (os 8 serviços devem estar `healthy`) |
| Logs | `docker compose logs -f backend` (ou `worker-heavy`, `frontend`...) |
| Parar | `docker compose stop` |
| Apagar tudo, **inclusive o banco e os arquivos** | `docker compose down -v` |

### Portas
- Web: 3030
- API: 8030
- Postgres: 5433
- Redis: 6380

Elas foram escolhidas para não chocar com os outros projetos da máquina (mestre_erp, pokedex-tcg, smartpost). Os serviços só escutam em `127.0.0.1`.

## 3. Desenvolvimento com recarga automática
```powershell
docker compose up -d db redis
docker compose stop backend frontend   # libera 8030 e 3030, se estiverem de pé

# backend
cd backend
python -m venv venv; .\venv\Scripts\Activate
pip install -r requirements.txt -r requirements-dev.txt
copy .env.example .env   # mesmos SECRET_KEY e FIELD_ENCRYPTION_KEYS da raiz
alembic upgrade head; python -m src.cli seed
uvicorn src.main:app --reload --port 8030

# frontend (outro terminal)
cd frontend
npm ci
npm run dev
```

Workers fora do Docker: `celery -A src.workers.celery_app worker -Q light,heavy,ai --pool=solo` (no Windows, use `--pool=solo`).

### Dados de referência (Fase 2)
- **Efemérides** (`de421.bsp`, 17 MB): já vêm na imagem Docker. Fora do Docker, são baixadas no primeiro uso para `backend/data/ephemeris` (fora do Git).
- **Eventos e cidades:** o worker `light` gera o ano atual e o seguinte e carrega as ~170 mil cidades do GeoNames ao subir. Para forçar à mão:
  - `docker compose exec backend python -m src.cli events 2027 2028`
  - `docker compose exec backend python -m src.cli geonames`
  - ou os botões em Admin › Sistema › Dados de referência.
- **Previsão do tempo:** os termos da MET Norway pedem um contato no User-Agent. Ponha no `.env` da raiz, por exemplo `MET_USER_AGENT=SmartCosmos/0.2 seu-email@exemplo.com`, e rode `docker compose up -d backend`.

### Processamento de fotos (Fases 3 e 4)
- Os workers `light` e `heavy` usam uma imagem própria (`backend/Dockerfile.worker`), mais pesada; o primeiro `docker compose up -d --build` demora alguns minutos a mais.
- Fora do Docker, instale também as bibliotecas do worker no venv: `.\venv\Scripts\python -m pip install -r requirements-dev.txt` (já inclui `requirements-worker.txt`). **Não** instale o `requirements-noncommercial.txt` no venv: o `license_gate --mode commercial` da Definition of Done falharia (de propósito).
- **Modelos do GraXpert (opcional, uso pessoal):** copie os `model.onnx` da pasta de dados do GraXpert para `models/graxpert/bge/<versão>/model.onnx` (gradiente) e `models/graxpert/denoise/<versão>/model.onnx` (ruído), na raiz do projeto. A pasta `models/` não vai para o Git. Sem os modelos, as opções de IA caem no método automático e a tela avisa.
- Os arquivos enviados ficam no volume `cosmos_storage`. Para apagar tudo de uma sessão, apague a sessão (a cota volta junto).

## 4. Testes (os mesmos do CI)
- Backend: na pasta `backend`, rode `.\venv\Scripts\python -m pytest`. Os testes usam o banco do `.env` dentro de uma transação desfeita no fim e não deixam sujeira.
- Frontend: veja a Definition of Done no [CLAUDE.md](../CLAUDE.md).

## 5. Problemas comuns
| Sintoma | Causa e solução |
|---|---|
| Frame "Ilegível" | Formato que o LibRaw não lê (raro) ou arquivo corrompido na cópia do cartão. Envie de novo ou converta para DNG/FITS. |
| Empilhamento falha com "Memória insuficiente" | O `worker-heavy` tem 6 GB. Empilhe menos frames por vez ou aumente o `mem_limit` no `docker-compose.yml`. |
| `port is already allocated` | Outro container usa a porta. Rode `docker ps` e pare o outro projeto, ou troque a porta no `docker-compose.yml`. |
| Backend reinicia sem parar | `.env` sem `SECRET_KEY` ou `FIELD_ENCRYPTION_KEYS`. Veja `docker compose logs backend`. |
| Login funciona, mas a sessão some ao recarregar | O cookie de renovação só vale em `localhost`. Use http://localhost:3030, não o IP. |
| "Chave não pode ser lida" no Admin › IA | `FIELD_ENCRYPTION_KEYS` mudou. Cadastre a chave de novo. Para trocar a chave sem perder nada, ponha a nova **antes** da antiga, separadas por vírgula. |
