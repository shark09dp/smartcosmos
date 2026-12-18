/**
 * Cliente HTTP da API do SmartCosmos. O token de acesso vive só na MEMÓRIA (nunca em localStorage); a sessão é renovada
 * pelo cookie httpOnly de /auth/refresh. Use apiFetch/api SOMENTE para a nossa API (o token não pode vazar).
 */
export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8030/api/v1";
export const AUTH_EXPIRED_EVENT = "sc-auth-expired";

let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;

export function setAccessToken(token: string | null) {
  accessToken = token;
}

export function hasAccessToken() {
  return accessToken !== null;
}

/** Troca o cookie de renovação por um token de acesso novo. Uma renovação por vez (requisições paralelas esperam a mesma). */
export function refreshSession(): Promise<boolean> {
  if (refreshing) return refreshing;
  refreshing = (async () => {
    try {
      const res = await fetch(`${API_URL}/auth/refresh`, { method: "POST", credentials: "include" });
      if (!res.ok) {
        accessToken = null;
        return false;
      }
      accessToken = (await res.json()).access_token;
      return true;
    } catch {
      return false;
    } finally {
      setTimeout(() => {
        refreshing = null;
      }, 0);
    }
  })();
  return refreshing;
}

export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const send = () => {
    const headers = new Headers(init.headers || {});
    if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
    return fetch(`${API_URL}${path}`, { ...init, headers, credentials: path.startsWith("/auth/") ? "include" : init.credentials });
  };
  let res = await send();
  if (res.status === 401 && !path.startsWith("/auth/")) {
    if (await refreshSession()) res = await send();
    else if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT));
  }
  return res;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

/** Texto legível do `detail` da API: texto, lista de validação (422) ou objeto. Nunca "[object Object]". */
export function apiErrorText(detail: unknown, fallback = "Algo deu errado. Tente de novo."): string {
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((d) => (d && typeof d === "object" && "msg" in d ? String((d as { msg: unknown }).msg).replace(/^Value error,\s*/i, "") : ""))
      .filter(Boolean);
    if (msgs.length) return msgs.join("; ");
  }
  return fallback;
}

/** JSON tipado; erro da API vira ApiError com mensagem em português. */
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await apiFetch(path, init);
  } catch {
    throw new ApiError(0, "Sem conexão com o servidor. Confira se a API está no ar.");
  }
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, apiErrorText(body?.detail));
  return body as T;
}

export const json = (body: unknown) => JSON.stringify(body);

/** Endereço absoluto de um link assinado da API (`/files/<token>`), para <img> e downloads. */
export const fileUrl = (path: string | null | undefined) => (path ? `${API_URL}${path}` : "");

/**
 * Envia um arquivo cru (sem multipart) com barra de progresso. XMLHttpRequest porque o fetch não informa o progresso
 * do envio. Renova a sessão e tenta uma vez de novo se o token venceu no meio de um lote grande.
 */
export function uploadFile<T>(path: string, file: Blob, onProgress: (fraction: number) => void, signal?: AbortSignal, method: "POST" | "PUT" = "POST"): Promise<T> {
  const send = () =>
    new Promise<{ status: number; body: unknown }>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open(method, `${API_URL}${path}`);
      if (accessToken) xhr.setRequestHeader("Authorization", `Bearer ${accessToken}`);
      xhr.setRequestHeader("Content-Type", "application/octet-stream");
      xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
      xhr.onload = () => {
        let body: unknown = null;
        try {
          body = JSON.parse(xhr.responseText);
        } catch {
          body = null;
        }
        resolve({ status: xhr.status, body });
      };
      xhr.onerror = () => reject(new ApiError(0, "Sem conexão com o servidor. Confira se a API está no ar."));
      xhr.onabort = () => reject(new ApiError(0, "Envio cancelado."));
      signal?.addEventListener("abort", () => xhr.abort());
      xhr.send(file);
    });
  return (async () => {
    let res = await send();
    if (res.status === 401 && (await refreshSession())) res = await send();
    if (res.status < 200 || res.status >= 300) {
      throw new ApiError(res.status, apiErrorText((res.body as { detail?: unknown } | null)?.detail, "Não foi possível enviar o arquivo."));
    }
    return res.body as T;
  })();
}


interface UploadState {
  id: string;
  offset: number;
  size: number;
  part_bytes: number;
}

/**
 * Envio retomável: o arquivo vai em partes (8 MB). Se a conexão cair, tenta de novo do ponto onde o servidor parou;
 * se a página for recarregada, escolher o mesmo arquivo continua o envio (a identificação fica no navegador por 24 h).
 */
export async function uploadResumable<T>(sessionId: string, file: File, frameType: string, onProgress: (fraction: number) => void, signal?: AbortSignal): Promise<T> {
  const key = `sc-upload:${sessionId}:${file.name}:${file.size}:${file.lastModified}`;
  let state: UploadState | null = null;
  const saved = typeof window !== "undefined" ? window.localStorage.getItem(key) : null;
  if (saved) {
    try {
      state = await api<UploadState>(`/uploads/${saved}`);
    } catch {
      state = null;
    }
  }
  if (!state) {
    state = await api<UploadState>(`/sessions/${sessionId}/uploads`, { method: "POST", body: json({ filename: file.name, size: file.size, frame_type: frameType }) });
    window.localStorage.setItem(key, state.id);
  }
  const id = state.id;
  let offset = state.offset;
  const part = state.part_bytes || 8 * 1024 * 1024;
  let failures = 0;
  for (;;) {
    if (signal?.aborted) throw new ApiError(0, "Envio cancelado.");
    const end = Math.min(file.size, offset + part);
    try {
      const res = await uploadFile<{ done: boolean; offset: number; frame?: T }>(
        `/uploads/${id}?offset=${offset}`,
        file.slice(offset, end),
        (f) => onProgress((offset + f * (end - offset)) / file.size),
        signal,
        "PUT",
      );
      failures = 0;
      if (res.done) {
        window.localStorage.removeItem(key);
        onProgress(1);
        return res.frame as T;
      }
      offset = res.offset;
    } catch (err) {
      if (signal?.aborted || (err instanceof ApiError && err.status >= 400 && err.status !== 409 && err.status < 500)) {
        if (err instanceof ApiError && err.status === 404) window.localStorage.removeItem(key);
        throw err;
      }
      failures += 1;
      if (failures > 6) throw err;
      await new Promise((r) => setTimeout(r, Math.min(30000, 1000 * 2 ** failures)));
      offset = (await api<UploadState>(`/uploads/${id}`)).offset; // onde o servidor realmente parou
    }
  }
}

/** Baixa um arquivo da API com o token (ex.: PDF da ficha de campo) e salva com o nome dado. */
export async function downloadFile(path: string, filename: string): Promise<void> {
  const res = await apiFetch(path);
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, apiErrorText(body?.detail, "Não foi possível baixar o arquivo."));
  }
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
