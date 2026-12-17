import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "A Lua e os planetas são brilhantes: o problema não é falta de luz, e sim **turbulência do ar** e **tamanho na foto**. Exposições curtas, focal longa e muitas fotos para empilhar resolvem." },
  { type: "h", text: "Lua" },
  {
    type: "table",
    headers: ["Fase", "ISO", "Abertura", "Exposição"],
    rows: [
      ["Lua Cheia", "100", "f/8", "1/250 a 1/500 s"],
      ["Quartos (crescente/minguante)", "100-200", "f/8", "1/125 a 1/250 s"],
      ["Crescente fina", "200-400", "f/5.6", "1/30 a 1/60 s"],
    ],
  },
  {
    type: "steps",
    items: [
      { title: "Prefira os quartos", text: "Na Lua cheia a luz bate de frente e as crateras somem. Perto do **terminador** (a borda entre claro e escuro) o relevo aparece." },
      { title: "Foco e disparo", text: "Foco manual com zoom no Live View na borda da Lua. Use disparador ou temporizador de 2 s para não tremer." },
      { title: "Muitas fotos", text: "Faça 30 a 100 fotos rápidas (ou um vídeo curto). O empilhamento escolhe as mais nítidas e reduz o ruído." },
    ],
  },
  { type: "h", text: "Planetas" },
  { type: "p", text: "Júpiter, Saturno e Marte são pequenos: precisam de **telescópio** (1000 mm ou mais) e, de preferência, barlow. Grave **vídeo de 60 a 120 s** e empilhe os melhores quadros. Fotografe quando o planeta estiver mais alto (veja a oposição no calendário)." },
  { type: "callout", kind: "tip", text: "Conjunções (planetas perto da Lua ou um do outro) ficam lindas com lentes de 50 a 200 mm e um primeiro plano, sem precisar de telescópio." },
];

export default blocks;
