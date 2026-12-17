# frontend/src/services

| Arquivo | Responsabilidade |
|---|---|
| `http.ts` | `API_URL`, token de acesso **só em memória**, `apiFetch`/`api` (renova sozinho no 401 via cookie, uma renovação por vez), `ApiError` com mensagem em português |
| `types.ts` | tipos das respostas da API |
