"use client";

/** Cartão de um processamento: situação, progresso, erro e ações (cancelar, excluir, baixar). */
import { Download, Square, Trash2 } from "lucide-react";
import { Banner, Button, Card, ProgressBar, StatusBadge, useConfirm, useToast } from "@/src/components/ui";
import { ApiError, api, fileUrl } from "@/src/services/http";
import type { Job } from "@/src/services/types";
import { formatDateTime } from "@/src/utils/format";
import { FORMAT_LABEL, JOB_KIND, JOB_STATUS, isActive, seconds } from "./labels";

export function JobCard({ job, onChanged, children }: { job: Job; onChanged: () => void; children?: React.ReactNode }) {
  const toast = useToast();
  const confirm = useConfirm();
  const st = JOB_STATUS[job.status];

  const cancel = async () => {
    try {
      await api(`/jobs/${job.id}/cancel`, { method: "POST" });
      toast.info("Pedido de cancelamento enviado.");
      onChanged();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível cancelar.");
    }
  };

  const remove = async () => {
    const ok = await confirm({ title: "Excluir este resultado?", text: "Os arquivos gerados (e os tratamentos feitos a partir dele) serão apagados e o espaço volta para a sua cota.", confirmLabel: "Excluir", danger: true });
    if (!ok) return;
    try {
      await api(`/jobs/${job.id}`, { method: "DELETE" });
      toast.success("Resultado excluído.");
      onChanged();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível excluir.");
    }
  };

  const downloads = Object.entries(job.urls).filter(([k]) => k in FORMAT_LABEL);
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-medium text-ink">{JOB_KIND[job.kind]}</p>
          <p className="text-xs text-ink-faint">
            {formatDateTime(job.created_at)}
            {job.duration_s != null && ` · levou ${seconds(job.duration_s)}`}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
          {isActive(job.status) ? (
            <Button size="sm" variant="ghost" icon={Square} onClick={cancel}>
              Cancelar
            </Button>
          ) : (
            <Button size="sm" variant="ghost" icon={Trash2} onClick={remove} aria-label="Excluir resultado" />
          )}
        </div>
      </div>
      {isActive(job.status) && (
        <div className="space-y-1">
          <ProgressBar value={job.progress} max={100} tone="accent" />
          <p className="text-xs text-ink-muted">{job.stage ?? (job.status === "queued" ? "Esperando a vez na fila…" : "Começando…")}</p>
        </div>
      )}
      {job.status === "failed" && job.error && <Banner tone="danger">{job.error}</Banner>}
      {children}
      {job.status === "done" && downloads.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {downloads.map(([k, url]) => (
            <a key={k} href={fileUrl(url)} className="inline-flex h-8 items-center gap-1 rounded-lg border border-line bg-surface-muted px-3 text-sm text-ink hover:border-accent" download>
              <Download className="h-4 w-4" aria-hidden /> {FORMAT_LABEL[k]}
            </a>
          ))}
        </div>
      )}
    </Card>
  );
}
