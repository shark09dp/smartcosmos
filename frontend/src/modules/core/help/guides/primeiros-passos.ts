import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  {
    type: "p",
    text: "O SmartCosmos acompanha a sua astrofotografia do começo ao fim: **planejar** a noite, **fotografar** com os ajustes certos, **empilhar e tratar** as fotos e **aprender** com o resultado. Esta primeira versão cuida da base: você e o seu equipamento.",
  },
  {
    type: "flow",
    nodes: [
      { label: "Equipamentos", hint: "câmera, lente, montagem", href: "/equipamentos" },
      { label: "Kit", hint: "a combinação que vai a campo", href: "/equipamentos?tab=kits" },
      { label: "Calculadora", hint: "tempo máximo de exposição", href: "/equipamentos?tab=calculadora" },
    ],
  },
  {
    type: "steps",
    items: [
      { title: "Cadastre a sua câmera", text: "Em Equipamentos, aba Câmeras, clique em **Novo equipamento** e escolha o modelo no catálogo: sensor e pixel são preenchidos sozinhos.", href: "/equipamentos" },
      { title: "Cadastre a lente ou o telescópio", text: "Na aba Óticas informe a distância focal e a abertura (o número f/).", href: "/equipamentos?tab=oticas" },
      { title: "Monte um kit", text: "Na aba Kits junte câmera + ótica (+ montagem e filtro, se tiver). O kit é o que o planejador e a calculadora usam.", href: "/equipamentos?tab=kits" },
      { title: "Descubra o tempo máximo de exposição", text: "Na aba Calculadora escolha o kit: você vê a regra dos 500 e a NPF.", href: "/equipamentos?tab=calculadora" },
    ],
  },
  {
    type: "callout",
    kind: "tip",
    title: "Em campo, à noite",
    text: "Ligue o **modo vermelho** (tecla R ou o botão da lua no topo): a tela fica só em vermelho e os seus olhos continuam adaptados ao escuro.",
  },
  {
    type: "callout",
    kind: "info",
    title: "O que vem a seguir",
    text: "Calendário astronômico, planejador de sessão com ficha de campo para imprimir, envio das fotos com diagnóstico de cada frame, empilhamento e o Copiloto de IA. Cada parte chega numa fase do projeto.",
  },
];

export default blocks;
