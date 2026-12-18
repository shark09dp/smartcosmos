"use client";

/** Guias de ajuda mais abertos (30 dias): mostra o que confunde. Só o id do guia é registrado, nada do que a pessoa digitou. */
import { Card, DataTable, EmptyState, ErrorState, SkeletonCard } from "@/src/components/ui";
import { useGuides } from "@/src/components/help/useGuides";
import { useLoad } from "@/src/hooks/useLoad";
import { api } from "@/src/services/http";

interface Row {
  guide_id: string;
  views: number;
  users: number;
  asks: number;
}

export function HelpStatsCard() {
  const guides = useGuides();
  const stats = useLoad(() => api<{ days: number; items: Row[] }>("/admin/help-stats?days=30"), []);
  const title = (id: string) => guides.find((g) => `${g.module}/${g.slug}` === id)?.title ?? id;

  return (
    <Card className="space-y-3">
      <h2 className="font-semibold text-ink">Ajuda mais aberta (30 dias)</h2>
      <p className="text-sm text-ink-muted">Guias abertos pelo F1, pela página da ajuda, pelo tour e pelo “Perguntar ao manual”. Muita abertura num guia costuma indicar uma tela confusa.</p>
      {stats.error ? (
        <ErrorState message={stats.error} onRetry={stats.reload} />
      ) : stats.loading || !stats.data ? (
        <SkeletonCard lines={3} />
      ) : stats.data.items.length === 0 ? (
        <EmptyState title="Nenhum guia aberto no período" text="Os números aparecem aqui assim que alguém abrir a ajuda (F1)." />
      ) : (
        <DataTable
          rows={stats.data.items.slice(0, 15)}
          rowKey={(r) => r.guide_id}
          columns={[
            { key: "g", header: "Guia", render: (r) => title(r.guide_id) },
            { key: "v", header: "Aberturas", render: (r) => r.views, className: "tabular-nums" },
            { key: "u", header: "Pessoas", render: (r) => r.users, className: "tabular-nums" },
            { key: "a", header: "Via pergunta", render: (r) => r.asks, className: "tabular-nums" },
          ]}
        />
      )}
    </Card>
  );
}
