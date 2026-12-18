import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "Uma **sessão** é uma noite planejada. Ela guarda um retrato do plano (horários, Lua, configuração da câmera), um **checklist** de campo e suas **notas**." },
  {
    type: "steps",
    items: [
      { title: "Checklist", text: "Marque os itens enquanto arruma a mochila: cada clique já fica salvo." },
      { title: "Ficha de campo", text: "O botão **Ficha de campo** abre uma folha A4 com horários, configuração, passo a passo, calibração e checklist. Use **Imprimir** e, se quiser PDF, escolha \"Salvar como PDF\" na janela de impressão." },
      { title: "Recalcular", text: "Trocou a lente do kit ou mudou o local? **Recalcular** refaz o plano com os dados atuais." },
      { title: "Depois da noite", text: "Mude a situação para **Realizada** e anote o que funcionou. Depois, em **Fotos da noite**, envie os arquivos para esta mesma sessão: o diagnóstico usa o kit e o plano dela.", href: "/processar" },
    ],
  },
  { type: "callout", kind: "info", text: "A impressão sai em fundo branco e tinta econômica, mesmo que você esteja no modo escuro ou vermelho." },
];

export default blocks;
