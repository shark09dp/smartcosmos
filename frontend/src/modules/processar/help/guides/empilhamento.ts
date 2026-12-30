import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "Empilhar é somar várias fotos do mesmo alvo para que o sinal (estrelas, nebulosa) cresça mais rápido que o ruído. Com 16 frames, o ruído cai para cerca de um quarto." },
  { type: "callout", kind: "tip", title: "Lua, planeta ou céu profundo?", text: "Antes de iniciar, o quadro **Antes de empilhar** diz qual método combina com as suas fotos, quantas entram e o que pode dar errado. Você pode trocar o método." },
  {
    type: "table",
    caption: "Os métodos",
    headers: ["Método", "Como alinha", "Para quê"],
    rows: [
      ["Lua", "Pelo disco e por regiões da superfície; usa só as fotos mais nítidas de uma mesma exposição", "Lua inteira no quadro"],
      ["Céu profundo", "Pelas estrelas", "Nebulosas, galáxias, aglomerados, Via Láctea"],
      ["Mosaico da Lua", "Encaixa partes diferentes da Lua pelos detalhes da superfície e iguala o brilho", "Lua maior que o quadro, fotografada em pedaços"],
      ["Vídeo ou planeta", "Mede todos os quadros, fica com os mais nítidos (30% é o padrão) e alinha pelo planeta", "Júpiter, Saturno, Marte, Vênus e closes da Lua em vídeo"],
      ["Melhor foto", "Não empilha: escolhe a melhor foto e deixa pronta para tratar", "Quando o empilhamento não ajuda"],
    ],
  },
  { type: "callout", kind: "tip", title: "Como fotografar para o mosaico", text: "Cubra **todos os lados** da Lua, com pelo menos 30% de sobreposição entre uma foto e a vizinha, e a mesma exposição em todas. Se todas cortarem o mesmo lado, o mosaico não ganha área e o sistema usa a melhor foto." },
  { type: "callout", kind: "tip", title: "Como gravar um planeta", text: "Grave de 1 a 3 minutos (Júpiter gira rápido: não passe de 2), de preferência em **SER** ou **AVI** sem compressão, com exposição curta e o planeta sem estourar. MP4 e MOV funcionam, mas a compressão apaga detalhe fino." },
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
  { type: "callout", kind: "info", title: "Nunca pior que a foto sozinha", text: "No fim, o SmartCosmos compara o empilhamento com a melhor foto (ruído, detalhe e quantas alinharam). Se o empilhamento perder ou falhar, a melhor foto vira a base do tratamento, e a tela explica o motivo." },
  { type: "faq", items: [
    { q: "Por que a Lua não usou todas as minhas fotos?", a: "Exposições diferentes não se misturam, fotos com a Lua cortada ficam de fora e só as mais nítidas entram: a turbulência do ar borra uma parte delas. O quadro de conferência mostra a conta." },
    { q: "Por que meu plano empilha menos frames do que enviei?", a: "Cada plano tem um limite de lights por empilhamento. Usamos os de melhor nota." },
    { q: "Posso empilhar fotos de noites diferentes?", a: "Sim. Em \"Juntar com outras noites\", marque as outras sessões do mesmo alvo. Cada noite é calibrada com os próprios darks e flats e depois tudo é alinhado e integrado junto." },
  ] },
];

export default blocks;
