"use client";

/** Conferência antes de processar: o método sugerido (Lua, mosaico, vídeo ou planeta, céu profundo ou melhor foto), a troca e os avisos. */
import { useState } from "react";
import { Ruler, ScanSearch } from "lucide-react";
import { Banner, Button, Skeleton, StatusBadge, cn, useToast } from "@/src/components/ui";
import { ApiError, api, json } from "@/src/services/http";
import type { Frame, Preflight, StackMode } from "@/src/services/types";
import { SEVERITY_TONE } from "./labels";

const SEV_LABEL = { danger: "Grave", warning: "Atenção", info: "Dica" } as const;

export function PreflightPanel({ sessionId, data, failed, onRetry, onMode, refresh }: {
  sessionId: string; data: Preflight | null; failed: boolean; onRetry: () => void; onMode: (m: StackMode | "auto") => void; refresh: () => void;
}) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);

  const measureAgain = async () => {
    setBusy(true);
    try {
      const frames = await api<Frame[]>(`/sessions/${sessionId}/frames`);
      const ids = frames.filter((f) => f.frame_type === "light" && (f.status === "ready" || f.status === "failed")).map((f) => f.id);
      await api(`/sessions/${sessionId}/frames/bulk`, { method: "POST", body: json({ ids, action: "reanalyze" }) });
      toast.success("Medindo as fotos de novo. Esta tela atualiza sozinha.");
      refresh();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível medir de novo.");
    } finally {
      setBusy(false);
    }
  };

  if (failed && !data) {
    return (
      <Banner tone="warning" action={<Button size="sm" variant="secondary" onClick={onRetry}>Tentar de novo</Button>}>
        Não foi possível conferir as fotos antes do processamento.
      </Banner>
    );
  }
  if (!data) return <Skeleton className="h-24" />;

  return (
    <div className="space-y-3 rounded-lg border border-line p-3">
      <div className="flex flex-wrap items-center gap-2">
        <ScanSearch className="h-4 w-4 text-ink-muted" aria-hidden />
        <p className="text-sm font-medium text-ink">Método de processamento</p>
        <StatusBadge tone="accent">Sugerido: {data.suggested_label}</StatusBadge>
      </div>
      <p className="text-sm text-ink-muted">Por quê: {data.reason}.</p>
      <div className="flex flex-wrap gap-2">
        {data.modes.map((m) => (
          <button
            key={m.key}
            type="button"
            aria-pressed={data.mode === m.key}
            onClick={() => onMode(m.key === data.suggested ? "auto" : m.key)}
            className={cn("rounded-lg border px-3 py-1.5 text-sm", data.mode === m.key ? "border-accent bg-accent-soft text-accent-ink" : "border-line text-ink-muted hover:text-ink")}
          >
            {m.label}
          </button>
        ))}
      </div>
      <p className="text-sm text-ink">
        {data.mode === "single" ? `O sistema escolhe a melhor entre ${data.use_ids.length} foto(s).` : `Candidatos: ${data.use_ids.length} arquivo(s).`}
      </p>
      {data.warnings.length > 0 && (
        <ul className="space-y-2">
          {data.warnings.map((w) => (
            <li key={w.code} className="flex gap-3">
              <span className="shrink-0">
                <StatusBadge tone={SEVERITY_TONE[w.severity]}>{SEV_LABEL[w.severity]}</StatusBadge>
              </span>
              <div>
                <p className="text-sm font-medium text-ink">{w.title}</p>
                <p className="text-sm text-ink-muted">{w.detail}</p>
                {w.code === "reanalyze" && (
                  <Button size="sm" variant="secondary" icon={Ruler} className="mt-2" onClick={measureAgain} loading={busy}>
                    Medir de novo
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
