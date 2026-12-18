import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "h", text: "Modo vermelho" },
  {
    type: "p",
    text: "Seus olhos levam de 20 a 30 minutos para se adaptar ao escuro, e uma tela branca desfaz isso em segundos. O **modo vermelho** deixa tudo em vermelho sobre preto, com brilho baixo. Ligue com a tecla **R** ou com o botão da lua no topo da tela.",
  },
  { type: "callout", kind: "tip", text: "Abaixe também o brilho do celular ou do notebook ao mínimo. O modo vermelho fica salvo neste navegador." },
  { type: "h", text: "Atalhos" },
  {
    type: "faq",
    items: [
      { q: "Ctrl+K (ou ⌘K)", a: "Busca tudo: telas, guias de ajuda e ações rápidas (como ligar o modo vermelho)." },
      { q: "F1 ou Ctrl+/", a: "Abre a ajuda ao lado, com os guias da tela em que você está." },
      { q: "R", a: "Liga e desliga o modo vermelho (fora de campos de texto)." },
      { q: "Esc", a: "Fecha painéis e janelas." },
    ],
  },
  { type: "h", text: "Ajuda" },
  { type: "p", text: "O botão **?** de cada campo explica aquele dado. Listas vazias têm \"Ver como funciona\". Todos os guias ficam na página Ajuda." },
  { type: "p", text: "Não achou o guia? Escreva a dúvida com suas palavras na busca da ajuda e clique em **Perguntar ao manual**: a IA responde usando só o texto dos guias (marcado como Gerado por IA) e mostra quais guias usou." },
  { type: "p", text: "O **sino** no topo reúne os avisos: lembretes de eventos do calendário e originais arquivados pela retenção do plano." },
];

export default blocks;
