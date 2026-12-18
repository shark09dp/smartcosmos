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
import { FORMAT_LABEL } from "./labels";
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

  const children = jobs.filter((j) => stack && j.source_job_id === stack.id);
  const previews = children.filter((j) => j.kind === "process_preview");
  const lastPreview = previews.find((j) => j.status === "done");
  const previewRunning = previews.some((j) => j.status === "queued" || j.status === "running");
  const finals = children.filter((j) => j.kind === "process");

  if (!stack) {
    return <EmptyState icon={Wand2} title="Nada para tratar ainda" text="O tratamento parte de um empilhamento concluído. Empilhe os lights na aba Empilhar." help="processar/tratamento-auto-cosmos" />;
  }

  const set = <K extends keyof ProcessParams>(k: K, v: ProcessParams[K]) => setParams((p) => ({ ...p, [k]: v }));
  const choosePreset = (key: string) => {
    const p = options.presets.find((x) => x.key === key);
    if (!p) return;
    setPreset(key);
    setParams(p.params);
  };

  const run = async (preview: boolean, override?: { preset: string; params: ProcessParams }) => {
    setBusy(preview ? "preview" : "final");
    try {
      const body = { preset: override?.preset ?? preset, overrides: override?.params ?? params, preview, formats };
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
          {lastPreview?.urls.after && stack.urls.before ? (
            <BeforeAfter before={fileUrl(stack.urls.before)} after={fileUrl(lastPreview.urls.after)} beforeLabel="Empilhado" afterLabel="Tratado" />
          ) : (
            <Card className="flex min-h-64 flex-col items-center justify-center gap-3 text-center">
              <Eye className="h-8 w-8 text-ink-faint" aria-hidden />
              <p className="text-sm text-ink-muted">{previewRunning ? "Gerando a prévia…" : "Escolha um preset e clique em Pré-visualizar para comparar antes e depois."}</p>
            </Card>
          )}
          {previews[0]?.status === "failed" && <Banner tone="danger">{previews[0].error}</Banner>}
          {report && (
            <p className="text-xs text-ink-faint">
              Gradiente: {report.gradient === "ai" ? "IA do GraXpert" : report.gradient === "auto" ? "automático" : "não removido"} · Ruído: {report.denoise} · Cor:{" "}
              {colorText(report)}
              {params.gradient === "ai" && report.gradient !== "ai" && " · o modelo de IA do GraXpert não está instalado, usamos o automático"}
              {report.color_note && ` · ${report.color_note}`}
            </p>
          )}
        </div>

        <Card className="space-y-4">
          <div>
            <p className="mb-2 text-sm font-medium text-ink">Preset</p>
            <div className="flex flex-wrap gap-2">
              {options.presets.map((p) => (
                <button
                  key={p.key}
                  type="button"
                  onClick={() => choosePreset(p.key)}
                  aria-pressed={preset === p.key}
                  className={cn("rounded-lg border px-3 py-1.5 text-sm", preset === p.key ? "border-accent bg-accent-soft text-accent-ink" : "border-line text-ink-muted hover:text-ink")}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>
          <Field label="Remoção de gradiente">
            <Select value={params.gradient} onChange={(e) => set("gradient", e.target.value as ProcessParams["gradient"])}>
              {options.gradient_methods.map((m) => (
                <option key={m.key} value={m.key}>
                  {m.label}
                </option>
              ))}
            </Select>
          </Field>
          <Slider label="Força do gradiente" value={params.gradient_strength} min={0} max={1} onChange={(v) => set("gradient_strength", v)} format={pct} disabled={params.gradient === "none"} />
          <Field label="Calibração de cor">
            <Select value={params.color_calibration} onChange={(e) => set("color_calibration", e.target.value as ProcessParams["color_calibration"])}>
              {COLOR_OPTIONS.map((o) => (
                <option key={o.key} value={o.key}>
                  {o.label}
                </option>
              ))}
            </Select>
          </Field>
          <Slider label="Deconvolução (nitidez)" value={params.deconvolution} min={0} max={1} onChange={(v) => set("deconvolution", v)} format={pct} />
          <Slider label="Stretch (brilho das partes fracas)" value={params.stretch} min={0} max={1} onChange={(v) => set("stretch", v)} format={pct} />
          <Slider label="Nível do fundo do céu" value={params.background_level} min={0.03} max={0.3} step={0.01} onChange={(v) => set("background_level", v)} format={pct} />
          <Field label="Redução de ruído">
            <Select value={params.denoise} onChange={(e) => set("denoise", e.target.value as ProcessParams["denoise"])}>
              {options.denoise_methods.map((m) => (
                <option key={m.key} value={m.key}>
                  {m.label}
                </option>
              ))}
            </Select>
          </Field>
          <Slider label="Força da redução de ruído" value={params.denoise_strength} min={0} max={1} onChange={(v) => set("denoise_strength", v)} format={pct} disabled={params.denoise === "none"} />
          <Slider label="Redução de estrelas" value={params.star_reduction} min={0} max={1} onChange={(v) => set("star_reduction", v)} format={pct} />
          <Slider label="HDR (detalhe nos núcleos)" value={params.hdr} min={0} max={1} onChange={(v) => set("hdr", v)} format={pct} />
          <Slider label="Contraste local" value={params.local_contrast} min={0} max={1} onChange={(v) => set("local_contrast", v)} format={pct} />
          <Slider label="Contraste" value={params.contrast} min={0} max={0.6} onChange={(v) => set("contrast", v)} format={pct} />
          <Slider label="Saturação" value={params.saturation} min={0} max={2.5} onChange={(v) => set("saturation", v)} format={(v) => `${v.toLocaleString("pt-BR", { maximumFractionDigits: 2 })}×`} />
          <Slider label="Remoção do verde (SCNR)" value={params.scnr} min={0} max={1} onChange={(v) => set("scnr", v)} format={pct} />
          <Slider label="Corte das bordas" value={params.crop_pct} min={0} max={15} step={0.5} onChange={(v) => set("crop_pct", v)} format={(v) => `${v.toLocaleString("pt-BR")}%`} />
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
              {j.result.report?.export_size && ` · ${j.result.report.export_size[0]} × ${j.result.report.export_size[1]} px`}
            </p>
          )}
        </JobCard>
      ))}
    </div>
  );
}
