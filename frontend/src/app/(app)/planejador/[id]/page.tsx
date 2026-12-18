"use client";

/** Sessão planejada: plano salvo, gráfico da noite, checklist de campo (salva a cada clique), notas e a ficha para imprimir. */
import { use, useState } from "react";
import { useRouter } from "next/navigation";
import { Images, Printer, RefreshCw, Trash2 } from "lucide-react";
import {
  Banner, Button, ButtonLink, Card, ErrorState, Field, PageHeader, Select, SkeletonCard, Textarea, useConfirm, useToast,
} from "@/src/components/ui";
import { NightChart } from "@/src/features/sky/NightChart";
import { NightCopilotCard } from "@/src/features/sky/NightCopilotCard";
import { NightOverview } from "@/src/features/sky/NightOverview";
import { RecommendationCard } from "@/src/features/sky/RecommendationCard";
import { WeatherCard } from "@/src/features/sky/WeatherCard";
import { STATUS } from "@/src/features/sky/labels";
import { useLoad } from "@/src/hooks/useLoad";
import { ApiError, api, json } from "@/src/services/http";
import type { ChecklistItem, ImagingSession, NightProfile } from "@/src/services/types";
import { formatDateTime, formatNightDate } from "@/src/utils/format";

export default function SessaoPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const toast = useToast();
  const confirm = useConfirm();
  const [busy, setBusy] = useState<string | null>(null);
  const { data: s, error, loading, reload, setData } = useLoad(() => api<ImagingSession>(`/sessions/${id}`), [id]);
  const night = useLoad(() => api<NightProfile>(`/sessions/${id}/night`), [id]);
  const [notes, setNotes] = useState<string | null>(null);

  const update = async (body: Record<string, unknown>, okText?: string) => {
    try {
      const updated = await api<ImagingSession>(`/sessions/${id}`, { method: "PUT", body: json(body) });
      setData(updated);
      if (okText) toast.success(okText);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível salvar.");
      reload();
    }
  };

  const toggle = (item: ChecklistItem) => {
    if (!s) return;
    const checklist = s.checklist.map((i) => (i.id === item.id ? { ...i, done: !i.done } : i));
    setData({ ...s, checklist });
    update({ checklist });
  };

  const recalc = async () => {
    setBusy("recalc");
    try {
      setData(await api<ImagingSession>(`/sessions/${id}/recalculate`, { method: "POST" }));
      night.reload();
      toast.success("Plano recalculado com o local e o kit atuais.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível recalcular.");
    } finally {
      setBusy(null);
    }
  };

  const remove = async () => {
    const ok = await confirm({ title: "Apagar esta sessão?", text: "O plano, o checklist e as notas serão apagados.", confirmLabel: "Apagar", danger: true });
    if (!ok) return;
    try {
      await api(`/sessions/${id}`, { method: "DELETE" });
      toast.success("Sessão apagada.");
      router.push("/planejador?tab=sessoes");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível apagar.");
    }
  };

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading || !s) return <SkeletonCard lines={6} />;
  if (!s.plan.night || !s.plan.recommendation) {
    return (
      <>
        <PageHeader back={{ label: "Sessões", href: "/planejador?tab=sessoes" }} title={s.title} subtitle={formatNightDate(s.night_date)} />
        <Banner tone="info" title="Sessão sem plano da noite" action={<ButtonLink href={`/processar/${s.id}`} variant="primary" icon={Images}>Abrir no processamento</ButtonLink>}>
          Esta sessão foi criada só para processar fotos, sem local. O plano, a ficha de campo e o checklist não se aplicam.
        </Banner>
      </>
    );
  }
  const profile = s.plan.night;
  const recommendation = s.plan.recommendation;

  const done = s.checklist.filter((i) => i.done).length;
  return (
    <>
      <PageHeader
        back={{ label: "Sessões", href: "/planejador?tab=sessoes" }}
        title={s.title}
        subtitle={`${formatNightDate(s.night_date)} · ${s.plan.location?.name ?? "local apagado"}${s.plan.rig ? ` · ${s.plan.rig.name}` : ""}`}
        actions={
          <>
            <ButtonLink href={`/planejador/${s.id}/ficha`} variant="primary" icon={Printer}>
              Ficha de campo
            </ButtonLink>
            <ButtonLink href={`/processar/${s.id}`} icon={Images}>
              Fotos da noite
            </ButtonLink>
            <Button variant="secondary" icon={RefreshCw} onClick={recalc} loading={busy === "recalc"} disabled={!s.location_id}>
              Recalcular
            </Button>
            <Button variant="ghost" icon={Trash2} onClick={remove} aria-label="Apagar sessão" />
          </>
        }
      />
      <div className="space-y-4">
        {!s.location_id && <Banner tone="warning">O local desta sessão foi apagado. O plano salvo continua valendo, mas não dá para recalcular.</Banner>}
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Situação" className="w-48">
            <Select value={s.status} onChange={(e) => update({ status: e.target.value }, "Situação atualizada.")}>
              {Object.entries(STATUS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v.label}
                </option>
              ))}
            </Select>
          </Field>
          <p className="pb-2 text-xs text-ink-faint">Plano calculado em {formatDateTime(s.plan.computed_at)}</p>
        </div>
        <NightOverview profile={profile} />
        <NightCopilotCard sessionId={s.id} />
        <Card>
          <h3 className="mb-3 text-sm font-semibold text-ink">Altura no céu ao longo da noite</h3>
          {night.error ? (
            <Banner tone="warning">{night.error}</Banner>
          ) : night.data?.series ? (
            <NightChart series={night.data.series} targetName={night.data.target?.name} />
          ) : (
            <SkeletonCard lines={4} />
          )}
        </Card>
        <div className="grid gap-4 lg:grid-cols-2">
          <RecommendationCard rec={recommendation} rig={s.plan.rig} />
          {s.location_id && <WeatherCard locationId={s.location_id} date={s.night_date} profile={profile} />}
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-ink">Checklist de campo</h3>
              <span className="text-xs text-ink-faint">
                {done} de {s.checklist.length}
              </span>
            </div>
            <ul className="space-y-1.5">
              {s.checklist.map((i) => (
                <li key={i.id}>
                  <label className="flex cursor-pointer items-start gap-2 text-sm">
                    <input type="checkbox" checked={i.done} onChange={() => toggle(i)} className="mt-0.5 accent-[var(--accent)]" />
                    <span className={i.done ? "text-ink-faint line-through" : "text-ink"}>{i.text}</span>
                  </label>
                </li>
              ))}
            </ul>
          </Card>
          <Card className="space-y-3">
            <Field label="Notas da sessão" hint="O que funcionou, o que mudar na próxima vez. Fica salvo ao sair do campo.">
              <Textarea
                rows={8}
                maxLength={5000}
                value={notes ?? s.notes ?? ""}
                onChange={(e) => setNotes(e.target.value)}
                onBlur={() => notes !== null && notes !== (s.notes ?? "") && update({ notes: notes.trim() || null }, "Notas salvas.")}
              />
            </Field>
          </Card>
        </div>
      </div>
    </>
  );
}
