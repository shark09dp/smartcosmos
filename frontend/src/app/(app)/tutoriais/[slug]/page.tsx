"use client";

/** Um tutorial, pronto para imprimir (folha A4 limpa: o menu e os botões somem na impressão). */
import { use } from "react";
import { Printer } from "lucide-react";
import { Button, ButtonLink, EmptyState, ErrorState, PageHeader, SkeletonCard } from "@/src/components/ui";
import { HelpBlocks } from "@/src/components/help/HelpBlocks";
import { CATEGORY_LABEL, TUTORIAL_BY_SLUG } from "@/src/content/tutorials";
import { useLoad } from "@/src/hooks/useLoad";
import { DIFFICULTY } from "@/src/features/sky/labels";

export default function TutorialPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  const t = TUTORIAL_BY_SLUG[slug];
  const { data, error, loading, reload } = useLoad(async () => (t ? (await t.body()).default : null), [slug]);

  if (!t) return <EmptyState title="Tutorial não encontrado" text="Ele pode ter mudado de nome." action={<ButtonLink href="/tutoriais">Ver todos</ButtonLink>} />;
  return (
    <article className="mx-auto max-w-3xl">
      <div className="no-print">
        <PageHeader
          back={{ label: "Tutoriais", href: "/tutoriais" }}
          title={t.title}
          subtitle={t.summary}
          actions={<Button icon={Printer} onClick={() => window.print()}>Imprimir / PDF</Button>}
        />
      </div>
      <header className="mb-4 hidden border-b border-line pb-2 print:block">
        <h1 className="text-xl font-bold text-ink">{t.title}</h1>
        <p className="text-sm text-ink-muted">{t.summary}</p>
      </header>
      <p className="mb-4 text-xs text-ink-faint">
        {CATEGORY_LABEL[t.category]} · {DIFFICULTY[t.level]} · {t.minutes} min de leitura · Equipamento: {t.equipment}
      </p>
      {error ? <ErrorState message={error} onRetry={reload} /> : loading || !data ? <SkeletonCard lines={8} /> : <HelpBlocks blocks={data} />}
      <p className="mt-6 hidden text-center text-[10px] text-ink-faint print:block">SmartCosmos · Tutoriais</p>
    </article>
  );
}
