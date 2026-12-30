import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "Cada noite fotografada é uma **sessão**. Você envia os arquivos dela e o SmartCosmos mede cada um sozinho: estrelas, foco, rastro e brilho do fundo. Depois compara cada foto com as outras da mesma noite." },
  {
    type: "steps",
    items: [
      { title: "Crie ou abra a sessão", text: "Use **Nova sessão** (só para processar) ou abra uma sessão que você planejou no Planejador.", href: "/processar" },
      { title: "Escolha o tipo e envie", text: "Escolha **Lights** e arraste as fotos do céu. Depois troque para **Darks**, **Flats**, **Flat-darks** e **Bias**, se tiver. Prefira o **RAW** da câmera (CR2, NEF, ARW, DNG): o JPG já vem processado e rende menos." },
      { title: "Espere a análise", text: "Cada arquivo passa por \"Na fila\" e \"Analisando\" até ficar **Pronto**. A página atualiza sozinha. Arquivo repetido não é enviado duas vezes. Se a conexão cair ou você fechar a aba, o envio **continua de onde parou** quando você mandar o mesmo arquivo de novo (até 24 h)." },
      { title: "Confira as sugestões", text: "Frames ruins ganham borda vermelha e um aviso (desfocado, rastro, nuvem). Você pode **Usar**, **Descartar** ou deixar no **Automático**." },
    ],
  },
  {
    type: "table",
    caption: "O que cada número significa",
    headers: ["Medida", "O que é", "Bom sinal"],
    rows: [
      ["HFR", "Raio que contém metade da luz da estrela: mede o foco e o seeing", "Menor é melhor; parecido em todos os frames"],
      ["Excentricidade", "0 = estrela redonda; perto de 1 = risco", "Abaixo de 0,5"],
      ["Estrelas", "Quantas estrelas o frame mostra", "Parecido em todos; queda forte = nuvem ou orvalho"],
      ["Fundo", "Brilho do céu no frame", "Parecido em todos; subida = Lua, nuvem iluminada, amanhecer"],
      ["Nota", "0 a 100, comparando com a mediana da noite", "Os melhores viram a referência do empilhamento"],
    ],
  },
  { type: "callout", kind: "info", title: "Fotos da Lua", text: "Na Lua não há estrelas para medir. O SmartCosmos mede a **nitidez** da superfície, quanto da Lua ficou **fora do quadro** e se há áreas **estouradas**. Fotos enviadas antes desta versão precisam de **Medir de novo** (selecione e use a ação em lote)." },
  { type: "callout", kind: "info", title: "Vídeos", text: "Para planetas e closes da Lua, envie o vídeo como **Light** (SER, AVI, MP4 ou MOV). O SmartCosmos mostra quantos quadros ele tem, em quantos o planeta aparece e se está estourado. A escolha dos melhores quadros acontece no empilhamento." },
  { type: "callout", kind: "tip", text: "Os arquivos de calibração mudam muito o resultado: **darks** tiram o ruído térmico e os pixels quentes; **flats** tiram a vinheta e as manchas de poeira; **bias** ajudam a calibrar os flats. O diagnóstico avisa quando falta algum." },
  { type: "callout", kind: "info", title: "Retenção dos originais", text: "Os originais contam na cota do plano. No plano gratuito, o RAW de uma sessão que **já tem empilhamento pronto** é apagado depois de 7 dias: a tela mostra a data e o botão **Baixar o original** antes disso. Miniaturas, medidas, empilhamentos e tratamentos continuam. Excluir um arquivo devolve o espaço na hora." },
];

export default blocks;
