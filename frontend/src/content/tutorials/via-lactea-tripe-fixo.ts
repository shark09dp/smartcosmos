import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "A foto clássica de iniciante: o núcleo da Via Láctea sobre uma paisagem. Dá para fazer com equipamento simples, desde que três coisas estejam certas: **céu escuro sem Lua**, **foco nas estrelas** e **tempo de exposição que não risca as estrelas**." },
  { type: "h", text: "Quando e onde" },
  { type: "p", text: "No Brasil, o núcleo aparece de **fevereiro a outubro**, melhor de **abril a agosto**, quando fica alto no meio da noite. Procure noites perto da **Lua Nova** e um local longe das luzes da cidade (Bortle 4 ou menos, se possível). No planejador, escolha o alvo \"Núcleo da Via Láctea\" e veja as horas \"sem Lua\"." },
  {
    type: "checklist",
    title: "Leve para o campo",
    items: ["Câmera e lente grande-angular", "Tripé firme", "Intervalômetro ou disparador", "Baterias carregadas e reservas", "Cartões vazios", "Lanterna com luz vermelha", "Aquecedor de lente ou de mão (orvalho)", "Roupa quente"],
  },
  { type: "h", text: "Configuração de partida" },
  {
    type: "table",
    caption: "Ajuste a exposição pela calculadora (NPF) do seu kit; estes são pontos de partida.",
    headers: ["Lente", "Abertura", "Exposição (NPF)", "ISO"],
    rows: [
      ["14 mm (full frame)", "f/2.8", "cerca de 15 s", "3200"],
      ["14 mm (APS-C)", "f/2.8", "cerca de 10 s", "3200"],
      ["20 mm (full frame)", "f/1.8", "cerca de 8 s", "1600-3200"],
      ["24 mm (full frame)", "f/1.4", "cerca de 6 s", "1600"],
    ],
  },
  {
    type: "steps",
    items: [
      { title: "Câmera no modo certo", text: "Modo **M**, **RAW**, foco **manual**, estabilização **desligada**, redução de ruído de longa exposição **desligada**, balanço de branco em 3900 K." },
      { title: "Foco nas estrelas", text: "Live View, zoom máximo numa estrela brilhante, gire o foco até ela virar o menor ponto possível. Prenda o anel com uma fita. Veja o tutorial \"Foco perfeito no escuro\"." },
      { title: "Enquadre", text: "Coloque um elemento interessante no chão (árvore, rocha) e deixe o núcleo numa terça parte da foto. Fotos de teste com ISO alto ajudam a enquadrar no escuro." },
      { title: "Teste e confira", text: "Uma foto com os valores da tabela. Amplie a 100% e olhe os cantos: estrelas redondas? O histograma deve sair da parede esquerda, mais ou menos a um terço." },
      { title: "Sequência para empilhar", text: "Dispare **20 a 30 fotos iguais** seguidas, com 2 s de intervalo. O empilhamento junta todas e reduz muito o ruído." },
      { title: "Calibração e chão", text: "No fim, 20 **darks** (tampa na lente, mesmas configurações). Faça também algumas fotos do chão com exposição longa para juntar depois." },
    ],
  },
  { type: "callout", kind: "tip", title: "Estrelas riscadas?", text: "Diminua a exposição em 2 ou 3 segundos e suba o ISO na mesma proporção. Em lentes muito claras, fechar 1/3 de ponto (f/2 em vez de f/1.8) melhora as estrelas dos cantos." },
  { type: "callout", kind: "warning", text: "Nunca use a regra dos 500 em câmeras modernas sem conferir: com pixels pequenos, ela costuma deixar as estrelas ovais quando ampliadas." },
];

export default blocks;
