"use client";

/**
 * Componentes de imagem e controles finos (Fases 3 e 4): foto da API, comparação antes/depois, slider e caixa de marcar.
 * Fotos usam <img> comum: vêm de links assinados da API (outra origem), sem otimização do Next. No modo vermelho o
 * filtro global de globals.css (img) também as deixa vermelhas.
 */
import { useCallback, useRef, useState } from "react";
import { ImageOff } from "lucide-react";
import { cn } from "./core";

export function Photo({ src, alt, className, fit = "cover" }: { src: string | null | undefined; alt: string; className?: string; fit?: "cover" | "contain" }) {
  const [failed, setFailed] = useState(false);
  if (!src || failed) {
    return (
      <div className={cn("flex items-center justify-center bg-surface-muted text-ink-faint", className)} aria-label={alt}>
        <ImageOff className="h-5 w-5" aria-hidden />
      </div>
    );
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element -- link assinado da API, outra origem
    <img src={src} alt={alt} loading="lazy" onError={() => setFailed(true)} className={cn("bg-surface-muted", fit === "cover" ? "object-cover" : "object-contain", className)} />
  );
}

/** Antes/depois: arraste a divisória (ou use as setas do teclado) para comparar as duas imagens alinhadas. */
export function BeforeAfter({ before, after, beforeLabel = "Antes", afterLabel = "Depois" }: { before: string; after: string; beforeLabel?: string; afterLabel?: string }) {
  const [pos, setPos] = useState(50);
  const box = useRef<HTMLDivElement>(null);
  const move = useCallback((clientX: number) => {
    const r = box.current?.getBoundingClientRect();
    if (r) setPos(Math.min(100, Math.max(0, ((clientX - r.left) / r.width) * 100)));
  }, []);
  return (
    <div
      ref={box}
      className="relative select-none overflow-hidden rounded-xl border border-line bg-surface-muted"
      onPointerDown={(e) => {
        (e.target as HTMLElement).setPointerCapture?.(e.pointerId);
        move(e.clientX);
      }}
      onPointerMove={(e) => e.buttons === 1 && move(e.clientX)}
    >
      {/* eslint-disable-next-line @next/next/no-img-element -- link assinado da API */}
      <img src={after} alt={afterLabel} className="block w-full" draggable={false} />
      <div className="absolute inset-0 overflow-hidden" style={{ clipPath: `inset(0 ${100 - pos}% 0 0)` }}>
        {/* eslint-disable-next-line @next/next/no-img-element -- link assinado da API */}
        <img src={before} alt={beforeLabel} className="block w-full" draggable={false} />
      </div>
      <div className="pointer-events-none absolute inset-y-0 w-0.5 bg-accent" style={{ left: `${pos}%` }} />
      <button
        type="button"
        role="slider"
        aria-label="Divisória antes e depois"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(pos)}
        onKeyDown={(e) => {
          if (e.key === "ArrowLeft") setPos((p) => Math.max(0, p - 5));
          if (e.key === "ArrowRight") setPos((p) => Math.min(100, p + 5));
        }}
        className="absolute top-1/2 h-8 w-8 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-accent bg-surface focus-visible:outline-2 focus-visible:outline-accent"
        style={{ left: `${pos}%` }}
      />
      <span className="pointer-events-none absolute left-2 top-2 rounded bg-surface px-2 py-0.5 text-xs text-ink">{beforeLabel}</span>
      <span className="pointer-events-none absolute right-2 top-2 rounded bg-surface px-2 py-0.5 text-xs text-ink">{afterLabel}</span>
    </div>
  );
}

/** Slider com rótulo e valor ao lado. `format` controla como o número aparece. */
export function Slider({
  label, value, min, max, step = 0.05, onChange, format, hint, disabled,
}: {
  label: string; value: number; min: number; max: number; step?: number; onChange: (v: number) => void;
  format?: (v: number) => string; hint?: string; disabled?: boolean;
}) {
  return (
    <label className="block space-y-1">
      <span className="flex items-center justify-between text-sm font-medium text-ink">
        {label}
        <span className="tabular-nums text-ink-muted">{format ? format(value) : value}</span>
      </span>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-[var(--accent)] disabled:opacity-50"
      />
      {hint && <span className="block text-xs text-ink-faint">{hint}</span>}
    </label>
  );
}

export function Checkbox({ checked, onChange, label, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: React.ReactNode; disabled?: boolean }) {
  return (
    <label className={cn("flex cursor-pointer items-center gap-2 text-sm text-ink", disabled && "cursor-not-allowed opacity-50")}>
      <input type="checkbox" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} className="h-4 w-4 accent-[var(--accent)]" />
      {label}
    </label>
  );
}
