/**
 * "Pergunte ao manual": escolhe os guias mais ligados à pergunta (no navegador, sem IA) e manda só esses trechos
 * para a API. A IA responde com base neles; o que não estiver no manual, ela diz que não sabe.
 */
import { normalize } from "./search";
import type { HelpBlock, HelpGuide } from "./types";

const STOP = new Set(
  "a o as os um uma uns umas de da do das dos em no na nos nas por para pra com sem que e ou se como qual quais quando onde porque por que meu minha meus minhas eu voce isso esta este essa esse e é ser ter tem ao aos à às mais menos muito pouco ja já nao não sim faco faço fazer posso pode".split(" "),
);

export function blocksToText(blocks: HelpBlock[]): string {
  const strip = (s: string) => s.replace(/\*\*/g, "");
  return blocks
    .map((b) => {
      switch (b.type) {
        case "h":
          return `\n${strip(b.text)}:`;
        case "p":
          return strip(b.text);
        case "callout":
          return `${b.title ? strip(b.title) + ": " : ""}${strip(b.text)}`;
        case "steps":
          return b.items.map((s, i) => `${i + 1}. ${strip(s.title)}: ${strip(s.text)}`).join("\n");
        case "flow":
          return b.nodes.map((n) => `${n.label}${n.hint ? ` (${n.hint})` : ""}`).join(" → ");
        case "faq":
          return b.items.map((f) => `P: ${strip(f.q)} R: ${strip(f.a)}`).join("\n");
        case "table":
          return [b.caption ?? "", b.headers.join(" | "), ...b.rows.map((r) => r.join(" | "))].filter(Boolean).join("\n");
        case "checklist":
          return `${b.title ?? ""}\n${b.items.map((i) => `- ${i}`).join("\n")}`;
      }
    })
    .join("\n")
    .trim();
}

const words = (s: string) => normalize(s).split(/[^a-z0-9]+/).filter((w) => w.length > 2 && !STOP.has(w));

/** Os até `n` guias com mais palavras da pergunta (título e palavras-chave pesam mais que o corpo). */
export async function guidesForQuestion(guides: HelpGuide[], question: string, n = 3) {
  const q = [...new Set(words(question))];
  if (!q.length) return [];
  const scored = await Promise.all(
    guides.map(async (g) => {
      const text = blocksToText((await g.body()).default);
      const head = normalize(`${g.title} ${g.keywords.join(" ")} ${g.summary}`);
      const body = normalize(text);
      // Casa também prefixos (gradiente/gradientes, empilhar/empilhamento).
      const score = q.reduce((acc, w) => {
        const stem = w.length > 5 ? w.slice(0, -2) : w;
        return acc + (head.includes(stem) ? 3 : 0) + (body.includes(stem) ? 1 : 0);
      }, 0);
      return { g, text, score };
    }),
  );
  return scored
    .filter((x) => x.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, n)
    .map((x) => ({ id: `${x.g.module}/${x.g.slug}`, title: x.g.title, text: x.text.slice(0, 6000), guide: x.g }));
}

/** Registra que o guia foi aberto (só o id do guia). Falha em silêncio: métrica não pode atrapalhar a ajuda. */
export function recordGuideView(guide: HelpGuide, source: "f1" | "page" | "tour" | "ask" | "link" = "f1") {
  import("@/src/services/http")
    .then(({ api }) => api("/help/views", { method: "POST", body: JSON.stringify({ guide_id: `${guide.module}/${guide.slug}`, source }) }))
    .catch(() => null);
}
