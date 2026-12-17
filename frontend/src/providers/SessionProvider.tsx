"use client";

/** Sessão: restaura pelo cookie de renovação ao abrir o app, expõe o usuário (`me`) e o sair. */
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { AUTH_EXPIRED_EVENT, api, apiFetch, refreshSession, setAccessToken } from "@/src/services/http";
import type { Me } from "@/src/services/types";

interface SessionApi {
  me: Me | null;
  status: "loading" | "authenticated" | "anonymous";
  signIn: (accessToken: string) => Promise<void>;
  signOut: () => Promise<void>;
  reload: () => Promise<void>;
}

const Ctx = createContext<SessionApi | null>(null);

export function useSession() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useSession fora do SessionProvider");
  return ctx;
}

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [status, setStatus] = useState<SessionApi["status"]>("loading");

  const reload = useCallback(async () => {
    try {
      setMe(await api<Me>("/me"));
      setStatus("authenticated");
    } catch {
      setMe(null);
      setStatus("anonymous");
    }
  }, []);

  useEffect(() => {
    (async () => {
      if (await refreshSession()) await reload();
      else setStatus("anonymous");
    })();
    const expired = () => {
      setAccessToken(null);
      setMe(null);
      setStatus("anonymous");
    };
    window.addEventListener(AUTH_EXPIRED_EVENT, expired);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, expired);
  }, [reload]);

  const signIn = useCallback(
    async (token: string) => {
      setAccessToken(token);
      await reload();
    },
    [reload],
  );

  const signOut = useCallback(async () => {
    await apiFetch("/auth/logout", { method: "POST" }).catch(() => undefined);
    setAccessToken(null);
    setMe(null);
    setStatus("anonymous");
  }, []);

  return <Ctx.Provider value={{ me, status, signIn, signOut, reload }}>{children}</Ctx.Provider>;
}
