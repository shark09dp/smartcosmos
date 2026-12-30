"use client";

/**
 * Uma sessão no processamento: Frames (envio e decisão), Diagnóstico, Empilhar, Tratar, Criativo e Copiloto.
 * Atualiza sozinha (a cada 3 s) enquanto há arquivo em análise ou processamento na fila.
 */
import { use, useState } from "react";
import { CalendarClock } from "lucide-react";
import { ButtonLink, ErrorState, PageHeader, SkeletonCard, Tabs } from "@/src/components/ui";
import { CopilotTab } from "@/src/features/processing/CopilotTab";
import { CreativeTab } from "@/src/features/processing/CreativeTab";
import { DiagnosisTab } from "@/src/features/processing/DiagnosisTab";
import { FramesTab } from "@/src/features/processing/FramesTab";
import { ProcessTab } from "@/src/features/processing/ProcessTab";
import { StackTab } from "@/src/features/processing/StackTab";
import { isActive } from "@/src/features/processing/labels";
import { usePoll } from "@/src/features/processing/usePoll";
import { useLoad } from "@/src/hooks/useLoad";
import { useUrlTab } from "@/src/hooks/useUrlTab";
import { api } from "@/src/services/http";
import type { Diagnosis, Frame, ImagingSession, Job, ProcessingOptions } from "@/src/services/types";
import { formatNightDate } from "@/src/utils/format";

const TABS = ["frames", "diagnostico", "empilhar", "tratar", "criativo", "copiloto"] as const;
type Tab = (typeof TABS)[number];
const LABELS: Record<Tab, string> = { frames: "Frames", diagnostico: "Diagnóstico", empilhar: "Empilhar", tratar: "Tratar", criativo: "Criativo", copiloto: "Copiloto IA" };

export default function ProcessarSessaoPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [tab, setTab] = useUrlTab(TABS, "frames");
  const [stackId, setStackId] = useState<string | null>(null);

  const load = async () => {
    const [session, frames, diagnosis, jobs, options] = await Promise.all([
      api<ImagingSession>(`/sessions/${id}`),
      api<Frame[]>(`/sessions/${id}/frames`),
      api<Diagnosis>(`/sessions/${id}/diagnosis`),
      api<Job[]>(`/sessions/${id}/jobs`),
      api<ProcessingOptions>("/processing/options"),
    ]);
    return { session, frames, diagnosis, jobs, options };
  };
  const { data, error, loading, reload, setData } = useLoad(load, [id]);
  // Atualização silenciosa (sem piscar o carregando).
  const refresh = () => {
    load().then(setData).catch(() => undefined);
  };
  const busy = !!data && (data.frames.some((f) => f.status === "uploaded" || f.status === "analyzing") || data.jobs.some((j) => isActive(j.status)));
  usePoll(refresh, busy, 3000);

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading || !data) return <SkeletonCard lines={6} />;
  const { session: s, frames, diagnosis, jobs, options } = data;

  return (
    <>
      <PageHeader
        back={{ label: "Processar", href: "/processar" }}
        title={s.title}
        subtitle={`${formatNightDate(s.night_date)}${s.plan.rig ? ` · ${s.plan.rig.name}` : ""}`}
        actions={
          s.plan.night ? (
            <ButtonLink href={`/planejador/${s.id}`} icon={CalendarClock}>
              Plano da noite
            </ButtonLink>
          ) : undefined
        }
      />
      <Tabs ariaLabel="Etapas do processamento" value={tab} onChange={(t) => setTab(t as Tab)} tabs={TABS.map((t) => ({ id: t, label: LABELS[t] }))} />
      {tab === "frames" && <FramesTab sessionId={s.id} frames={frames} options={options} refresh={refresh} />}
      {tab === "diagnostico" && <DiagnosisTab diagnosis={diagnosis} />}
      {tab === "empilhar" && (
        <StackTab
          sessionId={s.id}
          diagnosis={diagnosis}
          jobs={jobs}
          options={options}
          refresh={refresh}
          onOpenProcess={(sid) => {
            setStackId(sid);
            setTab("tratar");
          }}
        />
      )}
      {tab === "tratar" && <ProcessTab jobs={jobs} options={options} stackId={stackId} setStackId={setStackId} refresh={refresh} />}
      {tab === "criativo" && <CreativeTab jobs={jobs} refresh={refresh} />}
      {tab === "copiloto" && <CopilotTab sessionId={s.id} jobs={jobs} hasFrames={frames.length > 0} refresh={refresh} />}
    </>
  );
}
