import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "Meteoros são imprevisíveis: a técnica é **deixar a câmera disparando a noite toda** e depois juntar os quadros que pegaram algum. O calendário mostra o pico e, no detalhe do evento, a melhor hora no seu local." },
  { type: "h", text: "ZHR não é o que você vai ver" },
  { type: "p", text: "O **ZHR** é a taxa ideal (radiante no zênite, céu perfeito). Na prática se vê bem menos: com o radiante a 30° de altura, cerca de metade; com Lua forte, menos ainda. O SmartCosmos mostra uma estimativa realista para o seu local." },
  {
    type: "steps",
    items: [
      { title: "Lente bem aberta e grande-angular", text: "14 a 24 mm, f/2.8 ou mais aberta: cobre mais céu e pega meteoros fracos." },
      { title: "Onde apontar", text: "Não aponte direto para o radiante: aponte a **40-60° dele**, para o meteoro aparecer comprido. Inclua um pouco de paisagem." },
      { title: "Exposição", text: "Use o tempo da NPF (tripé fixo), ISO 3200 a 6400. Intervalo de 1 s entre fotos." },
      { title: "Horas de disparo", text: "Programe o intervalômetro para centenas de fotos. Bateria extra e aquecedor de lente são obrigatórios." },
      { title: "Depois", text: "Separe os quadros com meteoros, alinhe pelas estrelas e junte numa foto só (\"composição\")." },
    ],
  },
  { type: "checklist", title: "Para a noite do pico", items: ["Baterias extras (ou bateria externa)", "Cartão grande e vazio", "Intervalômetro programado", "Aquecedor de lente", "Cadeira e cobertor", "Local escuro com o céu do radiante livre"] },
  { type: "callout", kind: "info", text: "As melhores horas costumam ser depois da meia-noite, quando o seu lado da Terra está \"de frente\" para a direção do movimento da Terra." },
];

export default blocks;
