import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "Escolha a **noite**, o **local**, o **kit** (opcional) e o **alvo** (opcional) e clique em **Calcular a noite**. Sem alvo, o planejador mostra a Lua e o núcleo da Via Láctea." },
  {
    type: "faq",
    items: [
      { q: "Avaliação da noite", a: "Excelente: 4 h ou mais de céu escuro sem Lua. Boa: 2 h ou mais. Regular: 1 h ou um pouco de escuro com Lua fraca. Ruim: Lua no céu a noite toda (bom para fotografar a própria Lua)." },
      { q: "Céu escuro × crepúsculo", a: "O céu só fica totalmente escuro quando o Sol está mais de 18° abaixo do horizonte (fim do crepúsculo astronômico). No gráfico, a faixa mais escura é a noite de verdade." },
      { q: "Por que 30° de altura?", a: "Perto do horizonte a luz atravessa muito mais ar: embaça, perde contraste e pega a poluição luminosa das cidades. Acima de 30° o resultado melhora muito." },
      { q: "De onde vêm exposição e ISO?", a: "Do seu kit: a exposição sai da NPF (tripé fixo) ou de um ponto de partida para montagens que acompanham o céu; o ISO do campo \"ISO ideal\" da câmera ou 1600. O número de fotos busca um bom tempo total para empilhar." },
      { q: "Previsão de nuvens", a: "Da MET Norway, para os próximos 9 dias, hora a hora. Abaixo de 20% de nuvens é céu limpo. O aviso de orvalho aparece quando a temperatura chega perto do ponto de orvalho." },
    ],
  },
  { type: "callout", kind: "tip", text: "O botão de varinha, ao lado do alvo, ordena todo o catálogo pelas horas úteis da noite: ótimo para descobrir o que fotografar." },
  { type: "callout", kind: "info", title: "Alvo fora do catálogo", text: "O botão de mira, ao lado do alvo, abre **Meus alvos**: cadastre qualquer objeto pelas coordenadas (RA e Dec), como um cometa ou uma galáxia fraca. Ele entra na lista de alvos, nas sugestões da noite e no plate solving do tratamento." },
  { type: "p", text: "Gostou do plano? **Salvar como sessão** guarda tudo, cria o checklist e prepara a ficha de campo." },
];

export default blocks;
