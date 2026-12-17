"use client";

import Link from "next/link";
import { CalendarDays, Camera, CheckCircle2, Circle, Gauge, Layers, MoonStar, Telescope } from "lucide-react";
import { Card, PageHeader, ProgressBar, SkeletonCard, StatusBadge } from "@/src/components/ui";
import { EVENT_KIND, RATING } from "@/src/features/sky/labels";
import { useLoad } from "@/src/hooks/useLoad";
import { api } from "@/src/services/http";
import type { AstroEvent, Equipment, NightPlan, Rig, SkyLocation, Usage } from "@/src/services/types";
import { useSession } from "@/src/providers/SessionProvider";
import { formatInstant, formatUsage, hours, localTime, todayYmd } from "@/src/utils/format";
import { openHelp } from "@/src/help/events";

const ROADMAP = [
  { icon: Camera, title: "Envio e diagnóstico das fotos", text: "Nota de cada frame: estrelas riscadas, nuvens, foco.", phase: "Fase 3" },
  { icon: Layers, title: "Empilhamento e Copiloto de IA", text: "Antes/depois, Auto-Cosmos e explicação do que aconteceu.", phase: "Fase 4" },
];

export default function HomePage() {
  const { me } = useSession();
  const { data, loading } = useLoad(async () => {
    const [eq, rigs, usage, locations, events] = await Promise.all([
      api<Equipment[]>("/equipment"), api<Rig[]>("/rigs"), api<Usage>("/me/usage"), api<SkyLocation[]>("/locations"),
      api<AstroEvent[]>("/events/upcoming?limit=6").catch(() => [] as AstroEvent[]),
    ]);
    return { eq, rigs, usage, locations, events };
  });
  const home = data?.locations.find((l) => l.is_default) ?? data?.locations[0];
  const tonight = useLoad(
    () => (home ? api<NightPlan>("/planner/night", { method: "POST", body: JSON.stringify({ date: todayYmd(), location_id: home.id }) }) : Promise.resolve(null)),
    [home?.id ?? null],
  );

  const steps = data
    ? [
        { done: data.eq.some((e) => e.kind === "camera"), label: "Cadastrar a sua câmera", href: "/equipamentos?tab=cameras" },
        { done: data.eq.some((e) => e.kind === "lens" || e.kind === "telescope"), label: "Cadastrar uma lente ou telescópio", href: "/equipamentos?tab=oticas" },
        { done: data.rigs.length > 0, label: "Montar o primeiro kit", href: "/equipamentos?tab=kits" },
        { done: data.locations.length > 0, label: "Cadastrar um local de observação", href: "/locais" },
        { done: false, label: "Planejar a próxima noite", href: "/planejador" },
      ]
    : [];

  return (
    <>
      <PageHeader title={`Olá, ${me?.name.split(" ")[0] ?? ""}`} subtitle="Bem-vindo ao SmartCosmos. Cadastre seu equipamento e um local, e planeje a próxima noite de céu escuro." />
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          {loading || !data ? (
            <SkeletonCard lines={5} />
          ) : (
            <Card className="space-y-3" data-tour="primeiros-passos">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-ink">Primeiros passos</h2>
                <button onClick={() => openHelp("core/primeiros-passos")} className="text-sm text-accent hover:underline">
                  Como funciona
                </button>
              </div>
              <ul className="space-y-2">
                {steps.map((s) => (
                  <li key={s.label}>
                    <Link href={s.href} className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-surface-muted">
                      {s.done ? <CheckCircle2 className="h-4 w-4 text-success" aria-hidden /> : <Circle className="h-4 w-4 text-ink-faint" aria-hidden />}
                      <span className={s.done ? "text-ink-muted line-through" : "text-ink"}>{s.label}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </Card>
          )}
          <Card className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 font-semibold text-ink">
                <CalendarDays className="h-4 w-4 text-accent" aria-hidden /> Próximos eventos
              </h2>
              <Link href="/calendario" className="text-sm text-accent hover:underline">
                Calendário
              </Link>
            </div>
            {!data ? (
              <SkeletonCard lines={3} />
            ) : data.events.length === 0 ? (
              <p className="text-sm text-ink-muted">O calendário está sendo calculado. Volte em instantes.</p>
            ) : (
              <ul className="divide-y divide-line">
                {data.events.map((e) => {
                  const K = EVENT_KIND[e.kind];
                  return (
                    <li key={e.id} className="flex items-center gap-3 py-2 text-sm">
                      <K.icon className="h-4 w-4 shrink-0 text-ink-faint" aria-hidden />
                      <span className={e.importance === 3 ? "flex-1 font-medium text-ink" : "flex-1 text-ink-muted"}>{e.title}</span>
                      <span className="text-xs text-ink-faint">{formatInstant(e.peak_at, undefined, true)}</span>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>
          <Card className="space-y-3">
            <h2 className="font-semibold text-ink">O que vem por aí</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              {ROADMAP.map((r) => (
                <div key={r.title} className="flex gap-3 rounded-lg border border-line p-3">
                  <r.icon className="mt-0.5 h-5 w-5 shrink-0 text-accent" aria-hidden />
                  <div>
                    <p className="flex items-center gap-2 text-sm font-medium text-ink">
                      {r.title} <StatusBadge>{r.phase}</StatusBadge>
                    </p>
                    <p className="text-xs text-ink-muted">{r.text}</p>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
        <div className="space-y-4">
          <Card className="space-y-2">
            <h2 className="flex items-center gap-2 font-semibold text-ink">
              <MoonStar className="h-4 w-4 text-accent" aria-hidden /> Esta noite{home ? ` em ${home.name}` : ""}
            </h2>
            {!home ? (
              <p className="text-sm text-ink-muted">
                <Link href="/locais" className="text-accent hover:underline">Cadastre um local</Link> para ver como está o céu hoje.
              </p>
            ) : tonight.loading || !tonight.data ? (
              <SkeletonCard lines={2} />
            ) : (
              <>
                <StatusBadge tone={RATING[tonight.data.profile.rating].tone}>{RATING[tonight.data.profile.rating].label}</StatusBadge>
                <p className="text-sm text-ink-muted">
                  Escuro das {localTime(tonight.data.profile.sun.astronomical_dusk)} às {localTime(tonight.data.profile.sun.astronomical_dawn)} ·{" "}
                  {tonight.data.profile.moon.phase_name} ({Math.round(tonight.data.profile.moon.illumination * 100)}%) · sem Lua: {hours(tonight.data.profile.moonless_dark_hours)}
                </p>
                <Link href="/planejador" className="text-sm text-accent hover:underline">
                  Planejar esta noite
                </Link>
              </>
            )}
          </Card>
          <Card className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 font-semibold text-ink">
                <Gauge className="h-4 w-4 text-accent" aria-hidden /> Plano {data?.usage.plan.name ?? ""}
              </h2>
              <Link href="/conta" className="text-sm text-accent hover:underline">
                Detalhes
              </Link>
            </div>
            {data?.usage.items.map((i) => (
              <div key={i.kind} className="space-y-1">
                <div className="flex justify-between text-xs text-ink-muted">
                  <span>{i.label}</span>
                  <span>
                    {formatUsage(i.kind, i.used)} / {formatUsage(i.kind, i.limit)}
                  </span>
                </div>
                <ProgressBar value={i.used + i.reserved} max={i.limit} />
              </div>
            ))}
          </Card>
          <Card className="flex items-center gap-3">
            <Telescope className="h-8 w-8 text-accent" aria-hidden />
            <div className="text-sm">
              <p className="text-ink">{data ? `${data.eq.length} equipamentos, ${data.rigs.length} kits` : "…"}</p>
              <Link href="/equipamentos" className="text-accent hover:underline">
                Gerenciar equipamentos
              </Link>
            </div>
          </Card>
        </div>
      </div>
    </>
  );
}
