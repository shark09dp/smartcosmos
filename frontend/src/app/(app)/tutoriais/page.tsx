"use client";

/** Central de Tutoriais: guias práticos por tipo de foto. Cada um imprime numa folha limpa para levar ao campo. */
import { useState } from "react";
import Link from "next/link";
import { BookOpenCheck, Clock } from "lucide-react";
import { PageHeader, StatusBadge, cn } from "@/src/components/ui";
import { CATEGORY_LABEL, TUTORIALS, type TutorialCategory } from "@/src/content/tutorials";
import { DIFFICULTY } from "@/src/features/sky/labels";

export default function TutoriaisPage() {
  const [cat, setCat] = useState<TutorialCategory | "todos">("todos");
  const list = TUTORIALS.filter((t) => cat === "todos" || t.category === cat);
  return (
    <>
      <PageHeader title="Tutoriais" subtitle="Guias práticos para cada tipo de foto. Todos imprimem numa folha A4 para levar ao campo sem internet." />
      <div className="mb-4 flex flex-wrap gap-1" role="group" aria-label="Filtrar por assunto">
        {(["todos", ...Object.keys(CATEGORY_LABEL)] as (TutorialCategory | "todos")[]).map((c) => (
          <button
            key={c}
            onClick={() => setCat(c)}
            aria-pressed={cat === c}
            className={cn("rounded-full border px-3 py-1 text-xs", cat === c ? "border-accent bg-accent-soft text-accent-ink" : "border-line text-ink-muted hover:border-accent")}
          >
            {c === "todos" ? "Todos" : CATEGORY_LABEL[c]}
          </button>
        ))}
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        {list.map((t) => (
          <Link key={t.slug} href={`/tutoriais/${t.slug}`} className="block rounded-xl border border-line bg-surface p-4 hover:border-accent">
            <div className="flex items-start justify-between gap-2">
              <p className="flex items-center gap-2 font-medium text-ink">
                <BookOpenCheck className="h-4 w-4 text-ink-faint" aria-hidden /> {t.title}
              </p>
              <StatusBadge tone="neutral">{CATEGORY_LABEL[t.category]}</StatusBadge>
            </div>
            <p className="mt-1 text-sm text-ink-muted">{t.summary}</p>
            <p className="mt-2 flex items-center gap-2 text-xs text-ink-faint">
              <Clock className="h-3 w-3" aria-hidden /> {t.minutes} min · {DIFFICULTY[t.level]}
            </p>
          </Link>
        ))}
      </div>
    </>
  );
}
