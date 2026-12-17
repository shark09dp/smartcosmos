import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "As fotos do céu (**lights**) carregam defeitos da câmera e da lente: pontinhos quentes, cantos escuros, poeira no sensor. As fotos de **calibração** registram só esses defeitos, e o empilhamento os subtrai. São rápidas e fazem muita diferença." },
  {
    type: "table",
    headers: ["Tipo", "O que corrige", "Como fazer", "Quantas"],
    rows: [
      ["Darks", "Ruído térmico e pixels quentes (pontinhos coloridos)", "**Tampa na lente**, mesmo ISO, exposição e temperatura das lights", "15 a 20"],
      ["Flats", "Cantos escuros (vinheta) e sombras de poeira", "Luz uniforme na frente da lente, **mesmo foco e abertura**, modo Av", "20 a 30"],
      ["Bias", "Ruído de leitura do sensor", "Tampa na lente, ISO das lights, **menor tempo possível**", "30 a 50"],
    ],
  },
  { type: "h", text: "Darks (no fim da sessão)" },
  { type: "p", text: "Ainda no campo, com a câmera na mesma temperatura: coloque a tampa (e cubra o visor), mantenha ISO e exposição e dispare a sequência. Darks feitos em casa, com outra temperatura, funcionam pior." },
  { type: "h", text: "Flats (antes de mexer no foco)" },
  {
    type: "steps",
    items: [
      { title: "Não mexa na lente", text: "Mesmo foco e mesma abertura das lights. Se mexer, os flats deixam de valer." },
      { title: "Luz uniforme", text: "Estique uma **camiseta branca** na frente da lente e aponte para o céu claro do amanhecer, ou use um tablet com a tela branca no brilho máximo." },
      { title: "Exposição automática", text: "Modo **Av** (prioridade de abertura): a câmera acerta o tempo. O histograma deve ficar no meio." },
    ],
  },
  { type: "h", text: "Bias (pode ser em casa)" },
  { type: "p", text: "Tampa na lente, ISO das lights e o tempo mais curto que a câmera permite (1/4000 ou 1/8000 s). Como não depende de temperatura, uma biblioteca de bias serve para várias sessões." },
  { type: "checklist", title: "Antes de guardar a câmera", items: ["Darks com a tampa (mesmo ISO e exposição)", "Flats sem mexer no foco", "Bias (agora ou em casa)", "Anotar ISO, exposição e temperatura"] },
  { type: "callout", kind: "tip", text: "Sem tempo? Faça pelo menos os **darks**. Câmeras modernas sem modificação têm pouca vinheta em f/2.8 ou mais fechado." },
];

export default blocks;
