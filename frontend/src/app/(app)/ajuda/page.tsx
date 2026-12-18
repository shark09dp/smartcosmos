"use client";

import Link from "next/link";
import { useState } from "react";
import { Clock, Compass, Search } from "lucide-react";
import { Button, Card, Input, PageHeader } from "@/src/components/ui";
import { startTour } from "@/src/components/help/FirstRunTour";
import { useGuides } from "@/src/components/help/useGuides";
import { guideHref } from "@/src/help/registry";
import { searchGuides } from "@/src/help/search";
import { MODULES } from "@/src/modules/registry";

export default function AjudaPage() {
  const guides = useGuides();
  const [query, setQuery] = useState("");
  const list = query ? searchGuides(guides, query) : guides;

  return (
    <>
      <PageHeader
        title="Ajuda"
        subtitle="Guias curtos sobre cada tela. Dica: F1 abre a ajuda da tela em que você está e também responde perguntas com suas palavras."
        actions={
          <Button variant="secondary" icon={Compass} onClick={startTour}>
            Refazer o tour
          </Button>
        }
      />
      <div className="relative mb-6 max-w-xl">
        <Search className="absolute top-2.5 left-3 h-4 w-4 text-ink-faint" aria-hidden />
        <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Buscar (ex.: NPF, kit, modo vermelho)" className="pl-9" aria-label="Buscar na ajuda" />
      </div>
      {MODULES.map((m) => {
        const mine = list.filter((g) => g.module === m.key);
        if (!mine.length) return null;
        return (
          <section key={m.key} className="mb-8 space-y-3">
            <h2 className="text-sm uppercase tracking-wide text-ink-faint">{m.label}</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              {mine.map((g) => (
                <Link key={g.slug} href={guideHref(g)}>
                  <Card className="h-full space-y-1 hover:border-accent">
                    <p className="font-medium text-ink">{g.title}</p>
                    <p className="text-sm text-ink-muted">{g.summary}</p>
                    <p className="flex items-center gap-1 text-xs text-ink-faint">
                      <Clock className="h-3 w-3" aria-hidden /> {g.estimatedMinutes} min
                    </p>
                  </Card>
                </Link>
              ))}
            </div>
          </section>
        );
      })}
      {query && list.length === 0 && <p className="text-sm text-ink-muted">Nenhum guia encontrado para “{query}”.</p>}
    </>
  );
}
