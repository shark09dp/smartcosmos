"use client";

/** Ctrl+K / ⌘K: busca telas, guias de ajuda e ações rápidas. Setas escolhem, Enter abre, Esc fecha. */
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { BookOpen, Moon, Plus, Search } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Modal, cn } from "@/src/components/ui";
import { openHelp } from "@/src/help/events";
import { normalize, searchGuides } from "@/src/help/search";
import { visibleModules } from "@/src/modules/registry";
import { useAppearance } from "@/src/providers/AppearanceProvider";
import { useSession } from "@/src/providers/SessionProvider";
import { useGuides } from "@/src/components/help/useGuides";
import { notifyUrlChange } from "./nav";

interface Entry {
  id: string;
  label: string;
  group: string;
  icon: LucideIcon;
  run: () => void;
}

export function CommandPalette() {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState(0);
  const router = useRouter();
  const { me } = useSession();
  const { toggleRed, theme } = useAppearance();
  const guides = useGuides();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
        setQuery("");
        setIndex(0);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const entries = useMemo<Entry[]>(() => {
    const go = (href: string) => () => {
      router.push(href);
      notifyUrlChange();
    };
    const screens: Entry[] = visibleModules(!!me?.is_superadmin)
      .flatMap((m) => m.nav.flatMap((g) => g.items))
      .map((i) => ({ id: `nav:${i.href}`, label: i.label, group: "Telas", icon: i.icon, run: go(i.href) }));
    const actions: Entry[] = [
      { id: "act:red", label: theme === "red" ? "Desligar modo vermelho" : "Ligar modo vermelho (visão noturna)", group: "Ações", icon: Moon, run: toggleRed },
      { id: "act:new-eq", label: "Novo equipamento", group: "Ações", icon: Plus, run: go("/equipamentos?novo=1") },
      { id: "act:help", label: "Abrir a ajuda", group: "Ações", icon: BookOpen, run: () => openHelp() },
    ];
    const q = normalize(query.trim());
    const filtered = [...screens, ...actions].filter((e) => !q || normalize(e.label).includes(q));
    const guideHits: Entry[] = (q ? searchGuides(guides, query) : []).slice(0, 5).map((g) => ({
      id: `guide:${g.module}/${g.slug}`,
      label: g.title,
      group: "Ajuda",
      icon: BookOpen,
      run: () => openHelp(`${g.module}/${g.slug}`),
    }));
    return [...filtered, ...guideHits];
  }, [query, me, theme, toggleRed, guides, router]);

  const choose = (e: Entry | undefined) => {
    if (!e) return;
    setOpen(false);
    e.run();
  };

  return (
    <Modal open={open} onClose={() => setOpen(false)} title="Ir para…">
      <div className="space-y-3">
        <div className="relative">
          <Search className="absolute top-2.5 left-3 h-4 w-4 text-ink-faint" aria-hidden />
          <input
            autoFocus
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setIndex(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") setIndex((i) => Math.min(i + 1, entries.length - 1));
              else if (e.key === "ArrowUp") setIndex((i) => Math.max(i - 1, 0));
              else if (e.key === "Enter") choose(entries[index]);
              else return;
              e.preventDefault();
            }}
            placeholder="Tela, guia ou ação…"
            aria-label="Buscar"
            className="w-full rounded-lg border border-line bg-surface-muted py-2 pr-3 pl-9 text-sm text-ink placeholder:text-ink-faint focus:border-accent focus:outline-none"
          />
        </div>
        <ul className="max-h-80 overflow-y-auto" role="listbox">
          {entries.length === 0 && <li className="px-3 py-2 text-sm text-ink-muted">Nada encontrado.</li>}
          {entries.map((e, i) => (
            <li key={e.id} role="option" aria-selected={i === index}>
              <button
                onMouseEnter={() => setIndex(i)}
                onClick={() => choose(e)}
                className={cn("flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm", i === index ? "bg-accent-soft text-accent-ink" : "text-ink")}
              >
                <e.icon className="h-4 w-4 shrink-0" aria-hidden />
                <span className="flex-1">{e.label}</span>
                <span className="text-xs text-ink-faint">{e.group}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </Modal>
  );
}
