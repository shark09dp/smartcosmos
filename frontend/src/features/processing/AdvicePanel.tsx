"use client";

/**
 * Assistente de tratamento: o que a imagem empilhada tem de problema (medido no worker), o tratamento recomendado
 * (regras determinísticas, com o motivo de cada ajuste) e, se o usuário pedir, a explicação escrita pela IA.
 * O plate solving (posição no céu) habilita a calibração de cor fotométrica pelo catálogo Gaia.
 */
import { useCallback, useEffect, useState } from "react";
import { Bot, Crosshair, Lightbulb, RefreshCw, Sparkles, Stethoscope } from "lucide-react";
import { Banner, Button, Card, Field, Input, Select, Skeleton, StatusBadge, useToast } from "@/src/components/ui";
import { ApiError, api, json } from "@/src/services/http";
import type { ProcessParams, TreatmentAdvice } from "@/src/services/types";
import { PARAM_LABEL, PROBLEM_TONE } from "./labels";
import { usePoll } from "./usePoll";

interface TargetOpt {
  key: string;
  name: string;
  designation: string;
  kind: string;
}

const deg = (v: number, d = 2) => v.toLocaleString("pt-BR", { maximumFractionDigits: d });

function raText(raDeg: number) {
  const h = raDeg / 15;
  const hh = Math.floor(h);
  const mm = Math.floor((h - hh) * 60);
  const ss = Math.round(((h - hh) * 60 - mm) * 60);
  return `${hh}h ${String(mm).padStart(2, "0")}m ${String(ss).padStart(2, "0")}s`;
}

