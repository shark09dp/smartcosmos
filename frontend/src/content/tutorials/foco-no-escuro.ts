import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "Foco errado é o erro nº 1 de quem começa: as estrelas saem grandes e moles e nenhum processamento resolve. O símbolo de infinito (∞) da lente **não** é o foco exato: muitas lentes passam do infinito de propósito (por causa da temperatura)." },
  {
    type: "steps",
    items: [
      { title: "Escolha uma estrela brilhante", text: "Ou um planeta, ou uma luz distante no horizonte (mais de 1 km). Coloque no centro do quadro." },
      { title: "Live View com zoom máximo", text: "Ligue o Live View, use o zoom de 10x ou mais em cima da estrela. Se não aparecer nada, suba o ISO só para focar." },
      { title: "Gire devagar", text: "Gire o anel de foco até a estrela virar **o menor ponto possível**. Passe do ponto e volte, para ter certeza." },
      { title: "Prenda o anel", text: "Um pedaço de fita crepe no anel evita que ele mude ao encostar. Confira de novo a cada hora: a temperatura muda o foco." },
      { title: "Confirme na foto", text: "Faça uma foto de teste e amplie a 100%: as estrelas fracas devem aparecer como pontos nítidos." },
    ],
  },
  { type: "callout", kind: "tip", title: "Máscara de Bahtinov", text: "Com telescópio ou teleobjetiva, uma máscara de Bahtinov (peça de plástico barata) mostra três raios na estrela: o foco está certo quando o raio do meio fica exatamente no centro." },
  { type: "callout", kind: "info", text: "Faça o foco no começo da noite, já no escuro, com a câmera na temperatura do ambiente." },
];

export default blocks;
