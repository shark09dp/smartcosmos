# frontend/src/services

| Arquivo | Responsabilidade |
|---|---|
| `http.ts` | `API_URL`, token de acesso **só em memória**, `apiFetch`/`api` (renova sozinho no 401 via cookie, uma renovação por vez), `ApiError` com mensagem em português, `uploadFile` (envio cru com progresso, via XHR) e `fileUrl` (links assinados `/files/...`) |
| `types.ts` | tipos das respostas da API |
