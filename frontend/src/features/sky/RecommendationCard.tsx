"use client";

/** Configurações recomendadas para a noite (o "porquê" de cada número fica na ajuda e na calculadora). */
import Link from "next/link";
import { Banner, Card, StatusBadge } from "@/src/components/ui";
import type { Recommendation, RigInfo } from "@/src/services/types";
import { formatNumber } from "@/src/utils/format";
import { MODE } from "./labels";

const CAL_LABEL: Record<string, string> = { darks: "Darks", flats: "Flats", bias: "Bias" };

export function RecommendationCard({ rec, rig }: { rec: Recommendation; rig: RigInfo | null }) {
  const mode = MODE[rec.mode];
  const rows: [string, string][] = [];
  if (rec.exposure_s) rows.push(["Exposição", `${rec.exposure_s} s${rig && !rig.tracking ? " (NPF, tripé fixo)" : ""}`]);
  if (rec.exposure) rows.push(["Exposição", rec.exposure]);
  if (rec.iso) rows.push(["ISO", rec.iso]);
  if (rec.aperture) rows.push(["Abertura", rec.aperture]);
  if (rec.lights) rows.push(["Fotos (lights)", `${rec.lights}${rec.integration_min ? ` · ${rec.integration_min} min no total` : ""}`]);
  if (rec.interval_s) rows.push(["Intervalo entre fotos", `${rec.interval_s} s`]);
  if (rec.white_balance) rows.push(["Balanço de branco", rec.white_balance]);

  return (
    <Card className="print-avoid-break space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-ink">Configuração recomendada</h3>
        <StatusBadge tone="accent">
          <mode.icon className="mr-1 inline h-3.5 w-3.5" aria-hidden />
          {mode.label}
        </StatusBadge>
      </div>
      {rig && (
        <p className="text-xs text-ink-faint">
          Kit {rig.name}: {rig.camera} + {rig.optic} ({formatNumber(rig.focal_mm, 0)} mm f/{formatNumber(rig.f_number, 1)})
          {rig.mount ? ` em ${rig.mount}` : " em tripé fixo"}.
        </p>
      )}
      {rows.length > 0 && (
        <table className="w-full text-sm">
          <tbody className="divide-y divide-line">
            {rows.map(([k, v]) => (
              <tr key={k + v}>
                <th scope="row" className="py-1.5 pr-3 text-left font-normal text-ink-muted">
                  {k}
                </th>
                <td className="py-1.5 font-medium text-ink">{v}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {rec.calibration && Object.keys(rec.calibration).length > 0 && (
        <div>
          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-faint">Fotos de calibração</h4>
          <ul className="space-y-1.5 text-sm">
            {Object.entries(rec.calibration).map(([k, c]) => (
              <li key={k}>
                <strong className="text-ink">
                  {CAL_LABEL[k] ?? k}: {c.count}
                </strong>{" "}
                <span className="text-ink-muted">— {c.how}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {rec.framing && (
        <Banner tone={rec.framing.verdict === "bom" ? "success" : "warning"} title="Enquadramento">
          Campo de {formatNumber(rec.framing.fov_w_deg, 1)}° × {formatNumber(rec.framing.fov_h_deg, 1)}°; o alvo mede cerca de{" "}
          {formatNumber(rec.framing.target_size_deg, 1)}°. {rec.framing.text}
        </Banner>
      )}
      {rec.notes.length > 0 && (
        <ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted">
          {rec.notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}
      {!rig && rec.mode !== "moon" && rec.mode !== "planet" && (
        <p className="no-print text-sm">
          <Link href="/equipamentos?tab=kits" className="text-accent hover:underline">
            Montar um kit
          </Link>{" "}
          para ver exposição e ISO calculados para o seu equipamento.
        </p>
      )}
    </Card>
  );
}
