import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "O **modo criativo** faz peças para compartilhar e imprimir a partir de um tratamento pronto. Ele fica separado do resultado: nada aqui muda o seu empilhamento nem o seu tratamento." },
  {
    type: "table",
    caption: "O que dá para fazer",
    headers: ["Peça", "Como funciona", "Usa IA?"],
    rows: [
      ["Cartão, story, papel de parede ou pôster", "A sua foto é colocada sobre um fundo, com título e legenda", "Só se você escolher o fundo gerado por IA"],
      ["Limpar a paisagem", "Você marca fios, postes ou objetos, e só as áreas marcadas são trocadas", "Sim"],
    ],
  },
  {
    type: "steps",
    items: [
      { title: "Escolha a foto", text: "Vale uma prévia ou uma versão final da aba Tratar. A versão final tem mais resolução." },
      { title: "Monte a peça", text: "Escolha formato, estilo e, se quiser, título e legenda. O fundo em degradê não usa IA e não tem custo." },
      { title: "Limpar a paisagem", text: "Arraste sobre a foto para marcar o que sai. Marque só a paisagem, nunca o céu: até 35% da foto e 12 áreas." },
      { title: "Baixe", text: "A peça aparece no fim da página, com o selo de como foi feita." },
    ],
  },
  { type: "callout", kind: "warning", title: "A IA não redesenha o céu", text: "Modelos de imagem podem inventar crateras e estrelas. Por isso a Lua, os planetas e as estrelas vêm sempre da sua foto. Na limpeza, se a IA mexer fora das áreas marcadas, a edição é recusada." },
  { type: "callout", kind: "info", title: "Chave paga", text: "Fundo por IA e limpeza precisam de um modelo de imagem, que **não existe na chave gratuita** do Gemini. Cada imagem é cobrada na sua chave (cerca de US$ 0,03 no modelo recomendado, em 1K) e conta no teto mensal. Na limpeza, a foto é enviada ao provedor." },
];

export default blocks;
