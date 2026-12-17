"use client";

import { Card, ErrorState, PageHeader, ProgressBar, SkeletonCard, StatusBadge } from "@/src/components/ui";
import { useLoad } from "@/src/hooks/useLoad";
import { api } from "@/src/services/http";
import type { Usage } from "@/src/services/types";
import { useSession } from "@/src/providers/SessionProvider";
import { formatUsage } from "@/src/utils/format";

export default function ContaPage() {
  const { me } = useSession();
  const { data, error, loading, reload } = useLoad(() => api<Usage>("/me/usage"));

  return (
    <>
      <PageHeader title="Plano e uso" subtitle="Seu plano e quanto você já usou das cotas neste mês." />
      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : loading || !data ? (
        <SkeletonCard lines={5} />
      ) : (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="space-y-2">
            <p className="text-xs uppercase tracking-wide text-ink-faint">Conta</p>
            <p className="font-medium text-ink">{me?.name}</p>
            <p className="text-sm text-ink-muted">{me?.email}</p>
            <p className="pt-2 text-sm">
              Plano <StatusBadge tone="accent">{data.plan.name}</StatusBadge>
            </p>
            <p className="text-sm text-ink-muted">Frames por empilhamento: {data.plan.max_lights_per_stack ?? "sem limite"}</p>
            <p className="text-sm text-ink-muted">Exportação máxima: {data.plan.max_export_px ? `${data.plan.max_export_px} px` : "resolução nativa"}</p>
          </Card>
          <Card className="space-y-5 lg:col-span-2" data-tour="cotas">
            <p className="text-xs uppercase tracking-wide text-ink-faint">Cotas · período {data.period}</p>
            {data.items.map((i) => (
              <div key={i.kind} className="space-y-1.5">
                <div className="flex flex-wrap justify-between gap-2 text-sm">
                  <span className="text-ink">{i.label}</span>
                  <span className="text-ink-muted">
                    {formatUsage(i.kind, i.used)} de {formatUsage(i.kind, i.limit)}
                    {i.reserved > 0 && ` · ${formatUsage(i.kind, i.reserved)} reservado`}
                  </span>
                </div>
                <ProgressBar value={i.used + i.reserved} max={i.limit} />
              </div>
            ))}
          </Card>
        </div>
      )}
    </>
  );
}
