"use client";

/** Provedores de IA: compõe os cards dos provedores, o geral (interruptor e preços), o roteamento e o uso do mês. */
import { useState } from "react";
import { Power } from "lucide-react";
import { Banner, Button, Card, DataTable, ErrorState, Field, PageHeader, SkeletonCard, StatusBadge, Textarea, useToast } from "@/src/components/ui";
import { ProviderCard } from "@/src/features/admin-ai/ProviderCard";
import { RoutingTable } from "@/src/features/admin-ai/RoutingTable";
import { useLoad } from "@/src/hooks/useLoad";
import { ApiError, api, json } from "@/src/services/http";
import type { AIOverview, Plan, RoutingRow } from "@/src/services/types";

interface UsageRow {
  provider: string;
  model: string;
  status: string;
  calls: number;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
}

export default function AdminIaPage() {
  const toast = useToast();
  const { data, error, loading, reload } = useLoad(async () => {
    const [overview, routing, plans, usage] = await Promise.all([
      api<AIOverview>("/admin/ai"),
      api<RoutingRow[]>("/admin/ai/routing"),
      api<Plan[]>("/admin/plans"),
      api<UsageRow[]>("/admin/ai/usage"),
    ]);
    return { overview, routing, plans, usage };
  });
  const [prices, setPrices] = useState<string | null>(null);

  const general = async (body: Record<string, unknown>, ok: string) => {
    try {
      await api("/admin/ai/general", { method: "PUT", body: json(body) });
      toast.success(ok);
      reload();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  };

  const savePrices = () => {
    try {
      general({ prices: JSON.parse(prices ?? "{}") }, "Preços salvos.");
      setPrices(null);
    } catch {
      toast.error("JSON inválido. Formato: {\"modelo\": {\"input\": 0.3, \"output\": 2.5}}");
    }
  };

  return (
    <>
      <PageHeader title="Provedores de IA" subtitle="Uma chave por provedor, do sistema. As chaves ficam criptografadas e nunca voltam para a tela." />
      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : loading || !data ? (
        <SkeletonCard lines={8} />
      ) : (
        <div className="space-y-6">
          {!data.overview.crypto_ready && (
            <Banner tone="danger" title="Criptografia não configurada">
              Defina FIELD_ENCRYPTION_KEYS no .env (veja .env.example) e reinicie a API. Sem ela, nenhuma chave pode ser guardada.
            </Banner>
          )}
          <Card className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="font-medium text-ink">
                Copiloto de IA <StatusBadge tone={data.overview.ai_enabled ? "success" : "neutral"}>{data.overview.ai_enabled ? "ligado" : "desligado"}</StatusBadge>
              </p>
              <p className="text-sm text-ink-muted">
                Modo de licenciamento: <StatusBadge tone={data.overview.license_mode === "personal" ? "warning" : "success"}>{data.overview.license_mode}</StatusBadge>
              </p>
            </div>
            <Button icon={Power} variant={data.overview.ai_enabled ? "danger" : "primary"} onClick={() => general({ ai_enabled: !data.overview.ai_enabled }, data.overview.ai_enabled ? "IA desligada para todos." : "IA ligada.")}>
              {data.overview.ai_enabled ? "Desligar IA" : "Ligar IA"}
            </Button>
          </Card>
          <div className="grid gap-4 lg:grid-cols-2">
            {data.overview.providers.map((p) => (
              <ProviderCard key={p.provider} p={p} licenseMode={data.overview.license_mode} onChanged={reload} />
            ))}
          </div>
          <RoutingTable key={JSON.stringify(data.routing)} initial={data.routing} plans={data.plans} providers={data.overview.providers} tasks={data.overview.tasks} />
          <Card className="space-y-3">
            <h2 className="font-semibold text-ink">Preços por modelo</h2>
            <p className="text-sm text-ink-muted">US$ por milhão de tokens, conforme a página de preços do provedor. Usado para o custo estimado e o teto mensal.</p>
            <Field label="Tabela (JSON)">
              <Textarea rows={5} className="font-mono" value={prices ?? JSON.stringify(data.overview.prices, null, 2)} onChange={(e) => setPrices(e.target.value)} />
            </Field>
            <Button variant="secondary" onClick={savePrices} disabled={prices === null}>
              Salvar preços
            </Button>
          </Card>
          <section className="space-y-2">
            <h2 className="font-semibold text-ink">Uso neste mês</h2>
            {data.usage.length === 0 ? (
              <p className="text-sm text-ink-muted">Nenhuma chamada à IA neste mês.</p>
            ) : (
              <DataTable
                rows={data.usage}
                rowKey={(r) => `${r.provider}-${r.model}-${r.status}`}
                columns={[
                  { key: "p", header: "Provedor", render: (r) => r.provider },
                  { key: "m", header: "Modelo", render: (r) => r.model },
                  { key: "s", header: "Situação", render: (r) => <StatusBadge tone={r.status === "ok" ? "success" : "danger"}>{r.status}</StatusBadge> },
                  { key: "c", header: "Chamadas", render: (r) => r.calls },
                  { key: "t", header: "Tokens (entrada/saída)", render: (r) => `${r.tokens_in.toLocaleString("pt-BR")} / ${r.tokens_out.toLocaleString("pt-BR")}` },
                  { key: "u", header: "Custo estimado", render: (r) => `US$ ${r.cost_usd.toFixed(4)}` },
                ]}
              />
            )}
          </section>
        </div>
      )}
    </>
  );
}
