import type { HelpGuide } from "@/src/help/types";

export const help: HelpGuide[] = [
  {
    slug: "usuarios-e-planos",
    module: "admin",
    title: "Usuários, planos e cotas",
    summary: "Trocar o plano de alguém, desativar acesso e ajustar os limites de cada plano (valem na hora).",
    estimatedMinutes: 3,
    keywords: ["usuario", "plano", "cota", "limite", "desativar", "superadmin", "free", "pro", "personal"],
    contexts: [{ route: "/admin/usuarios" }, { route: "/admin/planos" }],
    adminOnly: true,
    body: () => import("./guides/usuarios-e-planos"),
  },
  {
    slug: "provedores-de-ia",
    module: "admin",
    title: "Provedores de IA (Gemini e Claude)",
    summary: "Cadastrar a chave, testar a conexão, escolher o modelo por tarefa e plano, reserva e teto de gasto.",
    estimatedMinutes: 5,
    keywords: ["ia", "gemini", "claude", "anthropic", "chave", "api key", "modelo", "copiloto", "custo", "teto", "roteamento"],
    contexts: [{ route: "/admin/ia" }],
    adminOnly: true,
    body: () => import("./guides/provedores-de-ia"),
  },
  {
    slug: "sistema-e-filas",
    module: "admin",
    title: "Sistema e filas de processamento",
    summary: "Conferir banco, fila e os três workers (leve, pesado e IA), os dados de referência e o modo de licenciamento.",
    estimatedMinutes: 2,
    keywords: ["fila", "worker", "celery", "redis", "saude", "sistema", "licenca", "modo comercial", "modo pessoal", "eventos", "cidades", "geonames", "dados de referencia"],
    contexts: [{ route: "/admin/sistema" }],
    adminOnly: true,
    body: () => import("./guides/sistema-e-filas"),
  },
];
