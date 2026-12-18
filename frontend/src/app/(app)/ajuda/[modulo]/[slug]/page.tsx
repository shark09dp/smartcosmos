"use client";

import { useEffect } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Clock } from "lucide-react";
import { Card, EmptyState, PageHeader, Skeleton } from "@/src/components/ui";
import { HelpBlocks } from "@/src/components/help/HelpBlocks";
import { useGuideBody, useGuides } from "@/src/components/help/useGuides";
import { recordGuideView } from "@/src/help/ask";
import { findGuide } from "@/src/help/registry";

export default function GuidePage() {
  const { modulo, slug } = useParams<{ modulo: string; slug: string }>();
  const guides = useGuides();
  const guide = findGuide(guides, `${modulo}/${slug}`);
  const body = useGuideBody(guide);
  useEffect(() => {
    if (guide) recordGuideView(guide, "page");
  }, [guide]);

  if (!guide) return <EmptyState title="Guia não encontrado" text="O endereço pode estar errado ou o guia é de uma área que você não acessa." />;

  return (
    <article className="max-w-3xl">
      <PageHeader title={guide.title} subtitle={guide.summary} back={{ label: "Ajuda", href: "/ajuda" }} />
      <p className="-mt-4 mb-6 flex items-center gap-1 text-xs text-ink-faint">
        <Clock className="h-3 w-3" aria-hidden /> {guide.estimatedMinutes} min de leitura
      </p>
      <Card>{body ? <HelpBlocks blocks={body} /> : <Skeleton className="h-48" />}</Card>
      {guide.related && (
        <div className="mt-4 flex flex-wrap gap-2">
          {guide.related.map((r) => (
            <Link key={r.href} href={r.href} className="rounded-lg border border-line px-3 py-1.5 text-sm text-ink hover:border-accent">
              {r.label}
            </Link>
          ))}
        </div>
      )}
    </article>
  );
}
