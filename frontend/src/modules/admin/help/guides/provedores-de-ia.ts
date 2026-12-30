import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "O Copiloto usa **uma chave por provedor, do sistema**, cadastrada aqui. Os usuários nunca informam chave própria." },
  {
    type: "steps",
    items: [
      { title: "Cadastre a chave", text: "No card do provedor, cole a chave e clique em **Salvar chave**. Ela é guardada criptografada e nunca mais aparece: só os 4 últimos caracteres." },
      { title: "Teste a conexão", text: "**Testar conexão** lista os modelos que a chave enxerga, sem gastar tokens." },
      { title: "Configuração recomendada", text: "Testa de verdade os modelos preferidos com uma pergunta mínima, liga o provedor e preenche o roteamento. O modelo preferido entra mesmo se estiver ocupado naquele instante, desde que a reserva tenha respondido. **Testar modelos** faz só o teste e mostra a situação de cada um: funcionando, ocupado ou sem cota." },
      { title: "Ligue o provedor", text: "Com a chave testada, marque **Ligado**. Opcional: um teto de gasto mensal em US$." },
      { title: "Escolha os modelos", text: "Na tabela **Roteamento**, escolha provedor e modelo para cada tarefa em cada plano, e uma reserva para quando o principal falhar." },
    ],
  },
  {
    type: "callout",
    kind: "warning",
    title: "Gemini gratuito",
    text: "No plano gratuito do Gemini o Google pode usar os textos enviados para treinar modelos e revisá-los por pessoas. Por isso o SmartCosmos envia só métricas nas tarefas de texto. A foto só vai, reduzida e sem GPS nem número de série, quando você clica em **Avaliar com IA** ou usa a limpeza do modo criativo. Antes de abrir o sistema a outras pessoas, use plano pago (backlog BL-002); no modo comercial o sistema exige isso.",
  },
  {
    type: "faq",
    items: [
      { q: "Como sei se a chave é gratuita?", a: "O teste de modelos descobre pelo tipo de cota que o Google informa e mostra **Plano gratuito** no card. Na chave gratuita, alguns modelos (como os de imagem) não têm cota." },
      { q: "Modelos de imagem", a: "Servem só para a tarefa **Modo criativo** e precisam de chave paga. Depois do upgrade no Google AI Studio, clique em **Configuração recomendada** de novo: o sistema percebe a mudança e preenche a linha. Eles não são testados, porque cada teste geraria uma imagem cobrada. Defina antes um teto mensal." },
      { q: "Preços e teto", a: "Informe o preço de cada modelo (US$ por milhão de tokens de entrada e de saída) para o custo estimado do mês e o teto funcionarem. Sem preço, o uso é registrado com custo zero." },
      { q: "Interruptor geral", a: "Desligar a IA suspende o Copiloto para todos, sem apagar chaves nem configurações." },
      { q: "Trocar ou remover a chave", a: "Cole uma nova chave (substitui a anterior) ou use **Remover chave** (o provedor é desligado)." },
    ],
  },
];

export default blocks;
