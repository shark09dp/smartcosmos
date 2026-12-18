import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "O **Auto-Cosmos** leva o empilhamento (que parece preto, porque é linear) até uma imagem pronta, em passos fixos. Comece por um preset, compare com o slider de antes e depois e só então ajuste." },
  {
    type: "table",
    caption: "Os ajustes",
    headers: ["Ajuste", "O que faz", "Quando mexer"],
    rows: [
      ["Gradiente", "Tira o brilho desigual da poluição luminosa e da Lua", "Céu mais claro de um lado; use menos força em Via Láctea e nebulosas grandes"],
      ["Calibrar a cor", "Faz a média das estrelas ficar branca", "Deixe ligado; desligue só se as cores ficarem estranhas"],
      ["Stretch", "Clareia as partes fracas", "Mais para nebulosas fracas; menos para galáxias com núcleo brilhante"],
      ["Nível do fundo", "Quão cinza fica o céu", "Fundo preto demais esconde detalhes; 10% a 15% é um bom ponto"],
      ["Redução de ruído", "Suaviza o granulado", "Mais força com poucos frames; cuidado para não virar \"plástico\""],
      ["Contraste e saturação", "Curva em S e intensidade das cores", "Por gosto; saturação acima de 1,6× costuma exagerar"],
    ],
  },
  {
    type: "steps",
    items: [
      { title: "Pré-visualizar", text: "Gera uma versão reduzida em segundos. Arraste a divisória para comparar." },
      { title: "Gerar versão final", text: "Escolha os formatos: **JPG** para compartilhar, **TIFF 16 bits** para continuar editando em outro programa, **FITS** para dados científicos." },
    ],
  },
  { type: "callout", kind: "warning", title: "Uso pessoal", text: "As opções **IA do GraXpert** e **BM3D** são de uso não comercial e só aparecem no modo pessoal. Os modelos do GraXpert não vêm com o SmartCosmos: copie-os para a pasta models/graxpert do servidor. Sem eles, o sistema usa o método automático e avisa na tela." },
];

export default blocks;
