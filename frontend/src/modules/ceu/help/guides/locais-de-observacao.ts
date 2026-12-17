import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "Os horários do Sol e da Lua e a altura dos alvos mudam com o lugar. Cadastre os locais onde você costuma fotografar." },
  {
    type: "steps",
    items: [
      { title: "Busque a cidade", text: "Digite o nome: coordenadas, altitude e fuso são preenchidos. A busca é feita no próprio SmartCosmos (lista de cidades do GeoNames), sem enviar o que você digita para fora." },
      { title: "Ou use o GPS", text: "\"Usar minha localização\" pega o ponto exato onde você está (útil no próprio local de observação)." },
      { title: "Ajuste se precisar", text: "Pode corrigir as coordenadas para o ponto exato (o mirante, não o centro da cidade). Sul e oeste são negativos." },
    ],
  },
  { type: "h", text: "Escala de Bortle" },
  { type: "p", text: "Mede o quanto o céu é escuro: **1** é céu de deserto, **4** é zona rural, **6** subúrbio, **8-9** centro de cidade. Quanto menor, mais a Via Láctea aparece. É opcional." },
  { type: "callout", kind: "tip", text: "O primeiro local vira o **padrão**: ele aparece primeiro no planejador e no calendário." },
];

export default blocks;
