import type { HelpGuide } from "./types";

export const normalize = (s: string) =>
  s
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase();

/** Todas as palavras precisam casar. Peso: título 6, palavras-chave 4, resumo 2. */
export function searchGuides(guides: HelpGuide[], query: string): HelpGuide[] {
  const words = normalize(query).split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const out: { g: HelpGuide; score: number }[] = [];
  for (const g of guides) {
    const title = normalize(g.title);
    const kw = normalize(g.keywords.join(" "));
    const summary = normalize(g.summary);
    let score = 0;
    let all = true;
    for (const w of words) {
      const s = (title.includes(w) ? 6 : 0) + (kw.includes(w) ? 4 : 0) + (summary.includes(w) ? 2 : 0);
      if (!s) {
        all = false;
        break;
      }
      score += s;
    }
    if (all) out.push({ g, score });
  }
  return out.sort((a, b) => b.score - a.score).map((x) => x.g);
}
