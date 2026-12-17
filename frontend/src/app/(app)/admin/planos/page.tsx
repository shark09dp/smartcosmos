"use client";

import { useState } from "react";
import { Pencil } from "lucide-react";
import { Banner, Button, Card, ErrorState, Field, Input, PageHeader, SkeletonCard, SlideOverDrawer, useToast } from "@/src/components/ui";
import { useLoad } from "@/src/hooks/useLoad";
import { ApiError, api, json } from "@/src/services/http";
import type { Plan } from "@/src/services/types";
import { formatBytes } from "@/src/utils/format";

const GB = 1024 ** 3;
const LIMITS: { key: keyof Plan; label: string; unit?: string; hint?: string }[] = [
  { key: "max_storage_bytes", label: "Armazenamento", unit: "GB" },
  { key: "max_lights_per_stack", label: "Frames (lights) por empilhamento" },
  { key: "max_export_px", label: "Exportação máxima", unit: "px", hint: "Maior lado da imagem exportada." },
  { key: "full_stacks_month", label: "Empilhamentos em alta resolução por mês" },
  { key: "ai_reports_month", label: "Relatórios do Copiloto por mês" },
  { key: "retention_days_raw", label: "Retenção dos originais", unit: "dias", hint: "Depois do empilhamento." },
];

function show(p: Plan, key: keyof Plan) {
  const v = p[key] as number | null;
  if (v === null) return "sem limite";
  return key === "max_storage_bytes" ? formatBytes(v) : v.toLocaleString("pt-BR");
}

export default function AdminPlanosPage() {
  const toast = useToast();
  const { data, error, loading, reload } = useLoad(() => api<Plan[]>("/admin/plans"));
  const [editing, setEditing] = useState<Plan | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const open = (p: Plan) => {
    setEditing(p);
    setFormError("");
    setValues(
      Object.fromEntries(
        LIMITS.map((l) => {
          const v = p[l.key] as number | null;
          return [l.key, v === null ? "" : String(l.key === "max_storage_bytes" ? v / GB : v)];
        }),
      ),
    );
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setSaving(true);
    setFormError("");
    const body: Record<string, number | null> = {};
    for (const l of LIMITS) {
      const raw = values[l.key]?.trim().replace(",", ".");
      body[l.key] = raw ? Math.round(Number(raw) * (l.key === "max_storage_bytes" ? GB : 1)) : null;
    }
    try {
      await api(`/admin/plans/${editing.code}`, { method: "PATCH", body: json(body) });
      toast.success("Plano atualizado. Vale na hora para todos os usuários dele.");
      setEditing(null);
      reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeader title="Planos e cotas" subtitle="Limites de cada plano. Campo vazio = sem limite. Mudanças valem na hora." />
      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : loading || !data ? (
        <SkeletonCard lines={6} />
      ) : (
        <div className="grid gap-4 md:grid-cols-3">
          {data.map((p) => (
            <Card key={p.code} className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-ink">{p.name}</h2>
                <Button size="sm" variant="ghost" icon={Pencil} onClick={() => open(p)} aria-label={`Editar ${p.name}`} />
              </div>
              <dl className="space-y-1 text-sm">
                {LIMITS.map((l) => (
                  <div key={l.key} className="flex justify-between gap-2">
                    <dt className="text-ink-muted">{l.label}</dt>
                    <dd className="text-right text-ink">{show(p, l.key)}</dd>
                  </div>
                ))}
              </dl>
            </Card>
          ))}
        </div>
      )}
      <SlideOverDrawer
        open={!!editing}
        onClose={() => setEditing(null)}
        title={`Editar plano ${editing?.name ?? ""}`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setEditing(null)}>
              Cancelar
            </Button>
            <Button type="submit" form="plan-form" loading={saving}>
              Salvar
            </Button>
          </>
        }
      >
        <form id="plan-form" onSubmit={save} className="space-y-4">
          {formError && <Banner tone="danger">{formError}</Banner>}
          {LIMITS.map((l) => (
            <Field key={l.key} label={l.unit ? `${l.label} (${l.unit})` : l.label} hint={l.hint ?? "Vazio = sem limite."}>
              <Input inputMode="decimal" value={values[l.key] ?? ""} onChange={(e) => setValues((v) => ({ ...v, [l.key]: e.target.value }))} />
            </Field>
          ))}
        </form>
      </SlideOverDrawer>
    </>
  );
}
