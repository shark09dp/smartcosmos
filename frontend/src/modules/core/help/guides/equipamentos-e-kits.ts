import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "Cada equipamento é cadastrado uma vez. Depois você combina as peças em **kits** (por exemplo, \"Via Láctea com tripé\" e \"Deep sky com rastreador\")." },
  { type: "h", text: "Os tipos de equipamento" },
  {
    type: "faq",
    items: [
      { q: "Câmera", a: "Tamanho do sensor (mm) e resolução (pixels). O **tamanho do pixel** é calculado sozinho; corrija se o fabricante informar outro valor. Escolha o modelo no catálogo para não digitar nada." },
      { q: "Ótica: lente ou telescópio", a: "Lente: distância focal (mm) e abertura máxima (f/). Telescópio: abertura (mm), focal (mm) e o fator de redutor/barlow (0,8x, 2x...): a focal e o f/ efetivos são calculados." },
      { q: "Montagem", a: "**Tripé fixo** (o céu gira e as estrelas riscam depois de alguns segundos), **rastreador** ou **equatorial** (acompanham o céu e permitem exposições longas) ou **altazimutal GoTo** (acompanha, mas gira o campo)." },
      { q: "Filtro", a: "Tipo (anti-poluição, dual band, banda estreita, lunar, solar...) e tamanho. Serve para o planejador e para o diagnóstico das fotos." },
    ],
  },
  {
    type: "callout",
    kind: "warning",
    title: "Sol: só com filtro solar certificado",
    text: "Nunca aponte câmera, lente ou telescópio para o Sol sem um filtro solar próprio, preso na FRENTE do equipamento. Filtro de ocular e filtros comuns não protegem: o dano aos olhos é imediato e permanente.",
  },
  {
    type: "steps",
    items: [
      { title: "Novo equipamento", text: "Escolha a aba do tipo, clique em **Novo equipamento**, preencha e salve.", href: "/equipamentos" },
      { title: "Novo kit", text: "Na aba Kits, clique em **Novo kit** e escolha câmera e ótica (montagem e filtro são opcionais).", href: "/equipamentos?tab=kits" },
      { title: "Excluir", text: "Um equipamento que está num kit não pode ser excluído: tire-o do kit (ou exclua o kit) antes." },
    ],
  },
];

export default blocks;
