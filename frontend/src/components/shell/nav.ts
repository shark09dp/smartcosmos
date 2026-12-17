import { URL_CHANGE_EVENT } from "@/src/hooks/useUrlTab";

/** Avisa as telas que a URL mudou (troca só de `?tab=` na mesma rota não muda o pathname). */
export function notifyUrlChange() {
  setTimeout(() => window.dispatchEvent(new CustomEvent(URL_CHANGE_EVENT)), 0);
}

export function isActive(href: string, pathname: string, tab: string | null) {
  const [path, query] = href.split("?");
  const hrefTab = new URLSearchParams(query ?? "").get("tab");
  if (path === "/") return pathname === "/";
  if (!(pathname === path || pathname.startsWith(`${path}/`))) return false;
  return hrefTab ? hrefTab === tab : tab !== "calculadora" || path !== "/equipamentos";
}
