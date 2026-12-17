/**
 * Ajuda dentro do app (mesmo padrão do mestre_erp). Cada módulo declara os seus guias no manifesto (`help`): o índice
 * (este tipo) é leve e carrega com o app; o corpo (`body`) só quando o guia é aberto.
 */

/** Texto simples; `**negrito**` é o único recurso de formatação. */
export type HelpBlock =
  | { type: "h"; text: string }
  | { type: "p"; text: string }
  | { type: "steps"; items: HelpStep[] }
  | { type: "callout"; kind: "info" | "tip" | "warning"; title?: string; text: string }
  | { type: "flow"; nodes: HelpFlowNode[] }
  | { type: "faq"; items: { q: string; a: string }[] }
  /** Tabela simples (ex.: ISO × abertura × exposição). A 1ª coluna é o rótulo da linha. */
  | { type: "table"; caption?: string; headers: string[]; rows: string[][] }
  /** Lista para marcar no papel (tutoriais e ficha de campo impressos). */
  | { type: "checklist"; title?: string; items: string[] };

export interface HelpStep {
  title: string;
  text: string;
  /** Tela onde o passo acontece: vira o botão "Ir para esta tela". */
  href?: string;
}

export interface HelpFlowNode {
  label: string;
  hint?: string;
  href?: string;
}

/** Onde o guia aparece no painel: rota (prefixo) e, opcionalmente, a aba (`?tab=`). O mais específico vence. */
export interface HelpContext {
  route: string;
  tab?: string;
  /** Só a própria rota. Obrigatório na página inicial `/`, senão casaria com todas as telas. */
  exact?: boolean;
}

export interface HelpGuide {
  /** Único por módulo, minúsculas com hífen. Endereço: `/ajuda/<módulo>/<slug>`. */
  slug: string;
  module: string;
  title: string;
  summary: string;
  estimatedMinutes: number;
  /** Termos que a busca reconhece além do título e do resumo (sem acento). */
  keywords: string[];
  contexts: HelpContext[];
  related?: { label: string; href: string }[];
  /** Só para o administrador da plataforma. */
  adminOnly?: boolean;
  body: () => Promise<{ default: HelpBlock[] }>;
}
