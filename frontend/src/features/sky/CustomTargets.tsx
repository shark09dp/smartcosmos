"use client";

/** Alvos personalizados: qualquer objeto do céu por RA/Dec (cometa, galáxia fora do catálogo...). Entram no
 *  planejador, nas sugestões da noite e no plate solving do tratamento. */
import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Banner, Button, EmptyState, Field, Input, Select, SlideOverDrawer, Textarea, useConfirm, useToast } from "@/src/components/ui";
import { api } from "@/src/services/http";
import type { CustomTarget, Target } from "@/src/services/types";
import { formatNumber } from "@/src/utils/format";

export const CUSTOM_KIND_LABEL: Record<string, string> = {
  galaxy: "Galáxia", nebula: "Nebulosa", cluster: "Aglomerado aberto", globular: "Aglomerado globular", planetary: "Nebulosa planetária",
  dark_nebula: "Nebulosa escura", region: "Região ampla", comet: "Cometa", star: "Estrela", other: "Outro",
};

const EMPTY = { name: "", kind: "other", ra: "", dec: "", size: "", mag: "", notes: "" };

function hms(v: number, hours: boolean) {
  const sign = v < 0 ? "-" : hours ? "" : "+";
  const a = Math.abs(v);
  const d = Math.floor(a);
  const m = Math.floor((a - d) * 60);
  const s = Math.round(((a - d) * 60 - m) * 60);
  return `${sign}${String(d).padStart(2, "0")}${hours ? "h" : "°"} ${String(m).padStart(2, "0")}′ ${String(s).padStart(2, "0")}″`;
}

export function CustomTargetsDrawer({ targets, onClose, onChanged }: { targets: Target[]; onClose: () => void; onChanged: (selectKey?: string) => void }) {
  const toast = useToast();
  const confirm = useConfirm();
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const mine = targets.filter((t) => t.key.startsWith("custom:")) as unknown as (Target & { ra_hours: number; dec_deg: number })[];
  const set = (k: keyof typeof EMPTY) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setForm({ ...form, [k]: e.target.value });

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const t = await api<CustomTarget>("/custom-targets", {
        method: "POST",
        body: JSON.stringify({
          name: form.name, kind: form.kind, ra_hours: form.ra, dec_deg: form.dec,
          size_arcmin: form.size ? Number(form.size.replace(",", ".")) : null,
          magnitude: form.mag ? Number(form.mag.replace(",", ".")) : null,
          notes: form.notes || null,
        }),
      });
      toast.success(`${t.name} salvo. Já está escolhido no planejador.`);
      setForm(EMPTY);
      onChanged(t.key);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível salvar o alvo.");
    } finally {
      setBusy(false);
    }
  };

  const remove = async (t: Target) => {
    const ok = await confirm({ title: "Apagar alvo", text: `Apagar ${t.name}? Sessões já salvas guardam o plano calculado.`, confirmLabel: "Apagar", danger: true });
    if (!ok) return;
    try {
      await api(`/custom-targets/${t.key.slice(7)}`, { method: "DELETE" });
      toast.info("Alvo apagado.");
      onChanged();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Não foi possível apagar.");
    }
  };

  return (
    <SlideOverDrawer open onClose={onClose} title="Meus alvos (RA/Dec)" wide>
      <div className="space-y-5 text-sm">
        <form onSubmit={create} className="space-y-3 rounded-lg border border-line p-3">
          <h3 className="font-semibold text-ink">Novo alvo</h3>
          <p className="text-xs text-ink-muted">
            Copie as coordenadas do Stellarium, do SkySafari ou da Wikipédia. Aceita número (5.588) ou horas/graus, minutos e segundos (05 35 17).
          </p>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Nome">
              <Input value={form.name} onChange={set("name")} required maxLength={80} placeholder="Ex.: Cometa C/2026 A1" />
            </Field>
            <Field label="Tipo">
              <Select value={form.kind} onChange={set("kind")}>
                {Object.entries(CUSTOM_KIND_LABEL).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Ascensão reta (RA, em horas)">
              <Input value={form.ra} onChange={set("ra")} required placeholder="05 35 17" />
            </Field>
            <Field label="Declinação (Dec, em graus)">
              <Input value={form.dec} onChange={set("dec")} required placeholder="-05 23 28" />
            </Field>
            <Field label="Tamanho aparente (minutos de arco, opcional)">
              <Input value={form.size} onChange={set("size")} inputMode="decimal" placeholder="60" />
            </Field>
            <Field label="Magnitude (opcional)">
              <Input value={form.mag} onChange={set("mag")} inputMode="decimal" placeholder="4,0" />
            </Field>
          </div>
          <Field label="Anotações (opcional)">
            <Textarea value={form.notes} onChange={set("notes")} maxLength={500} rows={2} />
          </Field>
          {error && <Banner tone="danger">{error}</Banner>}
          <Button type="submit" icon={Plus} loading={busy}>
            Salvar alvo
          </Button>
        </form>

        {mine.length === 0 ? (
          <EmptyState title="Nenhum alvo personalizado" text="Cadastre acima um objeto que não está no catálogo, como um cometa ou uma galáxia fraca." />
        ) : (
          <ul className="divide-y divide-line rounded-lg border border-line">
            {mine.map((t) => (
              <li key={t.key} className="flex items-center justify-between gap-3 px-3 py-2">
                <span>
                  <span className="block font-medium text-ink">{t.name}</span>
                  <span className="text-xs text-ink-faint tabular-nums">
                    {CUSTOM_KIND_LABEL[t.kind] ?? t.kind} · RA {hms(t.ra_hours, true)} · Dec {hms(t.dec_deg, false)}
                    {t.size_arcmin ? ` · ${formatNumber(t.size_arcmin, 0)}′` : ""}
                  </span>
                </span>
                <Button variant="ghost" size="sm" icon={Trash2} onClick={() => remove(t)} aria-label={`Apagar ${t.name}`} title="Apagar" />
              </li>
            ))}
          </ul>
        )}
      </div>
    </SlideOverDrawer>
  );
}
