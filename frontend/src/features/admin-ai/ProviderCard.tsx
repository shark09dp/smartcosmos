"use client";

/** Card de um provedor: chave só de escrita, teste de conexão, liga/desliga, plano pago (Gemini) e teto mensal. */
import { useState } from "react";
import { KeyRound, PlugZap, Trash2, Wand2 } from "lucide-react";
import { Banner, Button, Card, Field, Input, StatusBadge, useConfirm, useToast } from "@/src/components/ui";
import type { Tone } from "@/src/components/ui";
import { ApiError, api, json } from "@/src/services/http";
import type { AIProviderInfo } from "@/src/services/types";
import { formatDateTime } from "@/src/utils/format";

export const MODEL_STATUS: Record<NonNullable<AIProviderInfo["available_models"][number]["status"]>, { label: string; tone: Tone }> = {
  ok: { label: "funciona", tone: "success" },
  busy: { label: "sobrecarregado", tone: "warning" },
  no_quota: { label: "sem cota nesta chave", tone: "danger" },
  blocked: { label: "indisponível para a conta", tone: "danger" },
  error: { label: "erro", tone: "danger" },
  untested: { label: "pago por imagem, não testado", tone: "info" },
};

export function ProviderCard({ p, licenseMode, onChanged }: { p: AIProviderInfo; licenseMode: string; onChanged: () => void }) {
  const toast = useToast();
  const confirm = useConfirm();
  const tested = p.available_models.filter((m) => m.status);
  const [key, setKey] = useState("");
  const [budget, setBudget] = useState(p.monthly_budget_usd === null ? "" : String(p.monthly_budget_usd));
  const [busy, setBusy] = useState<string | null>(null);

  const update = async (body: Record<string, unknown>, ok: string, tag: string) => {
    setBusy(tag);
    try {
      await api(`/admin/ai/providers/${p.provider}`, { method: "PUT", body: json(body) });
      toast.success(ok);
      onChanged();
      return true;
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível salvar.");
      return false;
    } finally {
      setBusy(null);
    }
  };

  const test = async () => {
    setBusy("test");
    try {
      const out = await api<AIProviderInfo>(`/admin/ai/providers/${p.provider}/test`, { method: "POST" });
      if (out.last_test_ok) toast.success(out.last_test_message ?? "Conexão ok.");
      else toast.error(out.last_test_message ?? "Falhou.");
      onChanged();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível testar.");
    } finally {
      setBusy(null);
    }
  };

  const call = async (path: "probe" | "recommended", ok: string) => {
    setBusy(path);
    try {
      await api(`/admin/ai/providers/${p.provider}/${path}`, { method: "POST" });
      toast.success(ok);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível falar com o provedor.");
    } finally {
      setBusy(null);
      onChanged();
    }
  };

  const recommended = async () => {
    const ok = await confirm({
      title: "Aplicar a configuração recomendada?",
      text: `Testa os modelos do ${p.label} com uma chamada mínima em cada um, liga o provedor e substitui o roteamento de todas as tarefas e planos.`,
      confirmLabel: "Aplicar",
    });
    if (ok) call("recommended", "Provedor ligado e tarefas configuradas.");
  };

  const removeKey = async () => {
    if (!(await confirm({ title: "Remover chave", text: `A chave do ${p.label} será apagada e o provedor desligado.`, confirmLabel: "Remover", danger: true }))) return;
    update({ remove_key: true }, "Chave removida.", "remove");
  };

  return (
    <Card className="space-y-4" data-tour={`provedor-${p.provider}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold text-ink">{p.label}</h2>
        <div className="flex gap-1">
          {p.tier === "free" && <StatusBadge tone="info">plano gratuito</StatusBadge>}
          {p.has_key ? <StatusBadge tone="accent">chave …{p.key_last4}</StatusBadge> : <StatusBadge>sem chave</StatusBadge>}
          <StatusBadge tone={p.blocker ? "warning" : "success"}>{p.blocker ? "inativo" : "em uso"}</StatusBadge>
        </div>
      </div>
      {p.blocker && <p className="text-xs text-warning">Motivo: {p.blocker}.</p>}

      <form
        className="flex gap-2"
        onSubmit={async (e) => {
          e.preventDefault();
          if (await update({ api_key: key }, "Chave salva (criptografada). Agora teste a conexão.", "key")) setKey("");
        }}
      >
        <Input
          type="password"
          autoComplete="off"
          value={key}
          onChange={(e) => setKey(e.target.value)}
          placeholder={p.has_key ? "Colar nova chave para substituir" : "Colar a chave de API"}
          aria-label={`Chave de API do ${p.label}`}
          minLength={10}
          required
        />
        <Button type="submit" icon={KeyRound} loading={busy === "key"} variant="secondary">
          Salvar chave
        </Button>
      </form>

      <div className="flex flex-wrap gap-2">
        <Button size="sm" icon={Wand2} onClick={recommended} loading={busy === "recommended"} disabled={!p.has_key || busy !== null}>
          Configuração recomendada
        </Button>
        <Button size="sm" variant="secondary" onClick={() => call("probe", "Modelos testados.")} loading={busy === "probe"} disabled={!p.has_key || busy !== null}>
          Testar modelos
        </Button>
        <Button size="sm" variant="secondary" icon={PlugZap} onClick={test} loading={busy === "test"} disabled={!p.has_key}>
          Testar conexão
        </Button>
        <label className="flex items-center gap-2 rounded-lg border border-line px-3 text-sm text-ink">
          <input type="checkbox" checked={p.enabled} disabled={!p.has_key || busy !== null} onChange={(e) => update({ enabled: e.target.checked }, e.target.checked ? "Provedor ligado." : "Provedor desligado.", "enabled")} className="accent-[var(--accent)]" />
          Ligado
        </label>
        {p.has_key && (
          <Button size="sm" variant="ghost" icon={Trash2} onClick={removeKey} loading={busy === "remove"}>
            Remover chave
          </Button>
        )}
      </div>
      {p.last_test_at && (
        <p className={p.last_test_ok ? "text-xs text-success" : "text-xs text-danger"}>
          Último teste ({formatDateTime(p.last_test_at)}): {p.last_test_message}
        </p>
      )}

      {tested.length > 0 && (
        <div className="space-y-1">
          <p className="text-sm font-medium text-ink">Modelos testados com esta chave</p>
          <ul className="space-y-1">
            {tested.map((m) => (
              <li key={m.id} className="flex items-center justify-between gap-2 text-sm text-ink-muted">
                <span>{m.id}</span>
                <StatusBadge tone={MODEL_STATUS[m.status!].tone}>{MODEL_STATUS[m.status!].label}</StatusBadge>
              </li>
            ))}
          </ul>
        </div>
      )}

      {p.provider === "gemini" && (
        <div className="space-y-2">
          <label className="flex items-start gap-2 text-sm text-ink-muted">
            <input type="checkbox" checked={p.paid_tier_confirmed} onChange={(e) => update({ paid_tier_confirmed: e.target.checked }, "Salvo.", "paid")} className="mt-1 accent-[var(--accent)]" />
            Esta chave tem faturamento ativo (plano pago: o Google não usa os dados para treino).
          </label>
          {!p.paid_tier_confirmed && (
            <Banner tone={licenseMode === "commercial" ? "danger" : "warning"}>
              {licenseMode === "commercial"
                ? "Modo comercial: o Gemini só funciona com plano pago confirmado."
                : "Plano gratuito: aceitável para validação pessoal. Os prompts levam só métricas das fotos, sem GPS nem imagem. Troque antes de abrir para outras pessoas (BL-002)."}
            </Banner>
          )}
        </div>
      )}

      <form
        className="flex items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          const v = budget.trim().replace(",", ".");
          update(v ? { monthly_budget_usd: Number(v) } : { clear_budget: true }, "Teto salvo.", "budget");
        }}
      >
        <Field label="Teto de gasto mensal (US$)" hint={`Gasto estimado neste mês: US$ ${p.month_cost_usd.toFixed(4)}. Vazio = sem teto.`} className="flex-1">
          <Input inputMode="decimal" value={budget} onChange={(e) => setBudget(e.target.value)} />
        </Field>
        <Button type="submit" size="sm" variant="secondary" loading={busy === "budget"} className="mb-5">
          Salvar
        </Button>
      </form>
    </Card>
  );
}
