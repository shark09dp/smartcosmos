import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "O **Auto-Cosmos** leva o empilhamento (que parece preto, porque é linear) até uma imagem pronta. O jeito mais fácil: abra a aba Tratar, leia o quadro **O que a imagem tem** e clique em **Aplicar o tratamento recomendado**. Depois compare com o slider de antes e depois e ajuste só o que quiser." },
  {
    type: "steps",
    items: [
      { title: "Diagnóstico da imagem", text: "Ao terminar o empilhamento, o SmartCosmos mede gradiente, vinheta, cor do fundo, excesso de verde, ruído, estrelas (tamanho, alongamento, núcleos estourados) e quanto do quadro tem objeto. Cada problema vem com **o fato medido** e **o que fazer**." },
      { title: "Tratamento recomendado", text: "As regras escolhem o preset e os valores de cada ajuste a partir das medidas, do tipo de alvo e do seu kit. Os motivos aparecem em \"Por que estes valores\"." },
      { title: "Explicar com IA (opcional)", text: "A IA reescreve o diagnóstico em linguagem simples, com base num resumo técnico de fontes de astrofotografia. Ela **não muda nenhum valor**: o texto vem marcado como Gerado por IA." },
      { title: "Plate solving e cor fotométrica", text: "Com o alvo da sessão (ou o centro e a escala que você digitar em \"Definir alvo\"), o SmartCosmos identifica as estrelas no catálogo Gaia e calibra a cor pela cor real delas. Sem internet ou sem solução, usa a média das estrelas." },
    ],
  },
  { type: "callout", kind: "tip", title: "Fotos da Lua", text: "O preset **Lua** é próprio: cor neutra, nitidez controlada e proteção contra estouro, sem os passos de nebulosa. Em **Imagem de partida** você escolhe entre o empilhamento e a melhor foto. Depois de tratar, o sistema confere se apareceu estouro, borda colorida ou céu cinza, e refaz mais suave se precisar." },
  {
    type: "table",
    caption: "Os ajustes, na ordem em que são aplicados",
    headers: ["Ajuste", "O que faz", "Quando mexer"],
    rows: [
      ["Gradiente", "Tira o brilho desigual da poluição luminosa e da Lua", "Céu mais claro de um lado; menos força em Via Láctea e nebulosas grandes"],
      ["Calibrar a cor", "Pelas estrelas (média branca) ou fotométrica (catálogo Gaia)", "Fotométrica quando o plate solving resolve; senão, pelas estrelas"],
      ["Deconvolução", "Afina estrelas e detalhes desfocados pela atmosfera", "Só com sinal bom; força alta cria anéis escuros em volta das estrelas"],
      ["Stretch", "Clareia as partes fracas", "Mais para nebulosas fracas; menos para galáxias com núcleo brilhante"],
      ["Redução de ruído", "Suaviza o granulado (wavelet, BM3D ou IA)", "Mais força com poucos frames; cuidado para não virar \"plástico\""],
      ["Redução de estrelas", "Encolhe as estrelas para a nebulosa aparecer", "Campos muito estrelados (Via Láctea, aglomerados ao fundo)"],
      ["HDR", "Recupera detalhe em núcleos brilhantes", "Núcleo de Órion, de Andrômeda, de aglomerados globulares"],
      ["Contraste local", "Realça estruturas sem mexer no fundo", "Nebulosas com filamentos; pouco em galáxias"],
      ["Contraste e saturação", "Curva em S e intensidade das cores", "Por gosto; saturação acima de 1,6× costuma exagerar"],
      ["Remover verde (SCNR)", "Tira o tom verde que câmeras coloridas deixam", "Quase sempre ligado em câmera colorida, exceto cometas"],
    ],
  },
  {
    type: "steps",
    items: [
      { title: "Pré-visualizar", text: "Gera uma versão reduzida em segundos. Arraste a divisória para comparar." },
      { title: "Gerar versão final", text: "Escolha os formatos: **JPG** para compartilhar, **TIFF 16 bits** para continuar editando em outro programa, **FITS** para dados científicos." },
    ],
  },
  { type: "callout", kind: "info", title: "O que vai para a internet", text: "Para o plate solving, só as coordenadas do centro da foto vão ao catálogo VizieR (Gaia). A foto, o seu local e os nomes de arquivo nunca saem do servidor." },
  { type: "callout", kind: "warning", title: "Uso pessoal", text: "As opções **IA do GraXpert** e **BM3D** são de uso não comercial e só aparecem no modo pessoal. Sem os modelos na pasta models/graxpert do servidor, o sistema usa o método automático e avisa. A IA só com processador é lenta: numa foto inteira, o denoise por IA pode levar muitos minutos." },
];

export default blocks;
