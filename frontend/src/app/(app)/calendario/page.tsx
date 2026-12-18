"use client";

/** Calendário astronômico: mês em grade ou lista, filtros por tipo, detalhe com visibilidade local e "Planejar sessão". */
import { useEffect, useMemo, useState } from "react";
import { CalendarDays, ChevronLeft, ChevronRight, Loader2 } from "lucide-react";
import { Banner, Button, EmptyState, ErrorState, PageHeader, SkeletonCard, StatusBadge, Tabs, cn } from "@/src/components/ui";
import { EventDrawer } from "@/src/features/sky/EventDrawer";
import { EVENT_KIND, IMPORTANCE_TONE, KIND_FILTERS } from "@/src/features/sky/labels";
import { useLoad } from "@/src/hooks/useLoad";
import { useUrlTab } from "@/src/hooks/useUrlTab";
import { api } from "@/src/services/http";
import type { AstroEvent, SkyLocation } from "@/src/services/types";
import { formatInstant } from "@/src/utils/format";

const TABS = ["mes", "lista"] as const;
type Tab = (typeof TABS)[number];
const WEEKDAYS = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"];

const ymdLocal = (iso: string) => new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(iso));

export default function CalendarioPage() {
  const [tab, setTab] = useUrlTab(TABS, "mes");
  const now = new Date();
  const [ym, setYm] = useState({ y: now.getFullYear(), m: now.getMonth() + 1 });
  const [filter, setFilter] = useState("destaques");
  const [open, setOpen] = useState<AstroEvent | null>(null);

  const f = KIND_FILTERS.find((x) => x.id === filter)!;
  const query = useMemo(() => {
    const p = new URLSearchParams({ year: String(ym.y), month: String(ym.m), min_importance: filter === "destaques" ? "2" : "1" });
    f.kinds.forEach((k) => p.append("kinds", k));
    return p.toString();
  }, [ym, filter, f]);

  const { data, error, loading, reload } = useLoad(async () => {
    const [events, locations] = await Promise.all([api<{ generating: boolean; items: AstroEvent[] }>(`/events?${query}`), api<SkyLocation[]>("/locations")]);
    return { ...events, locations };
  }, [query]);

  // Link de um aviso (/calendario?evento=<id>): abre o evento direto no mês dele.
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("evento");
    if (!id) return;
    api<AstroEvent>(`/events/${id}`)
      .then((ev) => {
        const d = new Date(ev.peak_at);
        setYm({ y: d.getFullYear(), m: d.getMonth() + 1 });
        setOpen(ev);
      })
      .catch(() => null);
  }, []);

  // Ano ainda sendo calculado no servidor: tenta de novo a cada 5 s.
  useEffect(() => {
    if (!data?.generating) return;
    const id = setTimeout(reload, 5000);
    return () => clearTimeout(id);
  }, [data, reload]);

  const move = (delta: number) => setYm(({ y, m }) => {
    const t = m + delta;
    return { y: y + Math.floor((t - 1) / 12), m: ((t - 1 + 120) % 12) + 1 };
  });

  // Só os eventos do mês visível (a API manda um dia de folga nas pontas por causa do fuso).
  const monthKey = `${ym.y}-${String(ym.m).padStart(2, "0")}`;
  const items = (data?.items ?? []).filter((e) => ymdLocal(e.peak_at).startsWith(monthKey));
  const byDay = new Map<string, AstroEvent[]>();
  items.forEach((e) => {
    const k = ymdLocal(e.peak_at);
    byDay.set(k, [...(byDay.get(k) ?? []), e]);
  });

  const first = new Date(ym.y, ym.m - 1, 1);
  const days = new Date(ym.y, ym.m, 0).getDate();
  const cells: (number | null)[] = [...Array(first.getDay()).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
  while (cells.length % 7) cells.push(null);
  const todayKey = ymdLocal(new Date().toISOString());
  const title = first.toLocaleDateString("pt-BR", { month: "long", year: "numeric" });

  return (
    <>
      <PageHeader
        title="Calendário astronômico"
        subtitle="Luas novas (as melhores noites), chuvas de meteoros, eclipses, planetas e superluas. Abra um evento para ver como fica do seu local."
      />
      <Tabs ariaLabel="Visualização" value={tab} onChange={(t) => setTab(t as Tab)} tabs={[{ id: "mes", label: "Mês" }, { id: "lista", label: "Lista" }]} />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="sm" icon={ChevronLeft} onClick={() => move(-1)} aria-label="Mês anterior" />
          <span className="min-w-40 text-center font-medium text-ink capitalize">{title}</span>
          <Button variant="ghost" size="sm" icon={ChevronRight} onClick={() => move(1)} aria-label="Próximo mês" />
          <Button variant="ghost" size="sm" onClick={() => setYm({ y: now.getFullYear(), m: now.getMonth() + 1 })}>
            Hoje
          </Button>
        </div>
        <div className="flex flex-wrap gap-1" role="group" aria-label="Filtrar eventos">
          {KIND_FILTERS.map((k) => (
            <button
              key={k.id}
              onClick={() => setFilter(k.id)}
              aria-pressed={filter === k.id}
              className={cn(
                "rounded-full border px-3 py-1 text-xs",
                filter === k.id ? "border-accent bg-accent-soft text-accent-ink" : "border-line text-ink-muted hover:border-accent",
              )}
            >
              {k.label}
            </button>
          ))}
        </div>
      </div>

      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : !data && loading ? (
        <SkeletonCard lines={6} />
      ) : data?.generating ? (
        <Banner tone="info" title="Calculando o calendário deste ano">
          <span className="inline-flex items-center gap-2">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Isso leva alguns segundos na primeira vez. A página atualiza sozinha.
          </span>
        </Banner>
      ) : tab === "mes" ? (
        <div className={cn("overflow-hidden rounded-xl border border-line", loading && "opacity-60")}>
          <div className="grid grid-cols-7 border-b border-line bg-surface-muted text-center text-xs text-ink-faint">
            {WEEKDAYS.map((w) => (
              <div key={w} className="py-2">
                {w}
              </div>
            ))}
          </div>
          <div className="grid grid-cols-7">
            {cells.map((d, i) => {
              const key = d ? `${monthKey}-${String(d).padStart(2, "0")}` : "";
              const evs = d ? byDay.get(key) ?? [] : [];
              return (
                <div key={i} className={cn("min-h-24 border-b border-r border-line p-1.5", !d && "bg-surface-muted/40", i % 7 === 6 && "border-r-0")}>
                  {d && (
                    <>
                      <p className={cn("mb-1 text-xs", key === todayKey ? "inline-flex h-5 w-5 items-center justify-center rounded-full bg-accent font-semibold text-on-accent" : "text-ink-faint")}>
                        {d}
                      </p>
                      <ul className="space-y-1">
                        {evs.map((e) => {
                          const K = EVENT_KIND[e.kind];
                          return (
                            <li key={e.id}>
                              <button
                                onClick={() => setOpen(e)}
                                className={cn(
                                  "flex w-full items-start gap-1 rounded px-1 py-0.5 text-left text-[11px] leading-tight hover:bg-surface-muted",
                                  e.importance === 3 ? "font-semibold text-ink" : "text-ink-muted",
                                )}
                              >
                                <K.icon className="mt-px h-3 w-3 shrink-0" aria-hidden />
                                <span className="line-clamp-2">{e.title}</span>
                              </button>
                            </li>
                          );
                        })}
                      </ul>
                    </>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      ) : items.length === 0 ? (
        <EmptyState icon={CalendarDays} title="Nada neste filtro e mês" text="Troque o filtro para &quot;Tudo&quot; ou avance para o próximo mês." help="ceu/calendario-astronomico" />
      ) : (
        <ul className={cn("divide-y divide-line rounded-xl border border-line", loading && "opacity-60")}>
          {items.map((e) => {
            const K = EVENT_KIND[e.kind];
            return (
              <li key={e.id}>
                <button onClick={() => setOpen(e)} className="flex w-full items-start gap-3 px-4 py-3 text-left hover:bg-surface-muted">
                  <K.icon className="mt-0.5 h-5 w-5 shrink-0 text-ink-faint" aria-hidden />
                  <span className="min-w-0 flex-1">
                    <span className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-ink">{e.title}</span>
                      <StatusBadge tone={IMPORTANCE_TONE[e.importance]}>{K.label}</StatusBadge>
                    </span>
                    <span className="mt-0.5 block text-sm text-ink-muted">{e.summary}</span>
                  </span>
                  <span className="shrink-0 text-right text-xs text-ink-faint">{formatInstant(e.peak_at, undefined, true)}</span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
      {open && data && <EventDrawer event={open} locations={data.locations} onClose={() => setOpen(null)} />}
    </>
  );
}
