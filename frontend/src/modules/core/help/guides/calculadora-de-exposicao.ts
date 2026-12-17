import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "A Terra gira: com a câmera parada num tripé, as estrelas se movem no sensor. Passou de um certo tempo, elas deixam de ser pontos e viram **risquinhos**. A calculadora diz esse tempo máximo para o seu kit." },
  { type: "h", text: "As três respostas" },
  {
    type: "faq",
    items: [
      { q: "Regra dos 500", a: "500 ÷ (focal × fator de corte). Antiga, pensada para filme. Em câmeras modernas, com pixels pequenos, costuma deixar as estrelas levemente riscadas quando ampliadas." },
      { q: "NPF simplificada (recomendada)", a: "(35 × f/ + 30 × pixel em µm) ÷ focal. Leva em conta a abertura e o tamanho do pixel. É o ponto de partida que recomendamos." },
      { q: "NPF completa (rigorosa)", a: "Fórmula completa, para estrelas perfeitamente pontuais. Depende da **declinação** do alvo: perto do equador celeste (Órion, por exemplo) o tempo é menor; perto do polo sul celeste pode ser maior." },
    ],
  },
  {
    type: "callout",
    kind: "tip",
    title: "Confira na prática",
    text: "Faça uma foto com o tempo recomendado, amplie a 100% na tela da câmera e olhe as estrelas dos cantos. Redondas? Ótimo. Ovais? Diminua 2 ou 3 segundos.",
  },
  {
    type: "p",
    text: "Com montagem que **acompanha o céu** (rastreador ou equatorial), o limite deixa de ser estas fórmulas e passa a ser a qualidade do alinhamento polar: teste tempos crescentes (30, 60, 120 s).",
  },
  { type: "h", text: "Campo de visão e escala" },
  { type: "p", text: "A calculadora também mostra o **campo de visão** (quantos graus do céu cabem na foto: a Lua cheia tem cerca de 0,5°) e a **escala** em segundos de arco por pixel." },
];

export default blocks;
