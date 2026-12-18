"use client";

/** Empilhamento: opções de calibração e rejeição, botão de empilhar e os resultados (com o empilhamento esticado). */
import { useState } from "react";
import { Layers } from "lucide-react";
import { Banner, Button, Card, Checkbox, EmptyState, Photo, Slider, useToast } from "@/src/components/ui";
import { ApiError, api, fileUrl, json } from "@/src/services/http";
import type { Diagnosis, Job, ProcessingOptions } from "@/src/services/types";
import { seconds } from "./labels";
import { JobCard } from "./JobCard";

export function StackTab({ sessionId, diagnosis, jobs, options, refresh, onOpenProcess }: {
  sessionId: string; diagnosis: Diagnosis; jobs: Job[]; options: ProcessingOptions; refresh: () => void; onOpenProcess: (stackId: string) => void;
}) {
  const toast = useToast();
  const c = diagnosis.summary.counts;
  const [opts, setOpts] = useState({ rejection: true, sigma: 3, use_darks: true, use_flats: true, use_bias: true });
  const [busy, setBusy] = useState(false);
  const stacks = jobs.filter((j) => j.kind === "stack");
  const running = stacks.some((j) => j.status === "queued" || j.status === "running");
  const accepted = diagnosis.summary.lights_accepted;
  const limit = options.max_lights_per_stack;

  const start = async () => {
    setBusy(true);
    try {
      await api(`/sessions/${sessionId}/stack`, {
        method: "POST",
        body: json({ rejection: opts.rejection, sigma_low: opts.sigma, sigma_high: opts.sigma, use_darks: opts.use_darks, use_flats: opts.use_flats, use_bias: opts.use_bias }),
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
            {accepted} light(s) aceito(s){limit && accepted > limit ? `: o seu plano empilha os ${limit} melhores` : ""}. O melhor frame vira a referência do alinhamento.
          </p>
        </div>
        <div className="grid gap-3 sm:grid-cols-3">
          <Checkbox checked={opts.use_darks && c.dark > 0} disabled={!c.dark} onChange={(v) => setOpts({ ...opts, use_darks: v })} label={`Usar darks (${c.dark})`} />
          <Checkbox checked={opts.use_flats && c.flat > 0} disabled={!c.flat} onChange={(v) => setOpts({ ...opts, use_flats: v })} label={`Usar flats (${c.flat})`} />
          <Checkbox checked={opts.use_bias && c.bias > 0} disabled={!c.bias} onChange={(v) => setOpts({ ...opts, use_bias: v })} label={`Usar bias (${c.bias})`} />
        </div>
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
        {!diagnosis.ready_to_stack && (
          <Banner tone="info">{diagnosis.summary.pending ? "Espere a análise de todos os arquivos terminar." : "São precisos pelo menos 2 lights aceitos."}</Banner>
        )}
        <Button icon={Layers} onClick={start} loading={busy} disabled={!diagnosis.ready_to_stack || running}>
          {running ? "Empilhamento em andamento" : "Empilhar"}
        </Button>
      </Card>

      {stacks.length === 0 ? (
        <EmptyState icon={Layers} title="Nenhum empilhamento ainda" text="Quando terminar, o resultado aparece aqui, esticado para você ver, e pronto para o tratamento." help="processar/empilhamento" />
      ) : (
        stacks.map((j) => (
          <JobCard key={j.id} job={j} onChanged={refresh}>
            {j.status === "done" && (
              <div className="grid gap-4 md:grid-cols-[2fr_1fr]">
                <Photo src={fileUrl(j.urls.before)} alt="Empilhamento esticado" fit="contain" className="max-h-96 w-full rounded-lg" />
                <dl className="space-y-1 text-sm">
                  {[
                    ["Frames usados", `${j.result.used?.length ?? 0}${j.params.limited_from ? ` (de ${j.params.limited_from})` : ""}`],
                    ["Não alinharam", j.result.dropped?.length ?? 0],
                    ["Integração", seconds(j.result.integration_s)],
                    ["Tamanho", `${j.result.width} × ${j.result.height} px`],
                    ["Calibração", Object.keys(j.result.masters ?? {}).join(", ") || "nenhuma"],
                    ["Ruído vs. 1 frame", j.result.noise_gain ? `${j.result.noise_gain.toLocaleString("pt-BR")}× menor` : "—"],
                    ["Pixels rejeitados", j.result.rejected_pct != null ? `${j.result.rejected_pct.toLocaleString("pt-BR")}%` : "—"],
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
