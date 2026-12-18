"use client";

/**
 * Painel de ajuda ao lado da tela (F1 ou Ctrl+/; também por openHelp()). Mostra os guias da tela atual (rota e aba),
 * busca em todos e abre um guia sem sair do que você está fazendo.
 */
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, BookOpen, Clock, Search } from "lucide-react";
import { SlideOverDrawer, Input, Skeleton } from "@/src/components/ui";
import { OPEN_HELP_EVENT } from "@/src/help/events";
import { recordGuideView } from "@/src/help/ask";
import { findGuide, guideHref, guidesForContext } from "@/src/help/registry";
import { searchGuides } from "@/src/help/search";
import type { HelpGuide } from "@/src/help/types";
import { useCurrentTab } from "@/src/hooks/useUrlTab";
import { AskManual } from "./AskManual";
import { HelpBlocks } from "./HelpBlocks";
import { useGuideBody, useGuides } from "./useGuides";

function GuideItem({ g, onOpen }: { g: HelpGuide; onOpen: (g: HelpGuide) => void }) {
  return (
    <button onClick={() => onOpen(g)} className="w-full rounded-lg border border-line p-3 text-left hover:border-accent">
      <p className="font-medium text-ink">{g.title}</p>
      <p className="text-xs text-ink-muted">{g.summary}</p>
    </button>
  );
}

export function HelpDrawer() {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [current, setCurrent] = useState<HelpGuide | undefined>();
  const guides = useGuides();
  const pathname = usePathname();
  const tab = useCurrentTab();
  const body = useGuideBody(current);
  const openGuide = useCallback((g: HelpGuide | undefined, source: "f1" | "ask" | "link" = "f1") => {
    setCurrent(g);
    if (g) recordGuideView(g, source);
  }, []);

  const show = useCallback(
    (guideId?: string) => {
      openGuide(guideId ? findGuide(guides, guideId) : undefined, guideId ? "link" : "f1");
      setQuery("");
      setOpen(true);
    },
    [guides, openGuide],
  );

  useEffect(() => {
    const onOpen = (e: Event) => show((e as CustomEvent<{ guide?: string }>).detail?.guide);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "F1" || (e.ctrlKey && e.key === "/")) {
        e.preventDefault();
        show();
      }
    };
    window.addEventListener(OPEN_HELP_EVENT, onOpen);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener(OPEN_HELP_EVENT, onOpen);
      window.removeEventListener("keydown", onKey);
    };
  }, [show]);

  const here = guidesForContext(guides, pathname, tab);
  const results = query ? searchGuides(guides, query) : [];
  const close = () => setOpen(false);

  return (
    <SlideOverDrawer open={open} onClose={close} title="Ajuda">
      {current ? (
        <div className="space-y-4">
          <button onClick={() => setCurrent(undefined)} className="inline-flex items-center gap-1 text-sm text-ink-muted hover:text-accent">
            <ArrowLeft className="h-4 w-4" aria-hidden /> Todos os guias
          </button>
          <div>
            <h2 className="text-lg font-semibold text-ink">{current.title}</h2>
            <p className="flex items-center gap-1 text-xs text-ink-faint">
              <Clock className="h-3 w-3" aria-hidden /> {current.estimatedMinutes} min de leitura
            </p>
          </div>
          {body ? <HelpBlocks blocks={body} onNavigate={close} /> : <Skeleton className="h-40" />}
          <div className="flex flex-wrap gap-2 border-t border-line pt-3">
            {current.related?.map((r) => (
              <Link key={r.href} href={r.href} onClick={close} className="rounded-lg border border-line px-3 py-1.5 text-sm text-ink hover:border-accent">
                {r.label}
              </Link>
            ))}
            <Link href={guideHref(current)} onClick={close} className="rounded-lg px-3 py-1.5 text-sm text-accent hover:underline">
              Abrir em página inteira
            </Link>
          </div>
        </div>
      ) : (
        <div className="space-y-5">
          <div className="relative">
            <Search className="absolute top-2.5 left-3 h-4 w-4 text-ink-faint" aria-hidden />
            <Input autoFocus value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Buscar ou perguntar (ex.: como tirar o gradiente?)" className="pl-9" />
          </div>
          {query ? (
            <section className="space-y-2">
              <h3 className="text-xs uppercase tracking-wide text-ink-faint">Resultados</h3>
              {results.length ? results.map((g) => <GuideItem key={`${g.module}/${g.slug}`} g={g} onOpen={(x) => openGuide(x)} />) : <p className="text-sm text-ink-muted">Nenhum guia encontrado com todas essas palavras.</p>}
              <AskManual guides={guides} question={query} onOpen={(x) => openGuide(x, "ask")} />
            </section>
          ) : (
            <>
              {here.length > 0 && (
                <section className="space-y-2">
                  <h3 className="text-xs uppercase tracking-wide text-ink-faint">Nesta tela</h3>
                  {here.map((g) => (
                    <GuideItem key={`${g.module}/${g.slug}`} g={g} onOpen={(x) => openGuide(x)} />
                  ))}
                </section>
              )}
              <Link href="/ajuda" onClick={close} className="inline-flex items-center gap-2 text-sm text-accent hover:underline">
                <BookOpen className="h-4 w-4" aria-hidden /> Ver todos os guias
              </Link>
            </>
          )}
        </div>
      )}
    </SlideOverDrawer>
  );
}
