import type { HelpGuide } from "./types";

export function guideHref(g: Pick<HelpGuide, "module" | "slug">) {
  return `/ajuda/${g.module}/${g.slug}`;
}

export function findGuide(guides: HelpGuide[], id: string): HelpGuide | undefined {
  const [module, slug] = id.split("/");
  return guides.find((g) => g.module === module && g.slug === slug);
}

/** Guias ligados à tela atual, do contexto mais específico (rota mais longa, com aba) para o mais geral. */
export function guidesForContext(guides: HelpGuide[], pathname: string, tab: string | null): HelpGuide[] {
  const scored: { g: HelpGuide; score: number }[] = [];
  for (const g of guides) {
    let best = -1;
    for (const c of g.contexts) {
      const match = c.exact ? pathname === c.route : pathname === c.route || pathname.startsWith(c.route === "/" ? "/" : `${c.route}/`);
      if (!match || (c.tab && c.tab !== tab)) continue;
      best = Math.max(best, c.route.length * 2 + (c.tab ? 1 : 0));
    }
    if (best >= 0) scored.push({ g, score: best });
  }
  return scored.sort((a, b) => b.score - a.score).map((x) => x.g);
}
