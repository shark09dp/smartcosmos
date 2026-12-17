"use client";

/** Resumo da noite: nota, horas de escuro, Lua, horários do Sol e as frases do resumo. */
import { Clock, Moon, MoonStar, Sparkles } from "lucide-react";
import { Card, KpiCard, StatusBadge } from "@/src/components/ui";
import type { NightProfile } from "@/src/services/types";
import { hours, localTime } from "@/src/utils/format";
import { RATING } from "./labels";

export function NightOverview({ profile }: { profile: NightProfile }) {
  const r = RATING[profile.rating];
  const s = profile.sun;
  const rows: [string, string | null][] = [
    ["Pôr do Sol", s.sunset],
    ["Fim do crepúsculo civil", s.civil_dusk],
    ["Fim do crepúsculo náutico", s.nautical_dusk],
    ["Começa a noite escura", s.astronomical_dusk],
    ["Termina a noite escura", s.astronomical_dawn],
    ["Nascer do Sol", s.sunrise],
  ];
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Avaliação" value={<StatusBadge tone={r.tone}>{r.label}</StatusBadge>} icon={Sparkles} hint="Pelas horas de céu escuro sem Lua" />
        <KpiCard label="Céu escuro" value={hours(profile.dark_hours)} icon={Clock} hint="Sol mais de 18° abaixo do horizonte" />
        <KpiCard label="Escuro e sem Lua" value={hours(profile.moonless_dark_hours)} icon={MoonStar} tone="success" />
        <KpiCard
          label={profile.moon.phase_name}
          value={`${Math.round(profile.moon.illumination * 100)}%`}
          icon={Moon}
          tone="info"
          hint={`Nasce ${localTime(profile.moon.rise)} · se põe ${localTime(profile.moon.set)}`}
        />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="print-avoid-break">
          <h3 className="mb-3 text-sm font-semibold text-ink">Horários ({profile.timezone.replace("_", " ")})</h3>
          <dl className="divide-y divide-line text-sm">
            {rows.map(([label, v]) => (
              <div key={label} className="flex justify-between py-1.5">
                <dt className="text-ink-muted">{label}</dt>
                <dd className="font-medium tabular-nums text-ink">{localTime(v)}</dd>
              </div>
            ))}
          </dl>
        </Card>
        <Card className="print-avoid-break">
          <h3 className="mb-3 text-sm font-semibold text-ink">Resumo da noite</h3>
          <ul className="space-y-2 text-sm text-ink-muted">
            {profile.summary.map((line) => (
              <li key={line} className="flex gap-2">
                <span aria-hidden className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />
                {line}
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  );
}
