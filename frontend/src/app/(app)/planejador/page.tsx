"use client";

/**
 * Planejador: aba "Noite" explora uma data (gráfico, horários, recomendações, previsão) e salva como sessão;
 * aba "Sessões" lista o que já foi planejado. Links do calendário chegam com ?date=&target=&event=.
 */
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CalendarCheck, MapPin, Plus, Save } from "lucide-react";
import {
  Banner, Button, ButtonLink, Card, EmptyState, ErrorState, Field, Input, Modal, PageHeader, SkeletonCard, StatusBadge, Tabs, useToast,
} from "@/src/components/ui";
import { NightChart } from "@/src/features/sky/NightChart";
import { NightOverview } from "@/src/features/sky/NightOverview";
import { PlannerForm, type PlannerChoice } from "@/src/features/sky/PlannerForm";
import { RecommendationCard } from "@/src/features/sky/RecommendationCard";
import { WeatherCard } from "@/src/features/sky/WeatherCard";
import { RATING, STATUS } from "@/src/features/sky/labels";
import { useLoad } from "@/src/hooks/useLoad";
import { useUrlTab } from "@/src/hooks/useUrlTab";
import { ApiError, api, json } from "@/src/services/http";
import type { ImagingSession, NightPlan, Rig, SkyLocation, Target } from "@/src/services/types";
import { formatNightDate, todayYmd } from "@/src/utils/format";

const TABS = ["noite", "sessoes"] as const;
type Tab = (typeof TABS)[number];

