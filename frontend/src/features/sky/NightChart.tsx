"use client";

/**
 * Gráfico da noite: altura no céu (0-90°) ao longo da noite, com faixas de crepúsculo e noite ao fundo.
 * Regras da skill dataviz: um eixo só, linhas de 2px, cor por entidade em ordem fixa (--viz-1 alvo, --viz-2 núcleo da
 * Via Láctea, --viz-3 Lua) mais traço diferente por série (identidade também sem cor: modo vermelho e impressão),
 * legenda + rótulo direto no ponto mais alto, cruz de leitura com dica (mouse e setas do teclado) e a tabela por hora.
 */
import { useMemo, useState } from "react";
import type { SeriesPoint } from "@/src/services/types";
import { localTime } from "@/src/utils/format";

const W = 720;
const H = 260;
const PAD = { l: 34, r: 12, t: 12, b: 26 };
const plotW = W - PAD.l - PAD.r;
const plotH = H - PAD.t - PAD.b;

type Key = "target" | "core" | "moon";
const SERIES: { key: Key; color: string; dash?: string }[] = [
  { key: "target", color: "var(--viz-1)" },
  { key: "core", color: "var(--viz-2)", dash: "7 4" },
  { key: "moon", color: "var(--viz-3)", dash: "2 4" },
];

function band(sun: number) {
  if (sun < -18) return "var(--viz-night)";
  if (sun < 0) return "var(--viz-twilight)";
  return null;
}

