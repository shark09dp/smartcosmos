import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "O processamento pesado roda fora da API, em filas, para a interface nunca travar." },
  {
    type: "flow",
    nodes: [
      { label: "API", hint: "recebe o pedido" },
      { label: "Fila (Redis)", hint: "guarda a tarefa" },
      { label: "Worker", hint: "leve, pesado ou IA" },
    ],
  },
  {
    type: "faq",
    items: [
      { q: "Worker leve (light)", a: "Leitura de EXIF, miniaturas e nota de qualidade de cada foto. Várias tarefas ao mesmo tempo." },
      { q: "Worker pesado (heavy)", a: "Empilhamento e tratamento em alta resolução. Uma tarefa por vez, com memória limitada." },
      { q: "Worker de IA (ai)", a: "Chamadas ao Gemini ou ao Claude." },
      { q: "Testar filas", a: "Envia uma tarefa de teste para cada fila e mostra quem respondeu. Se uma não responder, confira `docker compose ps`." },
      { q: "Dados de referência", a: "Eventos astronômicos por ano e as cidades do GeoNames. O worker leve gera o que falta ao subir e todo dia 1. **Recarregar cidades** baixa o arquivo do GeoNames de novo; **Recalcular ano** refaz os eventos de um ano (as sessões ligadas a eventos continuam valendo)." },
      { q: "Modo de licenciamento", a: "**personal**: uso pessoal, libera componentes de uso não comercial. **commercial**: obrigatório antes de abrir para outras pessoas (backlog BL-001)." },
    ],
  },
];

export default blocks;