export default function PlanejadorPage() {
  const router = useRouter();
  const toast = useToast();
  const [tab, setTab] = useUrlTab(TABS, "noite");
  const [choice, setChoice] = useState<PlannerChoice>({ date: todayYmd(), locationId: "", rigId: "", targetKey: "" });
  const [eventId, setEventId] = useState<string | null>(null);
  const [plan, setPlan] = useState<NightPlan | null>(null);
  const [calcError, setCalcError] = useState("");
  const [calculating, setCalculating] = useState(false);
  const [saveOpen, setSaveOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [saving, setSaving] = useState(false);

  const { data, error, loading, reload } = useLoad(async () => {
    const [locations, rigs, targets, sessions] = await Promise.all([
      api<SkyLocation[]>("/locations"), api<Rig[]>("/rigs"), api<Target[]>("/targets"), api<ImagingSession[]>("/sessions"),
    ]);
    return { locations, rigs, targets, sessions };
  });

  // Preenche a escolha: parâmetros da URL (vindo do calendário) e o local padrão.
  useEffect(() => {
    if (!data) return;
    const url = new URL(window.location.href);
    const date = url.searchParams.get("date");
    const target = url.searchParams.get("target");
    const ev = url.searchParams.get("event");
    // eslint-disable-next-line react-hooks/set-state-in-effect -- escolha inicial depende dos dados carregados
    setChoice((c) => ({
      date: date || c.date,
      locationId: c.locationId || data.locations[0]?.id || "",
      rigId: c.rigId || (data.rigs.length === 1 ? data.rigs[0].id : ""),
      targetKey: target ?? c.targetKey,
    }));
    if (ev) setEventId(ev);
  }, [data]);

  const calculate = async (c: PlannerChoice = choice) => {
    if (!c.locationId) return;
    setCalcError("");
    setCalculating(true);
    try {
      setPlan(await api<NightPlan>("/planner/night", {
        method: "POST",
        body: json({ date: c.date, location_id: c.locationId, rig_id: c.rigId || null, target_key: c.targetKey || null }),
      }));
    } catch (err) {
      setCalcError(err instanceof ApiError ? err.message : "Não foi possível calcular a noite.");
    } finally {
      setCalculating(false);
    }
  };

  // Recalcula sozinho quando a escolha está completa (primeira carga e ao chegar do calendário).
  const ready = !!choice.locationId;
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- cálculo inicial com a escolha pronta
    if (ready && tab === "noite" && !plan) calculate();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- só na primeira vez que a escolha fica pronta
  }, [ready, tab]);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const s = await api<ImagingSession>("/sessions", {
        method: "POST",
        body: json({ title: title.trim(), night_date: choice.date, location_id: choice.locationId, rig_id: choice.rigId || null,
          target_key: choice.targetKey || null, event_id: eventId }),
      });
      toast.success("Sessão salva. A ficha de campo já está pronta para imprimir.");
      router.push(`/planejador/${s.id}`);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível salvar a sessão.");
    } finally {
      setSaving(false);
    }
  };

  const defaultTitle = () => {
    const t = data?.targets.find((x) => x.key === choice.targetKey);
    return `${t ? t.name : "Sessão"} · ${formatNightDate(choice.date, "short")}`;
  };

  return (
    <>
      <PageHeader
        title="Planejador"
        subtitle="Escolha a noite, o local e o kit: veja quando o céu fica escuro, onde estão a Lua e o alvo, e a configuração da câmera."
        actions={
          tab === "noite" && plan ? (
            <Button icon={Save} onClick={() => { setTitle(defaultTitle()); setSaveOpen(true); }}>
              Salvar como sessão
            </Button>
          ) : tab === "sessoes" ? (
            <Button icon={Plus} onClick={() => setTab("noite")}>Nova sessão</Button>
          ) : null
        }
      />
      <Tabs
        ariaLabel="Planejador"
        value={tab}
        onChange={(t) => setTab(t as Tab)}
        tabs={[
          { id: "noite", label: "Planejar uma noite" },
          { id: "sessoes", label: `Sessões${data ? ` (${data.sessions.length})` : ""}` },
        ]}
      />
      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : loading || !data ? (
        <SkeletonCard lines={5} />
      ) : tab === "noite" ? (
        data.locations.length === 0 ? (
          <EmptyState
            icon={MapPin}
            title="Cadastre um local primeiro"
            text="Os horários da noite, a Lua e a altura dos alvos dependem de onde você está."
            action={<ButtonLink href="/locais" variant="primary" icon={Plus}>Cadastrar local</ButtonLink>}
            help="ceu/planejar-uma-noite"
          />
        ) : (
          <div className="space-y-4">
            {eventId && <Banner tone="info">Planejando a partir de um evento do calendário: a sessão salva fica ligada a ele.</Banner>}
            <PlannerForm value={choice} onChange={setChoice} locations={data.locations} rigs={data.rigs} targets={data.targets} onSubmit={() => calculate()} loading={calculating}
              onTargetsChanged={(key) => {
                reload();
                if (key) setChoice((c) => ({ ...c, targetKey: key }));
              }}
            />
            {calcError && <Banner tone="danger">{calcError}</Banner>}
            {calculating && !plan ? (
              <SkeletonCard lines={6} />
            ) : plan ? (
              <div className={calculating ? "space-y-4 opacity-60" : "space-y-4"}>
                <NightOverview profile={plan.profile} />
                {plan.profile.series && (
                  <Card>
                    <h3 className="mb-3 text-sm font-semibold text-ink">Altura no céu ao longo da noite</h3>
                    <NightChart series={plan.profile.series} targetName={plan.profile.target?.name} />
                  </Card>
                )}
                <div className="grid gap-4 lg:grid-cols-2">
                  <RecommendationCard rec={plan.recommendation} rig={plan.rig} />
                  <WeatherCard locationId={choice.locationId} date={plan.profile.date} profile={plan.profile} />
                </div>
              </div>
            ) : null}
          </div>
        )
      ) : data.sessions.length === 0 ? (
        <EmptyState
          icon={CalendarCheck}
          title="Nenhuma sessão planejada"
          text="Planeje uma noite e salve: a sessão guarda o plano, o checklist e a ficha de campo para imprimir."
          action={<Button icon={Plus} onClick={() => setTab("noite")}>Planejar uma noite</Button>}
          help="ceu/planejar-uma-noite"
        />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {data.sessions.map((s) => {
            const done = s.checklist.filter((i) => i.done).length;
            return (
              <Link key={s.id} href={s.plan.night ? `/planejador/${s.id}` : `/processar/${s.id}`} className="block rounded-xl border border-line bg-surface p-4 hover:border-accent">
                <div className="flex items-start justify-between gap-2">
                  <p className="font-medium text-ink">{s.title}</p>
                  <StatusBadge tone={STATUS[s.status].tone}>{STATUS[s.status].label}</StatusBadge>
                </div>
                <p className="mt-1 text-sm text-ink-muted">
                  {formatNightDate(s.night_date)} · {s.plan.night ? (s.plan.location?.name ?? "local apagado") : "só processamento"}
                </p>
                <p className="mt-2 flex flex-wrap gap-2 text-xs text-ink-faint">
                  {s.plan.night ? (
                    <>
                      <span>{RATING[s.plan.night.rating].label}</span>
                      <span>·</span>
                      <span>
                        Checklist {done}/{s.checklist.length}
                      </span>
                    </>
                  ) : (
                    <span>Sessão sem plano da noite</span>
                  )}
                </p>
              </Link>
            );
          })}
        </div>
      )}

      <Modal
        open={saveOpen}
        onClose={() => setSaveOpen(false)}
        title="Salvar sessão"
        footer={
          <>
            <Button variant="ghost" onClick={() => setSaveOpen(false)}>Cancelar</Button>
            <Button type="submit" form="save-session" loading={saving}>Salvar</Button>
          </>
        }
      >
        <form id="save-session" onSubmit={save} className="space-y-3">
          <Field label="Nome da sessão">
            <Input value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={160} autoFocus />
          </Field>
          <p className="text-sm text-ink-muted">A sessão guarda o plano desta noite, um checklist de campo e a ficha para imprimir.</p>
        </form>
      </Modal>
    </>
  );
}
