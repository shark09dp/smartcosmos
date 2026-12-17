"use client";

import { PublicShell } from "@/src/components/shell/PublicShell";
import { Banner } from "@/src/components/ui";

/**
 * Termos de uso (rascunho da Fase 1). Antes de abrir para outras pessoas, revisão jurídica obrigatória (docs/BACKLOG.md BL-003).
 * Itens exigidos pelos fornecedores: 18+ (Gemini API Terms), aviso de IA (Anthropic Commercial Terms D.3).
 */
export default function TermosPage() {
  return (
    <PublicShell narrow={false}>
      <article className="mt-6 space-y-5 text-sm leading-relaxed text-ink-muted">
        <h1 className="text-2xl font-semibold text-ink">Termos de uso</h1>
        <Banner tone="warning">Versão preliminar, para uso pessoal. Será revisada antes de o SmartCosmos ser aberto a outras pessoas.</Banner>

        <section className="space-y-2">
          <h2 className="text-base font-semibold text-ink">1. Idade mínima</h2>
          <p>O SmartCosmos é destinado a pessoas com <strong className="text-ink">18 anos ou mais</strong>. Ao criar a conta você declara ter essa idade.</p>
        </section>

        <section className="space-y-2">
          <h2 className="text-base font-semibold text-ink">2. Suas fotos e seus dados</h2>
          <p>As fotos enviadas continuam sendo suas. Elas são guardadas para processamento e podem ser apagadas por você a qualquer momento. Os arquivos originais têm prazo de retenção conforme o plano; o resultado final fica guardado até você apagar.</p>
          <p>Dados de localização (GPS) e número de série da câmera presentes nos arquivos <strong className="text-ink">nunca são enviados a serviços de IA</strong>.</p>
        </section>

        <section className="space-y-2">
          <h2 className="text-base font-semibold text-ink">3. Copiloto de IA</h2>
          <p>As explicações do Copiloto são geradas por inteligência artificial (Google Gemini ou Anthropic Claude, conforme configuração da plataforma) a partir de medições das suas fotos. <strong className="text-ink">Podem conter erros: confira antes de agir</strong>, principalmente em ajustes de equipamento.</p>
        </section>

        <section className="space-y-2">
          <h2 className="text-base font-semibold text-ink">4. Segurança na observação do Sol</h2>
          <p>Nunca aponte câmera, lente ou telescópio para o Sol sem filtro solar certificado preso na frente do equipamento. O SmartCosmos não se responsabiliza por uso inseguro de equipamento.</p>
        </section>

        <section className="space-y-2">
          <h2 className="text-base font-semibold text-ink">5. Dados astronômicos de terceiros</h2>
          <p>Calendários e previsões citam a fonte de cada dado (veja Créditos). Previsões, como a intensidade de chuvas de meteoros, são estimativas.</p>
        </section>

        <section className="space-y-2">
          <h2 className="text-base font-semibold text-ink">6. Cotas</h2>
          <p>Cada plano tem limites de armazenamento e processamento, exibidos em Plano e uso.</p>
        </section>
      </article>
    </PublicShell>
  );
}
