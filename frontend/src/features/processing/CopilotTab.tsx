"use client";

/**
 * Copiloto IA: reescreve em linguagem simples os FATOS medidos (diagnóstico, empilhamento e tratamento) e sugere o que
 * fazer na próxima noite. Sempre marcado como gerado por IA. Nenhuma imagem, coordenada ou nome de arquivo é enviado.
 */
import { useState } from "react";
import { Bot, Sparkles } from "lucide-react";
import { Banner, Button, Card, EmptyState, Field, Select, StatusBadge, useToast } from "@/src/components/ui";
import { ApiError, api, json } from "@/src/services/http";
import type { Job } from "@/src/services/types";
import { formatDateTime } from "@/src/utils/format";
import { JobCard } from "./JobCard";

export function CopilotTab({ sessionId, jobs, hasFrames, refresh }: { sessionId: string; jobs: Job[]; hasFrames: boolean; refresh: () => void }) {
  const toast = useToast();
  const stacks = jobs.filter((j) => j.kind === "stack" && j.status === "done");
  const [stackId, setStackId] = useState<string>(stacks[0]?.id ?? "");
  const [busy, setBusy] = useState(false);
  const reports = jobs.filter((j) => j.kind === "copilot");

  const ask = async () => {
    setBusy(true);
    try {
      await api(`/sessions/${sessionId}/copilot`, { method: "POST", body: json({ stack_job_id: stackId || null }) });
      refresh();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível pedir o relatório.");
    } finally {
      setBusy(false);
    }
  };

  if (!hasFrames) {
    return <EmptyState icon={Bot} title="O Copiloto precisa dos dados da noite" text="Envie e analise os frames primeiro. O relatório explica o diagnóstico e sugere o que mudar na próxima sessão." help="processar/copiloto-ia" />;
  }

  return (
    <div className="space-y-4">
      <Card className="space-y-3">
        <p className="text-sm text-ink-muted">
          O Copiloto lê só os números medidos pelo SmartCosmos (métricas, diagnóstico, empilhamento e tratamento) e explica em linguagem simples. Nenhuma foto, local ou nome de arquivo é enviado ao provedor de IA.
        </p>
        <div className="flex flex-wrap items-end gap-3">
          {stacks.length > 0 && (
            <Field label="Incluir o empilhamento" className="w-72">
              <Select value={stackId} onChange={(e) => setStackId(e.target.value)}>
                <option value="">Só o diagnóstico dos frames</option>
                {stacks.map((s) => (
                  <option key={s.id} value={s.id}>
                    {formatDateTime(s.created_at)} · {s.result.used?.length ?? 0} frames
                  </option>
                ))}
              </Select>
            </Field>
          )}
          <Button icon={Sparkles} onClick={ask} loading={busy}>
            Gerar relatório
          </Button>
        </div>
      </Card>
      {reports.length === 0 && <Banner tone="info">Ainda não há relatórios nesta sessão.</Banner>}
      {reports.map((j) => (
        <JobCard key={j.id} job={j} onChanged={refresh}>
          {j.status === "done" && j.result.text && (
            <div className="space-y-2">
              <StatusBadge tone="accent">Gerado por IA{j.result.model ? ` · ${j.result.model}` : ""}</StatusBadge>
              <div className="whitespace-pre-wrap text-sm leading-relaxed text-ink">{j.result.text}</div>
              <p className="text-xs text-ink-faint">Texto escrito por IA a partir dos fatos medidos. Confira com o diagnóstico: os números de lá são os oficiais.</p>
            </div>
          )}
        </JobCard>
      ))}
    </div>
  );
}
