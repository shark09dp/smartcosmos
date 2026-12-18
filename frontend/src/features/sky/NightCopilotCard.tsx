"use client";

/** Copiloto da noite: a IA conta o plano salvo em linguagem de conversa (roteiro por horário, ajustes, cuidados).
 *  Só os fatos calculados vão para a IA: sem coordenadas nem nome do local. Sempre marcado como gerado por IA. */
import { useEffect, useState } from "react";
import { Bot, Loader2, Sparkles } from "lucide-react";
import { Banner, Button, Card, SkeletonCard, StatusBadge, useToast } from "@/src/components/ui";
import { useLoad } from "@/src/hooks/useLoad";
import { ApiError, api } from "@/src/services/http";
import type { Job } from "@/src/services/types";
import { formatDateTime } from "@/src/utils/format";

export function NightCopilotCard({ sessionId }: { sessionId: string }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const job = useLoad(() => api<Job | null>(`/sessions/${sessionId}/night-copilot`), [sessionId]);
  const j = job.data;
  const running = j?.status === "queued" || j?.status === "running";

  useEffect(() => {
    if (!running) return;
    const id = window.setTimeout(job.reload, 3000);
    return () => window.clearTimeout(id);
  }, [running, job.reload, j]);

  const ask = async () => {
    setBusy(true);
    try {
      job.setData(await api<Job>(`/sessions/${sessionId}/night-copilot`, { method: "POST" }));
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível chamar o Copiloto.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-ink">
          <Bot className="h-4 w-4" aria-hidden /> Copiloto da noite
        </h3>
        <Button size="sm" icon={Sparkles} onClick={ask} loading={busy} disabled={running}>
          {j?.status === "done" ? "Escrever de novo" : "Explicar a noite"}
        </Button>
      </div>
      {job.loading && !j ? (
        <SkeletonCard lines={3} />
      ) : job.error ? (
        <Banner tone="warning">{job.error}</Banner>
      ) : !j ? (
        <p className="text-sm text-ink-muted">
          A IA transforma o plano calculado num roteiro por horário, com a configuração da câmera e os cuidados da noite. Usa só os números do
          plano: nenhuma coordenada ou nome de local é enviado.
        </p>
      ) : running ? (
        <p className="flex items-center gap-2 text-sm text-ink-muted">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> O Copiloto está escrevendo…
        </p>
      ) : j.status === "failed" ? (
        <Banner tone="warning">{j.error || "O Copiloto não respondeu. Confira em Admin › IA se há um provedor para “Copiloto da noite”."}</Banner>
      ) : (
        <div className="space-y-2">
          <StatusBadge tone="accent">Gerado por IA{j.result.model ? ` · ${String(j.result.model)}` : ""}</StatusBadge>
          <div className="whitespace-pre-line text-sm text-ink">{j.result.text}</div>
          <p className="text-xs text-ink-faint">
            Escrito em {formatDateTime(j.finished_at ?? j.created_at)}. Confira os horários no plano acima: eles são a fonte; a IA só reescreve.
          </p>
        </div>
      )}
    </Card>
  );
}
