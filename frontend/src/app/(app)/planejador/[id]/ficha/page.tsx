"use client";

/**
 * Ficha de campo: uma folha A4 objetiva para levar sem internet (Imprimir ou "Salvar como PDF" do navegador).
 * Papel branco e tinta econômica vêm do @media print do globals.css; menu e botões somem na impressão.
 */
import { use, useState } from "react";
import { FileDown, Printer } from "lucide-react";
import { Button, ErrorState, PageHeader, SkeletonCard, useToast } from "@/src/components/ui";
import { NightChart } from "@/src/features/sky/NightChart";
import { MODE, RATING } from "@/src/features/sky/labels";
import { useLoad } from "@/src/hooks/useLoad";
import { api, downloadFile } from "@/src/services/http";
import type { ImagingSession, NightProfile } from "@/src/services/types";
import { formatNightDate, formatNumber, hours, localTime } from "@/src/utils/format";

const CAL_LABEL: Record<string, string> = { darks: "Darks", flats: "Flats", bias: "Bias" };

function Box({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="print-avoid-break rounded-lg border border-line p-3">
      <h2 className="mb-2 text-xs font-bold tracking-wide text-ink uppercase">{title}</h2>
      {children}
    </section>
  );
}

export default function FichaPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const toast = useToast();
  const [pdfBusy, setPdfBusy] = useState(false);
  const { data, error, loading, reload } = useLoad(async () => {
    const [session, night] = await Promise.all([api<ImagingSession>(`/sessions/${id}`), api<NightProfile>(`/sessions/${id}/night`)]);
    return { session, night };
  }, [id]);

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading || !data) return <SkeletonCard lines={8} />;

  const { session: s, night } = data;
  if (!s.plan.night || !s.plan.recommendation || !s.plan.location) return <ErrorState message="Esta sessão não tem plano da noite: a ficha de campo não se aplica." />;
  const p = s.plan.night;
  const rec = s.plan.recommendation;
  const loc = s.plan.location;
  const rig = s.plan.rig;
  const settings: [string, string][] = [];
  if (rec.exposure_s) settings.push(["Exposição", `${rec.exposure_s} s`]);
  if (rec.exposure) settings.push(["Exposição", rec.exposure]);
  if (rec.iso) settings.push(["ISO", rec.iso]);
  if (rec.aperture) settings.push(["Abertura", rec.aperture]);
  if (rec.lights) settings.push(["Lights", `${rec.lights} fotos${rec.integration_min ? ` (${rec.integration_min} min)` : ""}`]);
  if (rec.interval_s) settings.push(["Intervalo", `${rec.interval_s} s`]);
  if (rec.white_balance) settings.push(["Balanço de branco", rec.white_balance]);
  const target = p.target;

  return (
    <div className="mx-auto max-w-[190mm] space-y-3 text-sm text-ink">
      <div className="no-print">
        <PageHeader
          back={{ label: "Voltar à sessão", href: `/planejador/${s.id}` }}
          title="Ficha de campo"
          subtitle="Confira e imprima, ou baixe o PDF pronto (A4) para levar no celular."
          actions={
            <>
              <Button
                variant="secondary"
                icon={FileDown}
                loading={pdfBusy}
                onClick={async () => {
                  setPdfBusy(true);
                  try {
                    await downloadFile(`/sessions/${s.id}/field-sheet.pdf`, `ficha-${s.night_date}.pdf`);
                  } catch (err) {
                    toast.error(err instanceof Error ? err.message : "Não foi possível gerar o PDF.");
                  } finally {
                    setPdfBusy(false);
                  }
                }}
              >
                Baixar PDF
              </Button>
              <Button icon={Printer} onClick={() => window.print()}>
                Imprimir
              </Button>
            </>
          }
        />
      </div>

      <header className="flex items-start justify-between gap-4 border-b border-line pb-2">
        <div>
          <h1 className="text-xl font-bold">{s.title}</h1>
          <p className="text-ink-muted">
            Noite de {formatNightDate(s.night_date)} · {loc.name} ({formatNumber(loc.latitude, 4)}, {formatNumber(loc.longitude, 4)}, {loc.elevation_m} m)
          </p>
          <p className="text-ink-muted">
            {MODE[rec.mode].label}
            {target ? ` · alvo: ${target.name}` : ""}
            {rig ? ` · kit: ${rig.name} (${rig.camera} + ${rig.optic})` : ""}
          </p>
        </div>
        <p className="shrink-0 text-right text-xs text-ink-muted">
          {RATING[p.rating].label}
          <br />
          SmartCosmos
        </p>
      </header>

      <div className="grid grid-cols-2 gap-3">
        <Box title={`Horários (${p.timezone.replace("_", " ")})`}>
          <table className="w-full">
            <tbody>
              {[
                ["Pôr do Sol", p.sun.sunset],
                ["Noite escura começa", p.sun.astronomical_dusk],
                ["Noite escura termina", p.sun.astronomical_dawn],
                ["Nascer do Sol", p.sun.sunrise],
                ["Lua nasce / se põe", null],
              ].map(([label, v]) => (
                <tr key={label as string}>
                  <th scope="row" className="py-0.5 pr-2 text-left font-normal text-ink-muted">
                    {label}
                  </th>
                  <td className="py-0.5 text-right font-semibold tabular-nums">
                    {label === "Lua nasce / se põe" ? `${localTime(p.moon.rise)} / ${localTime(p.moon.set)}` : localTime(v as string | null)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-1 text-xs text-ink-muted">
            {p.moon.phase_name}, {Math.round(p.moon.illumination * 100)}% iluminada · escuro sem Lua: {hours(p.moonless_dark_hours)}
          </p>
        </Box>
        <Box title="Configuração da câmera">
          {settings.length ? (
            <table className="w-full">
              <tbody>
                {settings.map(([k, v]) => (
                  <tr key={k + v}>
                    <th scope="row" className="py-0.5 pr-2 text-left align-top font-normal text-ink-muted">
                      {k}
                    </th>
                    <td className="py-0.5 font-semibold">{v}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="text-ink-muted">Sem kit escolhido: use a calculadora de exposição.</p>
          )}
        </Box>
      </div>

      {(target || p.milky_way_core.hours_dark > 0) && (
        <Box title="Quando fotografar">
          <ul className="space-y-0.5">
            {target && (
              <li>
                <strong>{target.name}</strong>: ponto mais alto às {localTime(target.best_time)} ({target.max_alt_dark === null ? "—" : `${Math.round(target.max_alt_dark)}°`});{" "}
                {target.windows.length ? target.windows.map((w) => `${localTime(w.start)}–${localTime(w.end)}`).join(", ") + " acima de 30° sem Lua" : "sem janela acima de 30° sem Lua"}.
              </li>
            )}
            {p.milky_way_core.hours_dark > 0 && (
              <li>
                <strong>Núcleo da Via Láctea</strong>: nasce {localTime(p.milky_way_core.rise)}, melhor às {localTime(p.milky_way_core.best_time)}
                {p.milky_way_core.windows.length ? `; sem Lua ${p.milky_way_core.windows.map((w) => `${localTime(w.start)}–${localTime(w.end)}`).join(", ")}` : ""}.
              </li>
            )}
          </ul>
        </Box>
      )}

      {night.series && (
        <div className="print-avoid-break">
          <NightChart series={night.series} targetName={night.target?.name} />
        </div>
      )}

      <div className="grid grid-cols-2 gap-3">
        <Box title="Checklist">
          <ul className="space-y-1">
            {s.checklist.map((i) => (
              <li key={i.id} className="flex items-start gap-2">
                <span aria-hidden className="mt-0.5 inline-flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-sm border border-ink-faint text-[10px]">
                  {i.done ? "✓" : ""}
                </span>
                {i.text}
              </li>
            ))}
          </ul>
        </Box>
        <div className="space-y-3">
          {rec.calibration && Object.keys(rec.calibration).length > 0 && (
            <Box title="Calibração (no fim da sessão)">
              <ul className="space-y-1">
                {Object.entries(rec.calibration).map(([k, c]) => (
                  <li key={k}>
                    <strong>
                      {CAL_LABEL[k] ?? k} ({c.count})
                    </strong>
                    : {c.how}
                  </li>
                ))}
              </ul>
            </Box>
          )}
          <Box title="Passo a passo no local">
            <ol className="list-decimal space-y-0.5 pl-4">
              <li>Monte o tripé firme e nivelado; ligue o modo vermelho do app.</li>
              <li>Câmera em M, RAW, foco manual; estabilização e redução de ruído desligadas.</li>
              <li>Foco: Live View com zoom máximo numa estrela brilhante até ficar o menor ponto possível.</li>
              <li>Foto de teste com as configurações acima; amplie e confira estrelas redondas nos cantos.</li>
              <li>Dispare a sequência com o intervalômetro; confira o histograma de vez em quando.</li>
              <li>No fim: darks com a tampa na lente; flats antes de mexer no foco.</li>
            </ol>
          </Box>
          {rec.notes.length > 0 && (
            <Box title="Dicas">
              <ul className="list-disc space-y-0.5 pl-4">
                {rec.notes.map((n) => (
                  <li key={n}>{n}</li>
                ))}
              </ul>
            </Box>
          )}
        </div>
      </div>

      <Box title="Anotações">
        {s.notes ? <p className="whitespace-pre-wrap">{s.notes}</p> : <div className="h-20" />}
      </Box>
      <p className="text-center text-[10px] text-ink-faint">
        Efemérides: JPL DE421 (skyfield). Horários calculados para o local; confira o céu no dia. Gerado pelo SmartCosmos.
      </p>
    </div>
  );
}
