"use client";

/** Mapa da faixa de totalidade (ou do anel) de um eclipse solar: continentes da Natural Earth (domínio público),
 *  projeção equirretangular, linha central e limites calculados pelo SmartCosmos. Aproximação: bom para saber se a
 *  faixa passa perto, não para escolher a rua. */
import { useMemo } from "react";
import { Banner, SkeletonCard } from "@/src/components/ui";
import { useLoad } from "@/src/hooks/useLoad";
import { api } from "@/src/services/http";
import type { EclipsePath } from "@/src/services/types";
import { formatInstant, formatNumber } from "@/src/utils/format";

type Pt = [number, number];
const X = (lon: number) => lon + 180;
const Y = (lat: number) => 90 - lat;

/** Quebra a linha onde ela cruza o antimeridiano (salto de longitude > 180°). */
function segments(points: Pt[]): Pt[][] {
  const out: Pt[][] = [];
  let cur: Pt[] = [];
  points.forEach((p, i) => {
    if (i > 0 && Math.abs(p[1] - points[i - 1][1]) > 180) {
      out.push(cur);
      cur = [];
    }
    cur.push(p);
  });
  if (cur.length) out.push(cur);
  return out.filter((s) => s.length > 1);
}

const line = (pts: Pt[]) => "M" + pts.map(([lat, lon]) => `${X(lon).toFixed(2)} ${Y(lat).toFixed(2)}`).join("L");

export function EclipseMap({ eventId, here, tz }: { eventId: string; here?: { lat: number; lon: number; name: string }; tz?: string }) {
  const data = useLoad(async () => {
    const [path, land] = await Promise.all([
      api<EclipsePath>(`/events/${eventId}/path`),
      fetch("/geo/land-110m.json").then((r) => (r.ok ? (r.json() as Promise<{ d: string }>) : { d: "" })),
    ]);
    return { path, land: land.d };
  }, [eventId]);

  const view = useMemo(() => {
    const p = data.data?.path;
    if (!p || !p.central.length) return null;
    const all: Pt[] = [...p.central.map((c) => [c[0], c[1]] as Pt), ...p.north, ...p.south];
    if (here) all.push([here.lat, here.lon]);
    const lons = all.map((q) => q[1]);
    const crosses = segments(p.central.map((c) => [c[0], c[1]] as Pt)).length > 1;
    // Faixa que cruza o antimeridiano: mostra o mundo todo; senão, enquadra a faixa com folga.
    let x0 = crosses ? 0 : X(Math.min(...lons)) - 12;
    let x1 = crosses ? 360 : X(Math.max(...lons)) + 12;
    let y0 = Y(Math.max(...all.map((q) => q[0]))) - 10;
    let y1 = Y(Math.min(...all.map((q) => q[0]))) + 10;
    // Proporção mínima 2:1 (fica legível no painel lateral).
    const w = x1 - x0;
    const h = y1 - y0;
    if (w < 2 * h) {
      const pad = (2 * h - w) / 2;
      x0 -= pad;
      x1 += pad;
    } else {
      const pad = (w / 2 - h) / 2;
      y0 -= pad;
      y1 += pad;
    }
    x0 = Math.max(0, x0);
    x1 = Math.min(360, x1);
    y0 = Math.max(0, y0);
    y1 = Math.min(180, y1);
    const band =
      !crosses && p.north.length > 1 && p.south.length > 1
        ? line(p.north) + "L" + [...p.south].reverse().map(([lat, lon]) => `${X(lon).toFixed(2)} ${Y(lat).toFixed(2)}`).join("L") + "Z"
        : null;
    return { box: `${x0} ${y0} ${x1 - x0} ${y1 - y0}`, band, size: (x1 - x0) / 120 };
  }, [data.data, here]);

  if (data.loading) return <SkeletonCard lines={4} />;
  if (data.error) return <Banner tone="warning">{data.error}</Banner>;
  const p = data.data!.path;
  if (!p.central.length) {
    return <p className="text-sm text-ink-muted">Eclipse parcial: a sombra central não toca a Terra, então não há faixa de totalidade.</p>;
  }
  const s = view!.size;
  const label = p.eclipse_type === "annular" ? "anel" : "totalidade";
  return (
    <figure className="space-y-2">
      <svg viewBox={view!.box} className="w-full rounded-lg border border-line bg-info-soft" role="img"
        aria-label={`Mapa da faixa de ${label} do eclipse`}>
        <path d={data.data!.land} className="fill-surface stroke-line" strokeWidth={0.3 * s} />
        {view!.band && <path d={view!.band} className="fill-accent" fillOpacity={0.35} />}
        {segments(p.north).map((seg, i) => (
          <path key={`n${i}`} d={line(seg)} className="stroke-accent" fill="none" strokeWidth={0.4 * s} />
        ))}
        {segments(p.south).map((seg, i) => (
          <path key={`s${i}`} d={line(seg)} className="stroke-accent" fill="none" strokeWidth={0.4 * s} />
        ))}
        {segments(p.central.map((c) => [c[0], c[1]] as Pt)).map((seg, i) => (
          <path key={`c${i}`} d={line(seg)} className="stroke-accent-strong" fill="none" strokeWidth={0.6 * s} strokeDasharray={`${2 * s} ${1 * s}`} />
        ))}
        {here && (
          <g>
            <circle cx={X(here.lon)} cy={Y(here.lat)} r={1.6 * s} className="fill-danger stroke-surface" strokeWidth={0.5 * s} />
            <title>{here.name}</title>
          </g>
        )}
      </svg>
      <figcaption className="text-xs text-ink-muted">
        Faixa de {label} {p.width_km ? `(~${formatNumber(p.width_km, 0)} km de largura no máximo)` : ""}: a sombra toca a Terra das{" "}
        {p.starts_at ? formatInstant(p.starts_at, tz) : "—"} às {p.ends_at ? formatInstant(p.ends_at, tz) : "—"}
        {tz ? ` (horário de ${tz})` : ""}.{here ? ` O ponto vermelho é ${here.name}.` : ""} Cálculo aproximado do SmartCosmos (Terra esférica):
        confira um mapa oficial antes de viajar. Continentes: Natural Earth.
      </figcaption>
    </figure>
  );
}
