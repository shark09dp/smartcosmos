"use client";

import { useState } from "react";
import { Activity, Database, RadioTower, Send } from "lucide-react";
import { Button, Card, DataTable, ErrorState, KpiCard, PageHeader, SkeletonCard, StatusBadge, useToast } from "@/src/components/ui";
import { useLoad } from "@/src/hooks/useLoad";
import { ApiError, api } from "@/src/services/http";

interface SystemStatus {
  database: boolean;
  broker: boolean;
  workers: Record<string, string[]>;
  license_mode: string;
  environment: string;
}

interface TaskState {
  id: string;
  state: string;
  result: { queue: string; worker: string } | null;
}

const QUEUES = ["light", "heavy", "ai"] as const;
const QUEUE_LABEL: Record<string, string> = { light: "Leve", heavy: "Pesada", ai: "IA" };

export default function AdminSistemaPage() {
  const toast = useToast();
  const { data, error, loading, reload } = useLoad(() => api<SystemStatus>("/admin/system"));
  const [pings, setPings] = useState<Record<string, TaskState | null>>({});
  const [running, setRunning] = useState(false);

  const pingQueues = async () => {
    setRunning(true);
    setPings({});
    try {
      const sent = await api<Record<string, string>>("/admin/system/ping-queues", { method: "POST" });
      const deadline = Date.now() + 20000;
      const pending = new Set(Object.keys(sent));
      while (pending.size && Date.now() < deadline) {
        await new Promise((r) => setTimeout(r, 800));
        for (const q of Array.from(pending)) {
          const st = await api<TaskState>(`/admin/system/tasks/${sent[q]}`);
          setPings((p) => ({ ...p, [q]: st }));
          if (st.state === "SUCCESS" || st.state === "FAILURE") pending.delete(q);
        }
      }
      if (pending.size) toast.error(`Sem resposta: ${Array.from(pending).map((q) => QUEUE_LABEL[q]).join(", ")}. Confira os workers (docker compose ps).`);
      else toast.success("As três filas responderam.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível testar as filas.");
    } finally {
      setRunning(false);
    }
  };

  const covered = (q: string) => Object.values(data?.workers ?? {}).some((qs) => qs.includes(q));

  return (
    <>
      <PageHeader
        title="Sistema e filas"
        subtitle="Saúde do banco, da fila e dos workers."
        actions={
          <>
            <Button variant="secondary" onClick={reload}>
              Atualizar
            </Button>
            <Button icon={Send} onClick={pingQueues} loading={running} data-tour="testar-filas">
              Testar filas
            </Button>
          </>
        }
      />
      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : loading || !data ? (
        <SkeletonCard lines={5} />
      ) : (
        <div className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-3">
            <KpiCard icon={Database} label="Banco de dados" value={data.database ? "No ar" : "Fora do ar"} tone={data.database ? "success" : "danger"} />
            <KpiCard icon={RadioTower} label="Fila (Redis)" value={data.broker ? "No ar" : "Sem resposta"} tone={data.broker ? "success" : "danger"} />
            <KpiCard icon={Activity} label="Modo de licença" value={data.license_mode} hint={`ambiente: ${data.environment}`} tone={data.license_mode === "personal" ? "warning" : "success"} />
          </div>
          <Card className="space-y-3">
            <h2 className="font-semibold text-ink">Filas</h2>
            <DataTable
              rows={[...QUEUES]}
              rowKey={(q) => q}
              columns={[
                { key: "q", header: "Fila", render: (q) => `${QUEUE_LABEL[q]} (${q})` },
                { key: "w", header: "Worker conectado", render: (q) => <StatusBadge tone={covered(q) ? "success" : "danger"}>{covered(q) ? "sim" : "não"}</StatusBadge> },
                {
                  key: "p",
                  header: "Teste",
                  render: (q) => {
                    const st = pings[q];
                    if (!st) return <span className="text-ink-faint">—</span>;
                    return st.state === "SUCCESS" ? <StatusBadge tone="success">respondeu ({st.result?.worker})</StatusBadge> : <StatusBadge tone="warning">{st.state}</StatusBadge>;
                  },
                },
              ]}
            />
          </Card>
        </div>
      )}
    </>
  );
}
