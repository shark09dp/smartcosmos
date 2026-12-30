"use client";

/**
 * Empilhamento: calibração (darks, flats, bias, flat-darks), correção cosmética, debayer, rejeição, drizzle 2x e a
 * junção com outras noites do mesmo alvo; depois, os resultados (com o empilhamento esticado).
 */
import { useCallback, useEffect, useState } from "react";
import { Layers } from "lucide-react";
import { Banner, Button, Card, Checkbox, EmptyState, Field, Photo, Select, Slider, StatusBadge, useConfirm, useToast } from "@/src/components/ui";
import { ApiError, api, fileUrl, json } from "@/src/services/http";
import type { Diagnosis, Job, Preflight, ProcessingOptions, ProcessingSession, StackMode } from "@/src/services/types";
import { formatNightDate } from "@/src/utils/format";
import { seconds } from "./labels";
import { JobCard } from "./JobCard";
import { PreflightPanel } from "./PreflightPanel";

const MODE_BADGE: Partial<Record<StackMode, string>> = { lunar: "Lua (superfície)", mosaic: "Mosaico da Lua", planetary: "Vídeo ou planeta" };

export function StackTab({ sessionId, diagnosis, jobs, options, refresh, onOpenProcess }: {
  sessionId: string; diagnosis: Diagnosis; jobs: Job[]; options: ProcessingOptions; refresh: () => void; onOpenProcess: (stackId: string) => void;
}) {
  const toast = useToast();
  const confirm = useConfirm();
  const c = diagnosis.summary.counts;
  const [opts, setOpts] = useState({
    rejection: true, sigma: 3, use_darks: true, use_flats: true, use_bias: true, use_flat_darks: true,
    cosmetic: true, debayer: "mhc" as "mhc" | "bilinear", drizzle: 1 as 1 | 2, pixfrac: 0.7,
  });
  const [busy, setBusy] = useState(false);
  const [others, setOthers] = useState<ProcessingSession[]>([]);
  const [extra, setExtra] = useState<string[]>([]);
  const [choice, setChoice] = useState<StackMode | "auto">("auto");
  const [keepPct, setKeepPct] = useState<number | null>(null); // null = padrão do método
  const [pre, setPre] = useState<Preflight | null>(null);
  const [preFailed, setPreFailed] = useState(false);

  const loadPre = useCallback(() => {
    api<Preflight>(`/sessions/${sessionId}/stack/preflight?mode=${choice}`)
      .then((p) => {
        setPre(p);
        setPreFailed(false);
      })
      .catch(() => setPreFailed(true));
  }, [sessionId, choice]);

  // Refaz a conferência quando muda o método ou os lights aceitos.
  const signature = `${diagnosis.summary.lights_accepted}-${diagnosis.summary.pending}-${diagnosis.summary.counts.flat}`;
  useEffect(() => {
    loadPre();
  }, [loadPre, signature]);

  useEffect(() => {
    api<ProcessingSession[]>("/processing/sessions")
      .then((list) => setOthers(list.filter((x) => x.id !== sessionId && x.counts.light > 0)))
      .catch(() => setOthers([]));
  }, [sessionId]);
  const stacks = jobs.filter((j) => j.kind === "stack");
  const running = stacks.some((j) => j.status === "queued" || j.status === "running");
  const accepted = diagnosis.summary.lights_accepted;
  const limit = options.max_lights_per_stack;

  const mode = pre?.mode ?? diagnosis.summary.mode;
  const deep = mode === "deep_sky";
  const defaultKeep = mode === "planetary" ? 30 : 60;

  const start = async () => {
    if (pre?.needs_confirmation) {
      const list = pre.warnings.filter((w) => w.severity !== "info").map((w) => w.title);
      const ok = await confirm({
        title: `Processar como ${pre.mode_label}?`,
        text: `${list.join(". ")}. Entram ${pre.use_ids.length} foto(s). Se o empilhamento não superar a melhor foto, o sistema usa a melhor foto.`,
        confirmLabel: "Processar assim",
        danger: pre.warnings.some((w) => w.severity === "danger"),
      });
      if (!ok) return;
    }
    setBusy(true);
    try {
      await api(`/sessions/${sessionId}/stack`, {
        method: "POST",
        body: json({
          rejection: opts.rejection, sigma_low: opts.sigma, sigma_high: opts.sigma, use_darks: opts.use_darks, use_flats: opts.use_flats,
          use_bias: opts.use_bias, use_flat_darks: opts.use_flat_darks, cosmetic: opts.cosmetic, debayer: opts.debayer, drizzle: opts.drizzle,
          pixfrac: opts.pixfrac, extra_session_ids: deep ? extra : [], mode, keep_pct: mode === "lunar" || mode === "planetary" ? keepPct : null,
        }),
      });
      toast.success("Empilhamento na fila. Você pode sair desta tela: ele continua rodando.");
      refresh();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível empilhar.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <Card className="space-y-4">
        <div>
          <h3 className="text-sm font-semibold text-ink">Novo empilhamento</h3>
          <p className="text-sm text-ink-muted">
            {accepted} light(s) aceito(s){limit && accepted > limit ? `: o seu plano empilha os ${limit} melhores` : ""}. O sistema confere as fotos e sugere o método antes de começar.
          </p>
        </div>
        <PreflightPanel sessionId={sessionId} data={pre} failed={preFailed} onRetry={loadPre} onMode={(m) => {
            setChoice(m);
            setKeepPct(null);
          }} refresh={refresh} />
        {(mode === "lunar" || mode === "planetary") && (
          <Slider
            label={mode === "planetary" ? "Quadros mais nítidos que entram" : "Fotos mais nítidas que entram"}
            value={keepPct ?? defaultKeep}
            min={mode === "planetary" ? 10 : 20}
            max={100}
            step={10}
            onChange={setKeepPct}
            format={(v) => `${v}%`}
            hint={`Menos = mais nitidez; mais = menos ruído. ${defaultKeep}% é o padrão.`}
          />
        )}
        {deep && (
          <>
        <div className="grid gap-3 sm:grid-cols-4">
          <Checkbox checked={opts.use_darks && c.dark > 0} disabled={!c.dark} onChange={(v) => setOpts({ ...opts, use_darks: v })} label={`Usar darks (${c.dark})`} />
          <Checkbox checked={opts.use_flats && c.flat > 0} disabled={!c.flat} onChange={(v) => setOpts({ ...opts, use_flats: v })} label={`Usar flats (${c.flat})`} />
          <Checkbox checked={opts.use_bias && c.bias > 0} disabled={!c.bias} onChange={(v) => setOpts({ ...opts, use_bias: v })} label={`Usar bias (${c.bias})`} />
          <Checkbox
            checked={opts.use_flat_darks && (c.flat_dark ?? 0) > 0}
            disabled={!c.flat_dark}
            onChange={(v) => setOpts({ ...opts, use_flat_darks: v })}
            label={`Usar flat-darks (${c.flat_dark ?? 0})`}
          />
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Debayer (câmeras coloridas)">
            <Select value={opts.debayer} onChange={(e) => setOpts({ ...opts, debayer: e.target.value as "mhc" | "bilinear" })}>
              <option value="mhc">Alta qualidade (Malvar-He-Cutler)</option>
              <option value="bilinear">Bilinear (mais simples)</option>
            </Select>
          </Field>
          <Field label="Drizzle" hint="2x ganha resolução em focais curtas, com dithering e muitos frames. Mais lento e com mais ruído por pixel.">
            <Select value={String(opts.drizzle)} onChange={(e) => setOpts({ ...opts, drizzle: Number(e.target.value) as 1 | 2 })}>
              <option value="1">Sem drizzle (1x)</option>
              <option value="2">Drizzle 2x</option>
            </Select>
          </Field>
          {opts.drizzle === 2 && (
            <Slider
              label="Tamanho da gota (pixfrac)"
              value={opts.pixfrac}
              min={0.4}
              max={1}
              step={0.05}
              onChange={(v) => setOpts({ ...opts, pixfrac: v })}
              format={(v) => v.toLocaleString("pt-BR")}
              hint="Menor = mais nítido, mas pode deixar buracos com poucos frames. 0,7 é o padrão."
            />
          )}
        </div>
        <Checkbox checked={opts.cosmetic} onChange={(v) => setOpts({ ...opts, cosmetic: v })} label="Correção cosmética (troca pixels quentes isolados pela média dos vizinhos)" />
        {others.length > 0 && (
          <div className="space-y-2">
            <p className="text-sm font-medium text-ink">Juntar com outras noites do mesmo alvo</p>
            <p className="text-xs text-ink-muted">Cada noite é calibrada com os próprios darks e flats; tudo é alinhado ao melhor frame.</p>
            <div className="grid gap-2 sm:grid-cols-2">
              {others.map((o) => (
                <Checkbox
                  key={o.id}
                  checked={extra.includes(o.id)}
                  onChange={(on) => setExtra((cur) => (on ? [...cur, o.id] : cur.filter((x) => x !== o.id)))}
                  label={`${o.title} · ${formatNightDate(o.night_date, "short")} · ${o.counts.light} lights`}
                />
              ))}
            </div>
          </div>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <Checkbox checked={opts.rejection} onChange={(v) => setOpts({ ...opts, rejection: v })} label="Rejeitar satélites, aviões e pixels quentes (precisa de 5 ou mais lights)" />
          <Slider
            label="Rigor da rejeição (sigma)"
            value={opts.sigma}
            min={1.5}
            max={5}
            step={0.5}
            disabled={!opts.rejection}
            onChange={(v) => setOpts({ ...opts, sigma: v })}
            format={(v) => v.toLocaleString("pt-BR")}
            hint="Menor = corta mais (bom contra satélites); maior = guarda mais sinal. 3 é o padrão."
          />
        </div>
          </>
        )}
        {!diagnosis.ready_to_stack && mode !== "single" && (
          <Banner tone="info">{diagnosis.summary.pending ? "Espere a análise de todos os arquivos terminar." : "São precisos pelo menos 2 lights aceitos."}</Banner>
        )}
        <Button icon={Layers} onClick={start} loading={busy} disabled={(pre ? !pre.can_start && extra.length === 0 : !diagnosis.ready_to_stack) || running}>
          {running ? "Empilhamento em andamento" : mode === "single" ? "Usar a melhor foto" : mode === "lunar" ? "Empilhar a Lua" : mode === "mosaic" ? "Montar o mosaico" : mode === "planetary" ? "Empilhar os melhores quadros" : "Empilhar"}
        </Button>
      </Card>

      {stacks.length === 0 ? (
        <EmptyState icon={Layers} title="Nenhum empilhamento ainda" text="Quando terminar, o resultado aparece aqui, esticado para você ver, e pronto para o tratamento." help="processar/empilhamento" />
      ) : (
        stacks.map((j) => (
          <JobCard key={j.id} job={j} onChanged={refresh}>
            {j.status === "done" && j.result.quality && (
              <Banner tone={j.result.quality.winner === "stack" ? "success" : "warning"} title={j.result.quality.winner === "stack" ? "O empilhamento ficou melhor que a melhor foto" : "A melhor foto será usada no tratamento"}>
                {j.result.quality.reasons.join("; ")}.
              </Banner>
            )}
            {j.status === "done" && (
              <div className="grid gap-4 md:grid-cols-[2fr_1fr]">
                <Photo src={fileUrl(j.urls.before)} alt="Resultado sem tratamento" fit="contain" className="max-h-96 w-full rounded-lg" />
                <dl className="space-y-1 text-sm">
                  {j.result.mode && MODE_BADGE[j.result.mode] && <StatusBadge tone="accent">{MODE_BADGE[j.result.mode]}</StatusBadge>}
                  {[
                    ...(j.result.planetary
                      ? [["Quadros usados", `${j.result.planetary.frames_used.toLocaleString("pt-BR")} de ${j.result.planetary.frames_total.toLocaleString("pt-BR")}`]]
                      : [["Frames usados", `${j.result.used?.length ?? 0}${j.params.limited_from ? ` (de ${j.params.limited_from})` : ""}`]]),
                    ...(j.result.mosaic
                      ? [["Partes encaixadas", j.result.mosaic.panels], ["Área vs. 1 foto", `${j.result.mosaic.area_gain.toLocaleString("pt-BR")}×`]]
                      : []),
                    ["Fora do empilhamento", j.result.dropped?.length ?? 0],
                    ...(j.result.not_sharp?.length ? [["Menos nítidas (não entraram)", j.result.not_sharp.length]] : []),
                    ["Integração", seconds(j.result.integration_s)],
                    ["Tamanho", `${j.result.width} × ${j.result.height} px`],
                    ["Calibração", Object.keys(j.result.masters ?? {}).join(", ") || "nenhuma"],
                    ["Ruído vs. 1 frame", j.result.noise_gain ? `${j.result.noise_gain.toLocaleString("pt-BR")}× menor` : "—"],
                    ...(j.result.quality?.detail_ratio ? [["Detalhe vs. 1 frame", `${Math.round(j.result.quality.detail_ratio * 100)}%`]] : []),
                    ["Pixels rejeitados", j.result.rejected_pct != null ? `${j.result.rejected_pct.toLocaleString("pt-BR")}%` : "—"],
                    ["Noites", String(j.result.nights ?? 1)],
                    ["Drizzle", j.result.drizzle ? `2x (gota ${j.result.drizzle.pixfrac.toLocaleString("pt-BR")})` : "não"],
                    ["Pixels quentes corrigidos", j.result.cosmetic_fixed != null ? j.result.cosmetic_fixed.toLocaleString("pt-BR") : "—"],
                  ].map(([k, v]) => (
                    <div key={String(k)} className="flex justify-between gap-3">
                      <dt className="text-ink-faint">{k}</dt>
                      <dd className="text-right text-ink">{String(v)}</dd>
                    </div>
                  ))}
                  <div className="pt-2">
                    <Button size="sm" onClick={() => onOpenProcess(j.id)}>
                      Tratar esta imagem
                    </Button>
                  </div>
                </dl>
              </div>
            )}
            {j.status === "done" && (j.result.dropped?.length ?? 0) > 0 && (
              <Banner tone="warning" title="Frames que ficaram de fora">
                {j.result.dropped!.map((d) => d.reason).filter((v, i, a) => a.indexOf(v) === i).join("; ")}.
              </Banner>
            )}
          </JobCard>
        ))
      )}
    </div>
  );
}
