"use client";

/** Marca retângulos sobre a foto arrastando (mouse, toque ou caneta). Valores em fração da largura e da altura. */
import { useRef, useState } from "react";
import { X } from "lucide-react";
import { useToast } from "@/src/components/ui";

export interface Region {
  x: number;
  y: number;
  w: number;
  h: number;
}

const MAX = 12;
const MIN = 0.005;
const box = (r: Region) => ({ left: `${r.x * 100}%`, top: `${r.y * 100}%`, width: `${r.w * 100}%`, height: `${r.h * 100}%` });

export function RegionPicker({ src, regions, onChange }: { src: string; regions: Region[]; onChange: (r: Region[]) => void }) {
  const toast = useToast();
  const area = useRef<HTMLDivElement>(null);
  const start = useRef<{ x: number; y: number } | null>(null);
  const [draft, setDraft] = useState<Region | null>(null);

  const at = (e: React.PointerEvent) => {
    const r = area.current!.getBoundingClientRect();
    const f = (v: number) => Math.min(1, Math.max(0, v));
    return { x: f((e.clientX - r.left) / r.width), y: f((e.clientY - r.top) / r.height) };
  };
  const finish = () => {
    if (draft && draft.w > MIN && draft.h > MIN) {
      if (regions.length >= MAX) toast.error(`Marque até ${MAX} áreas por vez.`);
      else onChange([...regions, draft]);
    }
    start.current = null;
    setDraft(null);
  };

  return (
    <div
      ref={area}
      className="relative mx-auto w-fit max-w-full cursor-crosshair touch-none select-none overflow-hidden rounded-lg border border-line"
      onPointerDown={(e) => {
        e.currentTarget.setPointerCapture(e.pointerId);
        start.current = at(e);
      }}
      onPointerMove={(e) => {
        const s = start.current;
        if (!s) return;
        const p = at(e);
        setDraft({ x: Math.min(s.x, p.x), y: Math.min(s.y, p.y), w: Math.abs(p.x - s.x), h: Math.abs(p.y - s.y) });
      }}
      onPointerUp={finish}
      onPointerCancel={finish}
    >
      {/* eslint-disable-next-line @next/next/no-img-element -- link assinado da API, outra origem */}
      <img src={src} alt="Foto para marcar as áreas" draggable={false} className="block max-h-[65vh] max-w-full" />
      {regions.map((r, i) => (
        <div key={i} style={box(r)} className="absolute border-2 border-accent bg-accent-soft/40">
          <button
            type="button"
            aria-label={`Remover a área ${i + 1}`}
            onPointerDown={(e) => e.stopPropagation()}
            onClick={() => onChange(regions.filter((_, k) => k !== i))}
            className="absolute right-0 top-0 rounded-bl bg-surface p-0.5 text-ink"
          >
            <X className="h-3.5 w-3.5" aria-hidden />
          </button>
        </div>
      ))}
      {draft && <div style={box(draft)} className="pointer-events-none absolute border-2 border-dashed border-accent" />}
    </div>
  );
}
