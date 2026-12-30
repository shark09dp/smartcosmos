"use client";

/** Roteamento: para cada tarefa × plano, provedor e modelo principal e uma reserva. Modelos vêm do teste de conexão. */
import { useState } from "react";
import { Save } from "lucide-react";
import { Button, Card, Select, useToast } from "@/src/components/ui";
import { ApiError, api, json } from "@/src/services/http";
import type { AIProviderInfo, Plan, ProviderName, RoutingRow } from "@/src/services/types";

import { MODEL_STATUS } from "./ProviderCard";

export const TASK_LABEL: Record<string, string> = {
  copilot_report: "Relatório do Copiloto",
  frame_tips: "Dicas por frame",
  session_advice: "Copiloto da noite (planejador)",
  treatment_advice: "Assistente de tratamento",
  help_answer: "Pergunte ao manual",
  photo_review: "Avaliação visual da foto",
  creative_image: "Modo criativo (imagem, chave paga)",
};

export function RoutingTable({ initial, plans, providers, tasks }: { initial: RoutingRow[]; plans: Plan[]; providers: AIProviderInfo[]; tasks: string[] }) {
  const toast = useToast();
  const [rows, setRows] = useState<RoutingRow[]>(initial);
  const [saving, setSaving] = useState(false);

  const find = (task: string, plan: string) => rows.find((r) => r.task === task && r.plan_code === plan);
  const modelsOf = (prov: ProviderName | null, task: string) =>
    (providers.find((p) => p.provider === prov)?.available_models ?? []).filter((m) => (m.kind === "image") === (task === "creative_image"));

  const patch = (task: string, plan: string, change: Partial<RoutingRow>) =>
    setRows((rs) => {
      const cur = rs.find((r) => r.task === task && r.plan_code === plan) ?? {
        task, plan_code: plan, provider: "gemini" as ProviderName, model: "", fallback_provider: null, fallback_model: null, max_output_tokens: 1200, temperature: 0.3,
      };
      const next = { ...cur, ...change };
      return [...rs.filter((r) => !(r.task === task && r.plan_code === plan)), next];
    });

  const save = async () => {
    const complete = rows.filter((r) => r.model);
    setSaving(true);
    try {
      setRows(await api<RoutingRow[]>("/admin/ai/routing", { method: "PUT", body: json(complete) }));
      toast.success("Roteamento salvo.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    } finally {
      setSaving(false);
    }
  };

  const modelSelect = (task: string, prov: ProviderName | null, value: string | null, onChange: (v: string) => void, label: string) => {
    const models = modelsOf(prov, task);
    return (
      <Select value={value ?? ""} onChange={(e) => onChange(e.target.value)} aria-label={label} disabled={!prov}>
        <option value="">{models.length ? "Escolha o modelo" : task === "creative_image" ? "Nenhum modelo de imagem" : "Teste a conexão para listar"}</option>
        {value && !models.some((m) => m.id === value) && <option value={value}>{value}</option>}
        {models.map((m) => (
          <option key={m.id} value={m.id}>
            {m.id}
            {m.status && m.status !== "ok" ? ` (${MODEL_STATUS[m.status].label})` : ""}
          </option>
        ))}
      </Select>
    );
  };

  return (
    <Card className="space-y-4" data-tour="roteamento">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold text-ink">Roteamento por tarefa e plano</h2>
        <Button icon={Save} onClick={save} loading={saving}>
          Salvar roteamento
        </Button>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="text-xs uppercase tracking-wide text-ink-faint">
            <tr>
              <th className="py-2 pr-2">Tarefa / plano</th>
              <th className="py-2 pr-2">Provedor</th>
              <th className="py-2 pr-2">Modelo</th>
              <th className="py-2 pr-2">Reserva</th>
              <th className="py-2">Modelo da reserva</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {tasks.flatMap((task) =>
              plans.map((plan) => {
                const r = find(task, plan.code);
                const label = `${TASK_LABEL[task] ?? task} · ${plan.name}`;
                return (
                  <tr key={`${task}-${plan.code}`}>
                    <td className="py-2 pr-2 text-ink">
                      {TASK_LABEL[task] ?? task}
                      <span className="block text-xs text-ink-faint">{plan.name}</span>
                    </td>
                    <td className="py-2 pr-2">
                      <Select value={r?.provider ?? "gemini"} onChange={(e) => patch(task, plan.code, { provider: e.target.value as ProviderName, model: "" })} aria-label={`Provedor: ${label}`}>
                        {providers.map((p) => (
                          <option key={p.provider} value={p.provider}>
                            {p.label}
                          </option>
                        ))}
                      </Select>
                    </td>
                    <td className="py-2 pr-2">{modelSelect(task, r?.provider ?? "gemini", r?.model ?? "", (v) => patch(task, plan.code, { model: v }), `Modelo: ${label}`)}</td>
                    <td className="py-2 pr-2">
                      <Select
                        value={r?.fallback_provider ?? ""}
                        onChange={(e) => patch(task, plan.code, { fallback_provider: (e.target.value || null) as ProviderName | null, fallback_model: null })}
                        aria-label={`Reserva: ${label}`}
                      >
                        <option value="">Sem reserva</option>
                        {providers.map((p) => (
                          <option key={p.provider} value={p.provider}>
                            {p.label}
                          </option>
                        ))}
                      </Select>
                    </td>
                    <td className="py-2">{modelSelect(task, r?.fallback_provider ?? null, r?.fallback_model ?? null, (v) => patch(task, plan.code, { fallback_model: v || null }), `Modelo da reserva: ${label}`)}</td>
                  </tr>
                );
              }),
            )}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-ink-faint">Linhas sem modelo não são salvas: a tarefa fica sem IA naquele plano.</p>
    </Card>
  );
}
