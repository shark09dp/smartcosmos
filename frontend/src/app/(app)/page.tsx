"use client";

import Link from "next/link";
import { CalendarDays, Camera, CheckCircle2, Circle, Gauge, Layers, Moon, Telescope } from "lucide-react";
import { Card, PageHeader, ProgressBar, SkeletonCard, StatusBadge } from "@/src/components/ui";
import { useLoad } from "@/src/hooks/useLoad";
import { api } from "@/src/services/http";
import type { Equipment, Rig, Usage } from "@/src/services/types";
import { useSession } from "@/src/providers/SessionProvider";
import { formatUsage } from "@/src/utils/format";
import { openHelp } from "@/src/help/events";

const ROADMAP = [
  { icon: CalendarDays, title: "Calendário astronômico", text: "Chuvas de meteoros, fases da Lua, eclipses e conjunções.", phase: "Fase 2" },
  { icon: Moon, title: "Planejador e ficha de campo", text: "Perfil da noite para o seu local e kit, pronto para imprimir.", phase: "Fase 2" },
  { icon: Camera, title: "Envio e diagnóstico das fotos", text: "Nota de cada frame: estrelas riscadas, nuvens, foco.", phase: "Fase 3" },
  { icon: Layers, title: "Empilhamento e Copiloto de IA", text: "Antes/depois, Auto-Cosmos e explicação do que aconteceu.", phase: "Fase 4" },
];

export default function HomePage() {
  const { me } = useSession();
  const { data, loading } = useLoad(async () => {
    const [eq, rigs, usage] = await Promise.all([api<Equipment[]>("/equipment"), api<Rig[]>("/rigs"), api<Usage>("/me/usage")]);
    return { eq, rigs, usage };
  });

  const steps = data
    ? [
        { done: data.eq.some((e) => e.kind === "camera"), label: "Cadastrar a sua câmera", href: "/equipamentos?tab=cameras" },
        { done: data.eq.some((e) => e.kind === "lens" || e.kind === "telescope"), label: "Cadastrar uma lente ou telescópio", href: "/equipamentos?tab=oticas" },
        { done: data.rigs.length > 0, label: "Montar o primeiro kit", href: "/equipamentos?tab=kits" },
        { done: false, label: "Ver o tempo máximo de exposição do kit", href: "/equipamentos?tab=calculadora" },
      ]
    : [];

  return (
    <>
      <PageHeader title={`Olá, ${me?.name.split(" ")[0] ?? ""}`} subtitle="Bem-vindo ao SmartCosmos. Comece pelo seu equipamento: é a base do planejamento e do diagnóstico das fotos." />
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
