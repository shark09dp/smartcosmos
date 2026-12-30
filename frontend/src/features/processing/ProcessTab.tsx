"use client";

/**
 * Tratamento "Auto-Cosmos": o diagnóstico da imagem sugere o tratamento (AdvicePanel); aplique, ajuste se quiser, veja
 * a prévia (imagem reduzida, rápida) comparando antes e depois, e gere a versão final em resolução cheia.
 */
import { useState } from "react";
import { Eye, Sparkles, Wand2 } from "lucide-react";
import {
  Banner, BeforeAfter, Button, Card, Checkbox, EmptyState, Field, Select, Slider, cn, useToast,
} from "@/src/components/ui";
import { ApiError, api, fileUrl, json } from "@/src/services/http";
import type { Job, ProcessParams, ProcessingOptions } from "@/src/services/types";
import { formatDateTime } from "@/src/utils/format";
import { AdvicePanel } from "./AdvicePanel";
import { FORMAT_LABEL, LUNAR_LABEL, PLANET_LABEL } from "./labels";
import { ReviewPanel } from "./ReviewPanel";
import { JobCard } from "./JobCard";

const COLOR_OPTIONS: { key: ProcessParams["color_calibration"]; label: string }[] = [
  { key: "photometric", label: "Fotométrica (catálogo Gaia)" },
  { key: "stars", label: "Pela média das estrelas" },
  { key: "none", label: "Não calibrar" },
];

const pct = (v: number) => `${Math.round(v * 100)}%`;

