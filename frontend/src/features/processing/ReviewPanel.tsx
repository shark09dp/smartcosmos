"use client";

/** Avaliação visual: a IA olha a prévia, aponta defeitos e sugere ajustes. Só o clique da pessoa aplica, e quem trata é o nosso algoritmo. */
import { useState } from "react";
import { Check, ScanEye } from "lucide-react";
import { Banner, Button, Card, ProgressBar, StatusBadge, useToast } from "@/src/components/ui";
import type { Tone } from "@/src/components/ui";
import { ApiError, api } from "@/src/services/http";
import type { Job, ProcessParams } from "@/src/services/types";
import { isActive } from "./labels";

const SEVERITY: Record<string, { label: string; tone: Tone }> = {
  leve: { label: "Leve", tone: "info" },
  media: { label: "Médio", tone: "warning" },
  grave: { label: "Grave", tone: "danger" },
};
const BETTER = { tratada: "a tratada está melhor", sem_tratamento: "a foto sem tratamento está melhor", iguais: "as duas estão equivalentes" } as const;
const n2 = (v: number) => v.toLocaleString("pt-BR", { maximumFractionDigits: 2 });

export function ReviewPanel({ treated, jobs, onApply, refresh }: { treated: Job; jobs: Job[]; onApply: (preset: string, params: ProcessParams) => void; refresh: () => void }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const job = jobs.find((j) => j.kind === "photo_review" && j.source_job_id === treated.id);
  const running = !!job && isActive(job.status);
  const r = job?.status === "done" ? job.result.review : undefined;

  const ask = async () => {
    setBusy(true);
    try {
      await api(`/jobs/${treated.id}/review`, { method: "POST" });
      refresh();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível pedir a avaliação.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-ink">
          <ScanEye className="h-4 w-4" aria-hidden /> Avaliação visual da IA
        </h3>
        <Button size="sm" variant="secondary" onClick={ask} loading={busy || running}>
          {r ? "Avaliar de novo" : "Avaliar com IA"}
        </Button>
      </div>
      <p className="text-xs text-ink-faint">
        Uma cópia reduzida desta foto é enviada ao provedor de IA, sem local, data nem dados da câmera. Na chave gratuita do Gemini, o Google pode usar o que é enviado para melhorar os produtos dele.
      </p>
      {running && (
        <div className="space-y-1">
          <ProgressBar value={job.progress} max={100} tone="accent" />
          <p className="text-xs text-ink-muted">{job.stage ?? "Esperando a vez na fila…"}</p>
        </div>
      )}
      {job?.status === "failed" && <Banner tone="danger">{job.error}</Banner>}
      {r && (
        <div className="space-y-3 text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone="accent">Gerado por IA{r.model ? ` · ${r.model}` : ""}</StatusBadge>
            {r.score != null && <StatusBadge tone={r.score >= 7 ? "success" : r.score >= 5 ? "warning" : "danger"}>Nota {r.score} de 10</StatusBadge>}
            {r.better && <span className="text-ink-muted">Para a IA, {BETTER[r.better]}.</span>}
          </div>
          <p className="text-ink">{r.summary}</p>
          {r.strengths.length > 0 && (
            <ul className="space-y-1 text-ink-muted">
              {r.strengths.map((s) => (
                <li key={s} className="flex gap-2">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-success" aria-hidden /> {s}
                </li>
              ))}
            </ul>
          )}
          {r.issues.length > 0 && (
            <ul className="space-y-2">
              {r.issues.map((i, k) => (
                <li key={k} className="flex gap-3">
                  <span className="shrink-0">
                    <StatusBadge tone={SEVERITY[i.severity]?.tone ?? "info"}>{SEVERITY[i.severity]?.label ?? i.severity}</StatusBadge>
                  </span>
                  <div>
                    <p className="font-medium text-ink">
                      {i.title}
                      {i.where && <span className="font-normal text-ink-faint"> · {i.where}</span>}
                    </p>
                    <p className="text-ink-muted">{i.detail}</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
          {r.adjustments.length > 0 ? (
            <div className="space-y-2 rounded-lg border border-line p-3">
              <p className="font-medium text-ink">Ajustes sugeridos</p>
              <ul className="space-y-1">
                {r.adjustments.map((a) => (
                  <li key={a.param} className="text-ink-muted">
                    <span className="text-ink">
                      {a.label}: {n2(a.current)} → {n2(a.value)}
                    </span>
                    {a.reason && `. ${a.reason}`}
                  </li>
                ))}
              </ul>
              <Button size="sm" onClick={() => onApply(String(treated.params.preset), { ...(treated.params.params as ProcessParams), ...r.params })}>
                Aplicar e gerar nova prévia
              </Button>
              <p className="text-xs text-ink-faint">A IA só sugere. Quem trata a foto é o SmartCosmos, dentro dos limites do preset.</p>
            </div>
          ) : (
            <p className="text-ink-muted">Nenhum ajuste sugerido.</p>
          )}
          {r.next_capture && (
            <p className="text-ink-muted">
              <span className="font-medium text-ink">Na próxima captura:</span> {r.next_capture}
            </p>
          )}
        </div>
      )}
    </Card>
  );
}
