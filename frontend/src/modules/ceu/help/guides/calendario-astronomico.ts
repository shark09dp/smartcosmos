import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "O calendário mostra o que acontece no céu a cada mês. Em **Destaques** ficam o que mais interessa para fotografar: Luas Novas (as noites mais escuras), chuvas de meteoros, eclipses, superluas e planetas em oposição." },
  {
    type: "faq",
    items: [
      { q: "Por que a Lua Nova é destaque?", a: "Sem Lua, o céu fica totalmente escuro: é quando a Via Láctea e as nebulosas aparecem melhor. Os dias em volta da Lua Nova também são bons." },
      { q: "O que é oposição?", a: "O planeta fica do lado oposto ao Sol: nasce ao anoitecer, passa a noite toda no céu e está no brilho máximo do ano. É a melhor época para fotografá-lo." },
      { q: "O que é o ZHR das chuvas de meteoros?", a: "A taxa ideal por hora, com céu perfeito e radiante no alto. Na prática se vê menos: abra o evento para ver a **estimativa para o seu local**." },
      { q: "Eclipse solar é perigoso?", a: "Sim. **Nunca** olhe ou aponte a câmera para o Sol sem filtro solar certificado (ISO 12312-2) na frente da lente. Eclipses lunares são seguros." },
    ],
  },
  {
    type: "steps",
    items: [
      { title: "Abra um evento", text: "Clique no evento (na grade do mês ou na lista) para ver o detalhe." },
      { title: "Veja do seu local", text: "Escolha um dos seus locais: o SmartCosmos calcula se o eclipse é visível daqui, a melhor hora da chuva de meteoros ou a altura do planeta." },
      { title: "Lembrar-me", text: "Escolha a antecedência (2 horas a 1 semana) e clique em **Lembrar-me**. O aviso aparece no **sino do topo** e, se você permitir, como notificação do navegador com a aba aberta. Ainda não enviamos e-mail." },
      { title: "Faixa do eclipse", text: "Nos eclipses solares totais e anulares, o detalhe mostra o **mapa da faixa** onde o Sol fica totalmente coberto (ou vira um anel), com o seu local marcado. É um cálculo aproximado: confira um mapa oficial antes de viajar." },
      { title: "Planeje", text: "\"Planejar sessão para este evento\" abre o planejador já com a data e o alvo certos.", href: "/planejador" },
    ],
  },
  { type: "callout", kind: "info", text: "Fases da Lua, eclipses, planetas e estações são calculados com as efemérides do JPL (DE421). Os parâmetros das chuvas de meteoros vêm da International Meteor Organization (IMO). O contorno dos continentes no mapa do eclipse é da Natural Earth (domínio público)." },
];

export default blocks;