export function ProcessTab({ jobs, options, stackId, setStackId, refresh }: {
  jobs: Job[]; options: ProcessingOptions; stackId: string | null; setStackId: (id: string) => void; refresh: () => void;
}) {
  const toast = useToast();
  const stacks = jobs.filter((j) => j.kind === "stack" && j.status === "done");
  const stack = stacks.find((j) => j.id === stackId) ?? stacks[0] ?? null;
  const [preset, setPreset] = useState(options.presets[0]?.key ?? "natural");
  const [params, setParams] = useState<ProcessParams>(options.presets[0].params);
  const [formats, setFormats] = useState<string[]>(["jpg", "tiff"]);
  const [busy, setBusy] = useState<"" | "preview" | "final">("");
  const [source, setSource] = useState<"auto" | "stack" | "frame">("auto");

  const children = jobs.filter((j) => stack && j.source_job_id === stack.id);
  const previews = children.filter((j) => j.kind === "process_preview");
  const lastPreview = previews.find((j) => j.status === "done");
  const previewRunning = previews.some((j) => j.status === "queued" || j.status === "running");
  const finals = children.filter((j) => j.kind === "process");

  if (!stack) {
    return <EmptyState icon={Wand2} title="Nada para tratar ainda" text="O tratamento parte de um empilhamento concluído. Empilhe os lights na aba Empilhar." help="processar/tratamento-auto-cosmos" />;
  }

  // Cada método só combina com um preset (mesma regra da API). Resultados antigos não dizem o método: mostram todos.
  const mode = stack.result.mode;
  const needed = mode === "planetary" ? (stack.result.planetary?.surface ? "lunar" : "planet") : mode === "lunar" || mode === "mosaic" ? "lunar" : null;
  const lunar = needed !== null; // superfície: Lua ou planeta, sem os passos de céu profundo
  const names = needed === "planet" ? PLANET_LABEL : LUNAR_LABEL;
  const presets = options.presets.filter((p) => (needed ? p.key === needed : p.key !== "planet" && (!mode || p.key !== "lunar")));
  const active = presets.some((p) => p.key === preset) ? preset : presets[0].key;
  const values = active === preset ? params : presets[0].params;
  const winner = stack.result.quality?.winner ?? "stack";

  const set = <K extends keyof ProcessParams>(k: K, v: ProcessParams[K]) => {
    setPreset(active);
    setParams({ ...values, [k]: v });
  };
  const choosePreset = (key: string) => {
    const p = options.presets.find((x) => x.key === key);
    if (!p) return;
    setPreset(key);
    setParams(p.params);
  };

  const run = async (preview: boolean, override?: { preset: string; params: ProcessParams }) => {
    setBusy(preview ? "preview" : "final");
    try {
      const body = { preset: override?.preset ?? active, overrides: override?.params ?? values, preview, formats, source };
      await api(`/jobs/${stack.id}/process`, { method: "POST", body: json(body) });
      if (!preview) toast.success("Versão final na fila. Ela aparece abaixo quando terminar.");
      refresh();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível iniciar o tratamento.");
    } finally {
      setBusy("");
    }
  };

  const applyAdvice = (key: string, recommended: ProcessParams) => {
    setPreset(key);
    setParams(recommended);
    toast.success("Tratamento recomendado aplicado. Gerando a prévia…");
    run(true, { preset: key, params: recommended });
  };

  const applyReview = (key: string, next: ProcessParams) => {
    setPreset(key);
    setParams(next);
    toast.success("Ajustes da avaliação aplicados. Gerando a prévia…");
    run(true, { preset: key, params: next });
  };

  const check = lastPreview?.result.report?.quality;
  const reportSource = lastPreview?.result.report?.source;
  const beforeUrl = reportSource === "frame" && stack.urls.frame ? stack.urls.frame : stack.urls.before;
  const report = lastPreview?.result.report as
    | { gradient?: string; denoise?: string; color_calibration?: string; color_note?: string; pcc_stars?: number }
    | undefined;
  const colorText = (r: NonNullable<typeof report>) =>
    r.color_calibration === "photometric" ? `fotométrica (${r.pcc_stars} estrelas do Gaia)` : r.color_calibration === "stars" ? "pela média das estrelas" : "sem calibração";

  return (
    <div className="space-y-4">
      {stacks.length > 1 && (
        <Field label="Empilhamento" className="max-w-sm">
          <Select value={stack.id} onChange={(e) => setStackId(e.target.value)}>
            {stacks.map((s) => (
              <option key={s.id} value={s.id}>
                {formatDateTime(s.created_at)} · {s.result.used?.length ?? 0} frames
              </option>
            ))}
          </Select>
        </Field>
      )}

      <AdvicePanel key={stack.id} stackId={stack.id} onApply={applyAdvice} />

      <div className="grid gap-4 lg:grid-cols-[1fr_22rem]">
        <div className="space-y-3">
          {lastPreview?.urls.after && beforeUrl ? (
            <BeforeAfter before={fileUrl(beforeUrl)} after={fileUrl(lastPreview.urls.after)} beforeLabel={reportSource === "frame" ? "Melhor foto" : "Empilhado"} afterLabel="Tratado" />
          ) : (
            <Card className="flex min-h-64 flex-col items-center justify-center gap-3 text-center">
              <Eye className="h-8 w-8 text-ink-faint" aria-hidden />
              <p className="text-sm text-ink-muted">{previewRunning ? "Gerando a prévia…" : "Escolha um preset e clique em Pré-visualizar para comparar antes e depois."}</p>
            </Card>
          )}
          {previews[0]?.status === "failed" && <Banner tone="danger">{previews[0].error}</Banner>}
          {check && (
            <Banner tone={check.issues.length ? "warning" : "success"} title={check.issues.length ? "A foto sem tratamento pode estar melhor" : "Conferência de qualidade ok"}>
              {check.issues.length
                ? `Encontrei: ${check.issues.join(", ")}. Reduza o brilho, a nitidez ou a saturação e gere a prévia de novo.`
                : check.softened
                  ? `A primeira versão saiu com ${check.first_issues?.join(", ")}; refiz com ajustes mais suaves.`
                  : "Sem partes estouradas nem cor falsa em relação à foto sem tratamento."}
            </Banner>
          )}
          {lastPreview && <ReviewPanel key={lastPreview.id} treated={lastPreview} jobs={jobs} onApply={applyReview} refresh={refresh} />}
          {stack.urls.frame && lastPreview?.urls.after && (
            <details className="text-sm">
              <summary className="cursor-pointer text-ink-muted">Comparar com a melhor foto sozinha</summary>
              <div className="mt-2">
                <BeforeAfter before={fileUrl(stack.urls.frame)} after={fileUrl(lastPreview.urls.after)} beforeLabel="Melhor foto" afterLabel="Tratado" />
              </div>
            </details>
          )}
          {report && !lunar && (
            <p className="text-xs text-ink-faint">
              Gradiente: {report.gradient === "ai" ? "IA do GraXpert" : report.gradient === "auto" ? "automático" : "não removido"} · Ruído: {report.denoise} · Cor:{" "}
              {colorText(report)}
              {values.gradient === "ai" && report.gradient !== "ai" && " · o modelo de IA do GraXpert não está instalado, usamos o automático"}
              {report.color_note && ` · ${report.color_note}`}
            </p>
          )}
        </div>

        <Card className="space-y-4">
          {stack.urls.frame && (
            <Field label="Partir de" hint={`Recomendado: ${winner === "frame" ? "melhor foto" : "empilhamento"}. ${stack.result.quality?.reasons.join("; ") ?? ""}`}>
              <Select value={source} onChange={(e) => setSource(e.target.value as typeof source)}>
                <option value="auto">O recomendado ({winner === "frame" ? "melhor foto" : "empilhamento"})</option>
                <option value="stack">Empilhamento</option>
                <option value="frame">Melhor foto sozinha</option>
              </Select>
            </Field>
          )}
          <div>
            <p className="mb-2 text-sm font-medium text-ink">Preset</p>
            <div className="flex flex-wrap gap-2">
              {presets.map((p) => (
                <button
                  key={p.key}
                  type="button"
                  onClick={() => choosePreset(p.key)}
                  aria-pressed={active === p.key}
                  className={cn("rounded-lg border px-3 py-1.5 text-sm", active === p.key ? "border-accent bg-accent-soft text-accent-ink" : "border-line text-ink-muted hover:text-ink")}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>
          {!lunar && (
            <>
          <Field label="Remoção de gradiente">
            <Select value={values.gradient} onChange={(e) => set("gradient", e.target.value as ProcessParams["gradient"])}>
              {options.gradient_methods.map((m) => (
                <option key={m.key} value={m.key}>
                  {m.label}
                </option>
              ))}
            </Select>
          </Field>
          <Slider label="Força do gradiente" value={values.gradient_strength} min={0} max={1} onChange={(v) => set("gradient_strength", v)} format={pct} disabled={values.gradient === "none"} />
          <Field label="Calibração de cor">
            <Select value={values.color_calibration} onChange={(e) => set("color_calibration", e.target.value as ProcessParams["color_calibration"])}>
              {COLOR_OPTIONS.map((o) => (
                <option key={o.key} value={o.key}>
                  {o.label}
                </option>
              ))}
            </Select>
          </Field>
            </>
          )}
          <Slider label={lunar ? names.deconvolution : "Deconvolução (nitidez)"} value={values.deconvolution} min={0} max={1} onChange={(v) => set("deconvolution", v)} format={pct} />
          <Slider label={lunar ? names.stretch : "Stretch (brilho das partes fracas)"} value={values.stretch} min={0} max={1} onChange={(v) => set("stretch", v)} format={pct} />
          {!lunar && (
            <>
          <Slider label="Nível do fundo do céu" value={values.background_level} min={0.03} max={0.3} step={0.01} onChange={(v) => set("background_level", v)} format={pct} />
            </>
          )}
          <Field label="Redução de ruído">
            <Select value={values.denoise} onChange={(e) => set("denoise", e.target.value as ProcessParams["denoise"])}>
              {options.denoise_methods.filter((m) => !lunar || m.key === "none" || m.key === "wavelet").map((m) => (
                <option key={m.key} value={m.key}>
                  {m.label}
                </option>
              ))}
            </Select>
          </Field>
          <Slider label="Força da redução de ruído" value={values.denoise_strength} min={0} max={1} onChange={(v) => set("denoise_strength", v)} format={pct} disabled={values.denoise === "none"} />
          {!lunar && (
            <>
          <Slider label="Redução de estrelas" value={values.star_reduction} min={0} max={1} onChange={(v) => set("star_reduction", v)} format={pct} />
          <Slider label="HDR (detalhe nos núcleos)" value={values.hdr} min={0} max={1} onChange={(v) => set("hdr", v)} format={pct} />
            </>
          )}
          <Slider label="Contraste local" value={values.local_contrast} min={0} max={1} onChange={(v) => set("local_contrast", v)} format={pct} />
          <Slider label="Contraste" value={values.contrast} min={0} max={0.6} onChange={(v) => set("contrast", v)} format={pct} />
          <Slider label={lunar ? names.saturation : "Saturação"} value={values.saturation} min={0} max={2.5} onChange={(v) => set("saturation", v)} format={(v) => `${v.toLocaleString("pt-BR", { maximumFractionDigits: 2 })}×`} />
          {!lunar && (
            <>
          <Slider label="Remoção do verde (SCNR)" value={values.scnr} min={0} max={1} onChange={(v) => set("scnr", v)} format={pct} />
          <Slider label="Corte das bordas" value={values.crop_pct} min={0} max={15} step={0.5} onChange={(v) => set("crop_pct", v)} format={(v) => `${v.toLocaleString("pt-BR")}%`} />
            </>
          )}
          <Button icon={Eye} variant="secondary" className="w-full" onClick={() => run(true)} loading={busy === "preview" || previewRunning}>
            Pré-visualizar
          </Button>
          <div className="space-y-2 border-t border-line pt-4">
            <p className="text-sm font-medium text-ink">Versão final</p>
            {options.formats.map((f) => (
              <Checkbox
                key={f}
                checked={formats.includes(f)}
                onChange={(on) => setFormats((cur) => (on ? [...cur, f] : cur.filter((x) => x !== f)))}
                label={FORMAT_LABEL[f] ?? f}
              />
            ))}
            {options.max_export_px && <p className="text-xs text-ink-faint">O seu plano exporta até {options.max_export_px} px no lado maior.</p>}
            <Button icon={Sparkles} className="w-full" onClick={() => run(false)} loading={busy === "final"} disabled={!formats.length}>
              Gerar versão final
            </Button>
          </div>
        </Card>
      </div>

      {finals.map((j) => (
        <JobCard key={j.id} job={j} onChanged={refresh}>
          {j.status === "done" && j.urls.after && (
            <p className="text-sm text-ink-muted">
              Preset {options.presets.find((p) => p.key === j.params.preset)?.label ?? j.params.preset}
              {j.result.report?.source === "frame" && " · a partir da melhor foto"}
              {j.result.report?.export_size && ` · ${j.result.report.export_size[0]} × ${j.result.report.export_size[1]} px`}
            </p>
          )}
        </JobCard>
      ))}
    </div>
  );
}
