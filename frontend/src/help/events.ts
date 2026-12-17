/** Abre o painel de ajuda de qualquer lugar (botão, "?" de campo, lista vazia, Ctrl+K). `guide` = "<módulo>/<slug>". */
export const OPEN_HELP_EVENT = "sc-open-help";

export function openHelp(guide?: string) {
  if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent(OPEN_HELP_EVENT, { detail: { guide } }));
}