export function AdvicePanel({ stackId, onApply }: { stackId: string; onApply: (preset: string, params: ProcessParams) => void }) {
  const toast = useToast();
  const [data, setData] = useState<TreatmentAdvice | null>(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState<"" | "analyze" | "ai">("");
  const [showSolve, setShowSolve] = useState(false);
  const [targets, setTargets] = useState<TargetOpt[]>([]);
  const [target, setTarget] = useState("");
  const [ra, setRa] = useState("");
  const [dec, setDec] = useState("");
  const [scale, setScale] = useState("");

  const load = useCallback(() => {
    api<TreatmentAdvice>(`/jobs/${stackId}/advice`)
      .then((d) => {
        setData(d);
        setFailed(false);
      })
      .catch(() => setFailed(true));
  }, [stackId]);

  useEffect(() => {
    load();
  }, [load]);

  const running = (s?: string) => s === "queued" || s === "running";
  usePoll(load, running(data?.analysis_job?.status) || running(data?.ai?.status));

  const openSolve = () => {
    setShowSolve(true);
    const h = data?.default_hints;
    if (h?.target_key) setTarget(h.target_key);
    if (h?.scale_arcsec) setScale(String(h.scale_arcsec).replace(".", ","));
    if (!targets.length) {
      api<TargetOpt[]>("/targets")
        .then((t) => setTargets(t.filter((x) => x.kind !== "planet" && x.kind !== "moon")))
        .catch(() => toast.error("Não foi possível carregar a lista de alvos."));
    }
  };

  const num = (v: string) => (v.trim() ? Number(v.replace(",", ".")) : null);

  const analyze = async (withHints: boolean) => {
    setBusy("analyze");
    try {
      const body = withHints ? { target_key: ra || dec ? null : target || null, ra_deg: num(ra), dec_deg: num(dec), scale_arcsec: num(scale) } : {};
      await api(`/jobs/${stackId}/analyze`, { method: "POST", body: json(body) });
      setShowSolve(false);
      load();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível iniciar a análise.");
    } finally {
      setBusy("");
    }
  };

  const explain = async () => {
    setBusy("ai");
    try {
      await api(`/jobs/${stackId}/advice/ai`, { method: "POST" });
      load();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível pedir a explicação.");
    } finally {
      setBusy("");
    }
  };

  if (failed && !data) return <Banner tone="warning">Não foi possível carregar o diagnóstico da imagem. Recarregue a página.</Banner>;
  if (!data) return <Skeleton className="h-32" />;

  const analyzing = running(data.analysis_job?.status);
  const astro = data.analysis?.astrometry;
  const advice = data.advice;

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 font-semibold text-ink">
          <Stethoscope className="h-4 w-4" aria-hidden /> Diagnóstico da imagem
        </h2>
        <div className="flex flex-wrap gap-2">
          {data.analysis?.kind !== "lunar" && data.analysis?.kind !== "planet" && (
            <Button variant="ghost" icon={Crosshair} onClick={openSolve} disabled={analyzing}>
              Definir alvo
            </Button>
          )}
          <Button variant="ghost" icon={RefreshCw} onClick={() => analyze(false)} loading={busy === "analyze" || analyzing}>
            Analisar de novo
          </Button>
        </div>
      </div>

      {analyzing && <Banner tone="info">{data.analysis_job?.stage ?? "Analisando a imagem"}…</Banner>}
      {data.analysis_job?.status === "failed" && <Banner tone="danger">{data.analysis_job.error}</Banner>}
      {!data.analysis && !analyzing && (
        <Banner tone="warning" action={<Button onClick={() => analyze(false)} loading={busy === "analyze"}>Analisar a imagem</Button>}>
          {data.error ?? "Este empilhamento ainda não foi analisado."}
        </Banner>
      )}

      {showSolve && (
        <div className="space-y-3 rounded-lg border border-line p-3">
          <p className="text-sm text-ink-muted">
            Para a calibração de cor pelo catálogo Gaia, a imagem precisa ser localizada no céu. Diga o alvo (ou as coordenadas do centro) e a escala; o
            SmartCosmos acha o resto.
          </p>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Alvo">
              <Select value={target} onChange={(e) => setTarget(e.target.value)}>
                <option value="">Escolha…</option>
                {targets.map((t) => (
                  <option key={t.key} value={t.key}>
                    {t.designation} · {t.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Escala (″/pixel)" hint="206 × pixel (µm) ÷ focal (mm)">
              <Input inputMode="decimal" value={scale} onChange={(e) => setScale(e.target.value)} placeholder="ex.: 1,77" />
            </Field>
            <Field label="Ou RA do centro (graus)">
              <Input inputMode="decimal" value={ra} onChange={(e) => setRa(e.target.value)} placeholder="ex.: 83,82" />
            </Field>
            <Field label="Dec do centro (graus)">
              <Input inputMode="decimal" value={dec} onChange={(e) => setDec(e.target.value)} placeholder="ex.: -5,39" />
            </Field>
          </div>
          <div className="flex gap-2">
            <Button icon={Crosshair} onClick={() => analyze(true)} loading={busy === "analyze"} disabled={!scale || (!target && !(ra && dec))}>
              Localizar e analisar
            </Button>
            <Button variant="ghost" onClick={() => setShowSolve(false)}>
              Cancelar
            </Button>
          </div>
        </div>
      )}

      {data.analysis && (
        <>
          {astro?.summary ? (
            <p className="text-xs text-ink-muted">
              <StatusBadge tone="success">Localizada no céu</StatusBadge> centro {raText(astro.summary.ra_deg)} / {deg(astro.summary.dec_deg)}° · escala{" "}
              {deg(astro.summary.scale_arcsec)}″/px · campo {deg(astro.summary.fov_deg[0])}° × {deg(astro.summary.fov_deg[1])}° · rotação{" "}
              {deg(astro.summary.rotation_deg, 1)}° · {astro.summary.matches} estrelas casadas
            </p>
          ) : (
            astro?.error && (
              <p className="text-xs text-ink-muted">
                <StatusBadge tone="neutral">Sem posição no céu</StatusBadge> {astro.error} A cor usa a média das estrelas.
              </p>
            )
          )}

          {advice && (
            <>
              <ul className="space-y-2">
                {advice.problems.map((p) => (
                  <li key={p.key} className="rounded-lg border border-line p-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge tone={PROBLEM_TONE[p.severity]}>{p.title}</StatusBadge>
                      <span className="text-sm text-ink">{p.fact}</span>
                    </div>
                    <p className="mt-1 text-xs text-ink-muted">Tratamento: {p.fix}</p>
                  </li>
                ))}
              </ul>

              <div className="flex flex-wrap items-center gap-2">
                <Button icon={Sparkles} onClick={() => onApply(advice.preset, advice.params)}>
                  Aplicar o tratamento recomendado
                </Button>
                <Button variant="secondary" icon={Bot} onClick={explain} loading={busy === "ai" || running(data.ai?.status)}>
                  Explicar com IA
                </Button>
              </div>

              <details className="text-sm">
                <summary className="cursor-pointer text-ink-muted">Por que cada ajuste</summary>
                <ul className="mt-2 space-y-1 text-ink-muted">
                  {Object.entries(advice.reasons).map(([k, v]) => (
                    <li key={k}>
                      <span className="text-ink">{PARAM_LABEL[k] ?? k}:</span> {v}
                    </li>
                  ))}
                </ul>
              </details>

              {advice.next_session.length > 0 && (
                <div className="space-y-1">
                  <p className="flex items-center gap-1 text-sm font-medium text-ink">
                    <Lightbulb className="h-4 w-4" aria-hidden /> Para a próxima captura
                  </p>
                  <ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted">
                    {advice.next_session.map((t) => (
                      <li key={t}>{t}</li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}

          {data.ai?.status === "failed" && <Banner tone="warning">{data.ai.error}</Banner>}
          {data.ai?.status === "done" && data.ai.result.text && (
            <div className="space-y-2 rounded-lg border border-line p-3">
              <StatusBadge tone="accent">Gerado por IA{data.ai.result.model ? ` · ${data.ai.result.model}` : ""}</StatusBadge>
              <div className="whitespace-pre-wrap text-sm leading-relaxed text-ink">{data.ai.result.text}</div>
              <p className="text-xs text-ink-faint">Texto escrito por IA a partir das medidas acima e dos ajustes escolhidos pelo SmartCosmos. Os números oficiais são os do diagnóstico.</p>
            </div>
          )}
        </>
      )}
    </Card>
  );
}
