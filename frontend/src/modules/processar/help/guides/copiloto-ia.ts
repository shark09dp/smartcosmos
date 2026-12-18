import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "O **Copiloto** transforma os números da sessão num texto simples: como foi a noite, o que mais pesou no resultado e três ações para a próxima vez." },
  {
    type: "steps",
    items: [
      { title: "O que é enviado", text: "Só fatos medidos: contagem de frames, exposições, ISO, HFR, excentricidade, achados do diagnóstico, números do empilhamento e do tratamento, e os dados técnicos do kit." },
      { title: "O que NÃO é enviado", text: "Nenhuma foto, coordenada, nome de local, nome de arquivo nem número de série." },
      { title: "Como ler", text: "O texto vem marcado como **Gerado por IA**. Se algo parecer diferente do diagnóstico, vale o diagnóstico: ele é calculado, a IA só reescreve." },
    ],
  },
  { type: "callout", kind: "info", text: "Cada relatório conta na cota mensal do plano. O administrador escolhe o provedor (Gemini ou Claude) e pode desligar a IA." },
];

export default blocks;