export function NightChart({ series, targetName }: { series: SeriesPoint[]; targetName?: string | null }) {
  const [hover, setHover] = useState<number | null>(null);

  // Mostra do pôr do Sol (menos 1 h) ao nascer (mais 1 h): o meio do dia não interessa.
  const data = useMemo(() => {
    const idx = series.map((p, i) => (p.sun < 0 ? i : -1)).filter((i) => i >= 0);
    if (!idx.length) return series;
    return series.slice(Math.max(0, idx[0] - 6), Math.min(series.length, idx[idx.length - 1] + 7));
  }, [series]);

  const names: Record<Key, string> = { target: targetName || "Alvo", core: "Núcleo da Via Láctea", moon: "Lua" };
  const active = SERIES.filter((s) => s.key !== "target" || (targetName && data.some((p) => p.target !== undefined)));
  const n = data.length;
  if (n < 2) return null;
  const x = (i: number) => PAD.l + (i / (n - 1)) * plotW;
  const y = (alt: number) => PAD.t + plotH - (Math.max(0, Math.min(90, alt)) / 90) * plotH;
  const step = plotW / (n - 1);

  const path = (key: Key) => {
    let d = "";
    let pen = false;
    data.forEach((p, i) => {
      const v = p[key];
      if (v === undefined || v < 0) {
        pen = false;
        return;
      }
      d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
      pen = true;
    });
    return d;
  };

  const peak = (key: Key) => {
    let best = -1;
    data.forEach((p, i) => {
      const v = p[key];
      if (v !== undefined && v > 5 && (best < 0 || v > (data[best][key] as number))) best = i;
    });
    return best;
  };

  const hourTicks = data.map((p, i) => ({ i, t: localTime(p.t) })).filter((h) => h.t.endsWith(":00") && Number(h.t.slice(0, 2)) % 2 === 0);
  const hp = hover !== null ? data[hover] : null;

  const onMove = (e: React.PointerEvent<SVGRectElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const rel = ((e.clientX - box.left) / box.width) * plotW;
    setHover(Math.max(0, Math.min(n - 1, Math.round(rel / step))));
  };
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      e.preventDefault();
      setHover((h) => Math.max(0, Math.min(n - 1, (h ?? Math.floor(n / 2)) + (e.key === "ArrowRight" ? 1 : -1))));
    } else if (e.key === "Escape") setHover(null);
  };

  return (
    <figure className="space-y-2">
      <figcaption className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-muted">
        {active.map((s) => (
          <span key={s.key} className="inline-flex items-center gap-1.5">
            <svg width="22" height="6" aria-hidden className="shrink-0">
              <line x1="1" y1="3" x2="21" y2="3" stroke={s.color} strokeWidth="2" strokeDasharray={s.dash} strokeLinecap="round" />
            </svg>
            {names[s.key]}
          </span>
        ))}
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="inline-block h-3 w-4 rounded-sm border border-line" style={{ background: "var(--viz-twilight)" }} />
          Crepúsculo
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="inline-block h-3 w-4 rounded-sm border border-line" style={{ background: "var(--viz-night)" }} />
          Noite escura
        </span>
      </figcaption>

      <div className="relative">
        <svg
          viewBox={`0 0 ${W} ${H}`}
          className="w-full rounded-lg border border-line bg-surface outline-none focus-visible:ring-2 focus-visible:ring-accent"
          role="img"
          aria-label="Altura no céu ao longo da noite. Use as setas para ler os valores."
          tabIndex={0}
          onKeyDown={onKey}
          onBlur={() => setHover(null)}
        >
          {data.map((p, i) => {
            const fill = band(p.sun);
            return fill ? <rect key={i} x={x(i) - step / 2} y={PAD.t} width={step + 0.5} height={plotH} fill={fill} /> : null;
          })}
          {[0, 30, 60, 90].map((a) => (
            <g key={a}>
              <line x1={PAD.l} x2={W - PAD.r} y1={y(a)} y2={y(a)} stroke="var(--line)" strokeWidth={a === 0 ? 1.5 : 1} />
              <text x={PAD.l - 6} y={y(a) + 4} textAnchor="end" fontSize="11" fill="var(--ink-faint)">
                {a}°
              </text>
            </g>
          ))}
          <text x={W - PAD.r} y={y(30) - 4} textAnchor="end" fontSize="10" fill="var(--ink-faint)">
            boa altura para foto (30°)
          </text>
          {hourTicks.map((h) => (
            <text key={h.i} x={x(h.i)} y={H - 8} textAnchor="middle" fontSize="11" fill="var(--ink-faint)">
              {h.t.slice(0, 2)}h
            </text>
          ))}
          {active.map((s) => (
            <path key={s.key} d={path(s.key)} fill="none" stroke={s.color} strokeWidth="2" strokeDasharray={s.dash} strokeLinecap="round" strokeLinejoin="round" />
          ))}
          {active.map((s) => {
            const i = peak(s.key);
            if (i < 0) return null;
            const v = data[i][s.key] as number;
            return (
              <g key={s.key}>
                <circle cx={x(i)} cy={y(v)} r="4" fill={s.color} stroke="var(--surface)" strokeWidth="2" />
                <text x={x(i)} y={y(v) - 9} textAnchor="middle" fontSize="11" fill="var(--ink-muted)" paintOrder="stroke" stroke="var(--surface)" strokeWidth="3">
                  {names[s.key]}
                </text>
              </g>
            );
          })}
          {hp && hover !== null && (
            <line x1={x(hover)} x2={x(hover)} y1={PAD.t} y2={PAD.t + plotH} stroke="var(--ink-faint)" strokeWidth="1" />
          )}
          <rect x={PAD.l} y={PAD.t} width={plotW} height={plotH} fill="transparent" onPointerMove={onMove} onPointerLeave={() => setHover(null)} />
        </svg>
        {hp && hover !== null && (
          <div
            className="pointer-events-none absolute top-2 z-10 min-w-40 rounded-lg border border-line bg-surface px-3 py-2 text-xs shadow-lg"
            style={{ left: `${Math.min(70, Math.max(2, (x(hover) / W) * 100 + 2))}%` }}
          >
            <p className="mb-1 text-ink-faint">
              {localTime(hp.t)} · {hp.sun < -18 ? "noite escura" : hp.sun < 0 ? "crepúsculo" : "dia"}
            </p>
            {active.map((s) => {
              const v = hp[s.key];
              return (
                <p key={s.key} className="flex items-center justify-between gap-3">
                  <span className="inline-flex items-center gap-1.5 text-ink-muted">
                    <svg width="14" height="6" aria-hidden>
                      <line x1="1" y1="3" x2="13" y2="3" stroke={s.color} strokeWidth="2" strokeDasharray={s.dash} />
                    </svg>
                    {names[s.key]}
                  </span>
                  <strong className="text-ink">{v === undefined ? "—" : v < 0 ? "abaixo do horizonte" : `${Math.round(v)}°`}</strong>
                </p>
              );
            })}
          </div>
        )}
      </div>

      <details className="no-print text-xs text-ink-muted">
        <summary className="cursor-pointer">Ver em tabela (hora a hora)</summary>
        <div className="mt-2 overflow-x-auto rounded-lg border border-line">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-line text-ink">
                <th scope="col" className="px-2 py-1.5">Hora</th>
                <th scope="col" className="px-2 py-1.5">Sol</th>
                {active.map((s) => (
                  <th key={s.key} scope="col" className="px-2 py-1.5">
                    {names[s.key]}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data
                .filter((p) => p.t.slice(14, 16) === "00")
                .map((p) => (
                  <tr key={p.t}>
                    <th scope="row" className="px-2 py-1 font-medium text-ink">
                      {localTime(p.t)}
                    </th>
                    <td className="px-2 py-1">{Math.round(p.sun)}°</td>
                    {active.map((s) => (
                      <td key={s.key} className="px-2 py-1">
                        {p[s.key] === undefined ? "—" : `${Math.round(p[s.key] as number)}°`}
                      </td>
                    ))}
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
