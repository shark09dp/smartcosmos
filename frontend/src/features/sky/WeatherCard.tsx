"use client";

/** Previsão de nuvens da noite (MET Norway). Só existe para os próximos ~9 dias; fora disso, explica e não insiste. */
import { CloudMoon } from "lucide-react";
import { Banner, Card, SkeletonCard, StatusBadge } from "@/src/components/ui";
import type { Tone } from "@/src/components/ui/core";
import { useLoad } from "@/src/hooks/useLoad";
import { api } from "@/src/services/http";
import type { NightProfile, NightWeather } from "@/src/services/types";
import { localTime } from "@/src/utils/format";

const VERDICT: Record<string, { label: string; tone: Tone }> = {
  limpo: { label: "Céu limpo", tone: "success" },
  parcial: { label: "Parcialmente nublado", tone: "warning" },
  encoberto: { label: "Encoberto", tone: "danger" },
};

function daysAhead(ymd: string) {
  const [y, m, d] = ymd.split("-").map(Number);
  const now = new Date();
  return (Date.UTC(y, m - 1, d) - Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())) / 86_400_000;
}

/** Converte o instante UTC da previsão para "HH:MM" no fuso do local. */
function hourIn(iso: string, tz: string) {
  return new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: tz });
}

export function WeatherCard({ locationId, date, profile }: { locationId: string; date: string; profile: NightProfile }) {
  const ahead = daysAhead(date);
  const inRange = ahead >= -1 && ahead <= 9;
  const { data, error, loading } = useLoad(
    () => (inRange ? api<NightWeather>(`/weather?location_id=${locationId}&date=${date}`) : Promise.resolve(null)),
    [locationId, date, inRange],
  );

  const sunset = profile.sun.sunset ? new Date(profile.sun.sunset).getTime() : null;
  const sunrise = profile.sun.sunrise ? new Date(profile.sun.sunrise).getTime() : null;
  const nightHours = (data?.hours ?? []).filter((h) => {
    const t = new Date(h.t).getTime();
    return (!sunset || t >= sunset - 3_600_000) && (!sunrise || t <= sunrise);
  });
  const a = data?.assessment;

  return (
    <Card className="print-avoid-break space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-ink">
          <CloudMoon className="h-4 w-4 text-ink-faint" aria-hidden /> Previsão de nuvens
        </h3>
        {a?.available && a.verdict && <StatusBadge tone={VERDICT[a.verdict].tone}>{VERDICT[a.verdict].label}</StatusBadge>}
      </div>
      {!inRange ? (
        <p className="text-sm text-ink-muted">A previsão só cobre os próximos 9 dias. Volte aqui perto da data da sessão.</p>
      ) : loading ? (
        <SkeletonCard lines={2} />
      ) : error ? (
        <Banner tone="warning">{error}</Banner>
      ) : a && !a.available ? (
        <p className="text-sm text-ink-muted">{a.message}</p>
      ) : (
        <>
          <p className="text-sm text-ink-muted">
            Nuvens em média {a?.average_cloud ?? "—"}% · {a?.clear_hours ?? 0} h com céu limpo (menos de 20%) · vento até {a?.max_wind_ms ?? "—"} m/s.
          </p>
          {a?.notes?.map((n) => (
            <Banner key={n} tone="info">
              {n}
            </Banner>
          ))}
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-ink-faint">
                  <th scope="col" className="py-1 text-left font-normal">Hora</th>
                  <th scope="col" className="py-1 text-right font-normal">Nuvens</th>
                  <th scope="col" className="py-1 text-right font-normal">Temp.</th>
                  <th scope="col" className="py-1 text-right font-normal">Orvalho</th>
                  <th scope="col" className="py-1 text-right font-normal">Vento</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line tabular-nums">
                {nightHours.map((h) => (
                  <tr key={h.t}>
                    <th scope="row" className="py-1 text-left font-medium text-ink">
                      {hourIn(h.t, profile.timezone)}
                    </th>
                    <td className="py-1 text-right text-ink">{h.cloud === null ? "—" : `${Math.round(h.cloud)}%`}</td>
                    <td className="py-1 text-right text-ink-muted">{h.temperature === null ? "—" : `${Math.round(h.temperature)}°C`}</td>
                    <td className="py-1 text-right text-ink-muted">{h.dew_point === null ? "—" : `${Math.round(h.dew_point)}°C`}</td>
                    <td className="py-1 text-right text-ink-muted">{h.wind === null ? "—" : `${Math.round(h.wind)} m/s`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-ink-faint">
            Previsão: MET Norway (CC BY 4.0) · atualizada a cada hora · noite de {localTime(profile.sun.sunset)} a {localTime(profile.sun.sunrise)}.
          </p>
        </>
      )}
    </Card>
  );
}
