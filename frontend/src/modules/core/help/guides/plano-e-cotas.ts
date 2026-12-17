import type { HelpBlock } from "@/src/help/types";

const blocks: HelpBlock[] = [
  { type: "p", text: "Processar fotos do céu consome muito espaço e processamento. Por isso cada plano tem **cotas**, que aparecem em Plano e uso." },
  {
    type: "faq",
    items: [
      { q: "Armazenamento", a: "Soma dos arquivos que você enviou (RAW, FITS, TIFF...). Não zera no mês: libera quando você apaga fotos ou quando os originais vencem pela retenção do plano." },
      { q: "Empilhamentos em alta resolução no mês", a: "A prévia reduzida do empilhamento é livre. A versão final, em resolução cheia, conta 1 por empilhamento." },
      { q: "Relatórios do Copiloto no mês", a: "Cada explicação gerada pela IA sobre uma foto conta 1." },
      { q: "Reservado", a: "Quando um envio ou processamento começa, a cota é reservada. Se der errado, ela volta sozinha." },
    ],
  },
  { type: "callout", kind: "info", text: "\"Sem limite\" aparece nos planos ilimitados. Ao chegar no limite, o SmartCosmos avisa antes de começar, sem perder o que você já fez." },
];

export default blocks;
