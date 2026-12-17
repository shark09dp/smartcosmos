import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "Uma boa foto do céu começa dias antes: escolher a noite certa vale mais que qualquer equipamento. O planejador junta tudo o que importa numa tela." },
  {
    type: "flow",
    nodes: [
      { label: "Calendário", hint: "Lua Nova, eventos", href: "/calendario" },
      { label: "Planejador", hint: "noite, alvo, kit", href: "/planejador" },
      { label: "Ficha de campo", hint: "imprimir" },
      { label: "Noite no campo", hint: "checklist" },
    ],
  },
  { type: "h", text: "O que olhar, em ordem" },
  {
    type: "steps",
    items: [
      { title: "Horas de escuro sem Lua", text: "O número mais importante. A Lua cheia clareia o céu como uma cidade pequena. **Escuro e sem Lua** acima de 3 h é uma ótima noite." },
      { title: "Altura do alvo", text: "No gráfico, o alvo precisa passar de **30°** durante a noite escura. Abaixo disso a atmosfera embaça e a poluição luminosa do horizonte aparece." },
      { title: "Configuração da câmera", text: "Com um kit escolhido, o planejador calcula exposição (NPF), ISO, número de fotos e a calibração." },
      { title: "Nuvens", text: "A previsão aparece para os próximos 9 dias. Abaixo de 20% de nuvens é céu limpo. Atenção ao aviso de orvalho." },
      { title: "Salve e imprima", text: "Salve como sessão: ela guarda o plano e o checklist, e a **ficha de campo** sai numa folha A4 para levar sem internet." },
    ],
  },
  { type: "callout", kind: "tip", text: "Use o botão de varinha ao lado do alvo para ver os **melhores alvos da noite**, já ordenados pelas horas úteis." },
];

export default blocks;
