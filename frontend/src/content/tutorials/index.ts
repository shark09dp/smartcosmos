/**
 * Tutoriais (Central de Tutoriais). Mesmo formato de blocos da ajuda (`HelpBlock`), com tabela e checklist para a
 * versão impressa. Índice leve; o corpo carrega só ao abrir. Novo tutorial = 1 arquivo + 1 entrada aqui.
 */
import type { HelpBlock } from "@/src/help/types";

export type TutorialCategory = "via-lactea" | "calibracao" | "tecnica" | "lua-planetas" | "eventos" | "planejamento";

export interface Tutorial {
  slug: string;
  title: string;
  summary: string;
  category: TutorialCategory;
  level: "iniciante" | "intermediario";
  minutes: number;
  equipment: string;
  body: () => Promise<{ default: HelpBlock[] }>;
}

export const CATEGORY_LABEL: Record<TutorialCategory, string> = {
  "via-lactea": "Via Láctea",
  calibracao: "Calibração",
  tecnica: "Técnica",
  "lua-planetas": "Lua e planetas",
  eventos: "Eventos",
  planejamento: "Planejamento",
};

export const TUTORIALS: Tutorial[] = [
  {
    slug: "via-lactea-tripe-fixo",
    title: "Fotografando a Via Láctea com tripé fixo",
    summary: "Do planejamento ao clique: lente clara, NPF, foco nas estrelas e a sequência para empilhar.",
    category: "via-lactea",
    level: "iniciante",
    minutes: 8,
    equipment: "Câmera com modo manual, lente grande-angular clara (14-24 mm, f/2.8 ou mais aberta), tripé",
    body: () => import("./via-lactea-tripe-fixo"),
  },
  {
    slug: "darks-flats-bias",
    title: "Darks, flats e bias em 5 minutos",
    summary: "O que cada foto de calibração corrige e como fazer cada uma sem complicação.",
    category: "calibracao",
    level: "iniciante",
    minutes: 5,
    equipment: "A mesma câmera e lente da sessão, tampa da lente, camiseta branca ou tablet",
    body: () => import("./darks-flats-bias"),
  },
  {
    slug: "foco-no-escuro",
    title: "Foco perfeito no escuro",
    summary: "Por que o infinito da lente não é confiável e como acertar o foco numa estrela em 1 minuto.",
    category: "tecnica",
    level: "iniciante",
    minutes: 4,
    equipment: "Câmera com Live View, uma estrela brilhante ou planeta",
    body: () => import("./foco-no-escuro"),
  },
  {
    slug: "lua-e-planetas",
    title: "Lua e planetas",
    summary: "Exposições curtas para a Lua, vídeo para os planetas e por que empilhar também ajuda aqui.",
    category: "lua-planetas",
    level: "iniciante",
    minutes: 6,
    equipment: "Teleobjetiva (200 mm ou mais) ou telescópio, tripé firme",
    body: () => import("./lua-e-planetas"),
  },
  {
    slug: "chuva-de-meteoros",
    title: "Fotografando uma chuva de meteoros",
    summary: "Onde apontar, quanto tempo expor e como juntar dezenas de meteoros numa foto só.",
    category: "eventos",
    level: "iniciante",
    minutes: 5,
    equipment: "Grande-angular clara, tripé, intervalômetro, baterias extras",
    body: () => import("./chuva-de-meteoros"),
  },
  {
    slug: "planejando-a-noite",
    title: "Planejando a noite com o SmartCosmos",
    summary: "Lua, crepúsculo, altura do alvo e nuvens: como ler o planejador e escolher a melhor noite.",
    category: "planejamento",
    level: "iniciante",
    minutes: 5,
    equipment: "Nenhum: só o app",
    body: () => import("./planejando-a-noite"),
  },
];

export const TUTORIAL_BY_SLUG = Object.fromEntries(TUTORIALS.map((t) => [t.slug, t]));
