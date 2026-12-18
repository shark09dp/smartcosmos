import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "Empilhar é somar várias fotos do mesmo alvo para que o sinal (estrelas, nebulosa) cresça mais rápido que o ruído. Com 16 frames, o ruído cai para cerca de um quarto." },
  {
    type: "flow",
    nodes: [
      { label: "Masters", hint: "mediana dos darks, flats, flat-darks e bias" },
      { label: "Calibração", hint: "light menos dark, dividido pelo flat" },
      { label: "Pixels quentes", hint: "correção cosmética" },
      { label: "Cor", hint: "debayer Malvar-He-Cutler" },
      { label: "Alinhamento", hint: "triângulos de estrelas" },
      { label: "Integração", hint: "média com rejeição" },
      { label: "Corte das bordas" },
    ],
  },
  {
    type: "steps",
    items: [
      { title: "Escolha a calibração", text: "Marque os darks, flats e bias que quer usar. Eles precisam ser da mesma câmera e do mesmo modo (tamanho) dos lights." },
      { title: "Flat-darks", text: "Fotos com a tampa na lente, com o mesmo tempo e ISO dos flats. Se tiver, marque: eles substituem o bias na calibração dos flats (melhor em exposições de flat longas)." },
      { title: "Debayer e pixels quentes", text: "O **Malvar-He-Cutler** (padrão) reconstrói a cor com menos franjas coloridas nas estrelas que o bilinear. A **correção cosmética** troca pixels quentes isolados pelos vizinhos da mesma cor antes do alinhamento." },
      { title: "Drizzle 2x", text: "Com muitos frames e estrelas \"quadradinhas\" (pixel grande para a focal), o drizzle gera uma imagem com o dobro da resolução. Precisa de 15 ou mais frames com pequenos deslocamentos entre eles (dithering). É bem mais lento: cerca de 20 s por foto de 18 MP." },
      { title: "Rejeição", text: "Com 5 ou mais lights, cada pixel que foge muito da média (satélite, avião, raio cósmico) é ignorado. O **sigma** controla o rigor: 3 é o padrão." },
      { title: "Empilhar", text: "O trabalho roda no servidor, um por vez. Você pode sair da tela: o resultado aparece aqui quando terminar." },
      { title: "Leia o resultado", text: "**Ruído vs. 1 frame** mostra quanto o empilhamento limpou. **Não alinharam** lista frames sem estrelas em comum com a referência (nuvem, alvo diferente)." },
    ],
  },
  { type: "callout", kind: "info", text: "O resultado é salvo em FITS 32 bits (dado linear, sem stretch). A imagem que aparece na tela é só uma versão esticada para você ver. O tratamento parte do FITS." },
  { type: "faq", items: [
    { q: "Por que meu plano empilha menos frames do que enviei?", a: "Cada plano tem um limite de lights por empilhamento. Usamos os de melhor nota." },
    { q: "Posso empilhar fotos de noites diferentes?", a: "Sim. Em \"Juntar com outras noites\", marque as outras sessões do mesmo alvo. Cada noite é calibrada com os próprios darks e flats e depois tudo é alinhado e integrado junto." },
  ] },
];

export default blocks;
