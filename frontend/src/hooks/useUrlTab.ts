"use client";

/**
 * Aba na URL (`?tab=`), para links profundos e para a ajuda saber a aba atual. Lê window.location (sem useSearchParams,
 * que exigiria Suspense no build) e reage a voltar/avançar e a links do menu para a mesma rota.
 */
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

export const URL_CHANGE_EVENT = "sc-url-change";

export function readTab(): string | null {
  if (typeof window === "undefined") return null;
  return new URLSearchParams(window.location.search).get("tab");
}

export function useCurrentTab(): string | null {
  const pathname = usePathname();
  const [tab, setTab] = useState<string | null>(null);
  useEffect(() => {
    const sync = () => setTab(readTab());
    sync();
    window.addEventListener("popstate", sync);
    window.addEventListener(URL_CHANGE_EVENT, sync);
    return () => {
      window.removeEventListener("popstate", sync);
      window.removeEventListener(URL_CHANGE_EVENT, sync);
    };
  }, [pathname]);
  return tab;
}

export function useUrlTab<T extends string>(allowed: readonly T[], fallback: T): [T, (t: T) => void] {
  const current = useCurrentTab();
  const value = (allowed as readonly string[]).includes(current ?? "") ? (current as T) : fallback;
  const set = useCallback((t: T) => {
    const url = new URL(window.location.href);
    url.searchParams.set("tab", t);
    window.history.replaceState(window.history.state, "", url);
    window.dispatchEvent(new CustomEvent(URL_CHANGE_EVENT));
  }, []);
  return [value, set];
}
