"use client";

/** Diagnóstico da sessão: números da noite e achados com o que fazer. Tudo calculado, sem IA. */
import { Clock, Focus, Images, Moon, Stars } from "lucide-react";
import { Banner, Card, EmptyState, KpiCard, StatusBadge } from "@/src/components/ui";
import type { Diagnosis } from "@/src/services/types";
import { SEVERITY_TONE } from "./labels";

const SEV_LABEL = { danger: "Grave", warning: "Atenção", info: "Dica" } as const;

function n(v: number | null | undefined, d = 1) {
  return v == null ? "—" : v.toLocaleString("pt-BR", { maximumFractionDigits: d });
}

export function DiagnosisTab({ diagnosis }: { diagnosis: Diagnosis }) {
  const s = diagnosis.summary;
  if (!s.counts.light && !s.counts.dark && !s.counts.flat && !s.counts.bias) {
    return (
      <EmptyState
        icon={Images}
        title="Sem arquivos para diagnosticar"
        text="Envie os frames na aba Frames. O diagnóstico aparece aqui assim que a análise de cada arquivo terminar."
        help="processar/enviar-e-diagnosticar-frames"
      />
    );
  }
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard icon={Images} label="Lights aceitos" value={`${s.lights_accepted} de ${s.counts.light}`} hint={`${s.counts.dark} darks · ${s.counts.flat} flats · ${s.counts.bias} bias`} />
        <KpiCard icon={Clock} label="Integração" value={s.integration_label} hint={s.exposures_s.length ? `exposições: ${s.exposures_s.map((e) => `${e} s`).join(", ")}` : "exposição não informada"} />
        {s.mode === "lunar" ? (
          <KpiCard icon={Moon} label="Método sugerido" value="Lua" hint={s.mode_reason} />
        ) : (
          <>
        <KpiCard icon={Focus} label="HFR mediano (foco)" value={`${n(s.medians.hfr_px)} px`} hint={`excentricidade ${n(s.medians.eccentricity, 2)}`} />
        <KpiCard icon={Stars} label="Estrelas por frame" value={n(s.medians.stars, 0)} hint={s.isos.length ? `ISO ${s.isos.join(", ")}` : undefined} />
          </>
        )}
      </div>
      {diagnosis.ready_to_stack ? (
        <Banner tone="success" title="Pronto para empilhar">
          Os lights aceitos já podem ir para o empilhamento. Confira os avisos abaixo antes, se houver.
        </Banner>
      ) : s.pending ? (
        <Banner tone="info">Ainda há {s.pending} arquivo(s) em análise. Esta página atualiza sozinha.</Banner>
      ) : null}
      {diagnosis.findings.length > 0 && (
        <Card className="space-y-3">
          <h3 className="text-sm font-semibold text-ink">O que encontramos</h3>
          <ul className="space-y-3">
            {diagnosis.findings.map((f) => (
              <li key={f.code} className="flex gap-3">
                <span className="shrink-0">
                  <StatusBadge tone={SEVERITY_TONE[f.severity]}>{SEV_LABEL[f.severity]}</StatusBadge>
                </span>
                <div>
                  <p className="text-sm font-medium text-ink">{f.title}</p>
                  <p className="text-sm text-ink-muted">{f.detail}</p>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      )}
      <p className="text-xs text-ink-faint">
        Diagnóstico calculado pelas métricas de cada arquivo, comparadas com a mediana desta sessão. Nada aqui foi escrito por IA.
      </p>
    </div>
  );
}
