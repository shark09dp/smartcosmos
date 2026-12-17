"use client";

/** Calculadora de exposição: por kit ou com valores livres. Regra dos 500, NPF simples/completa, campo e escala. */
import { useEffect, useState } from "react";
import { Calculator, Star, Timer } from "lucide-react";
import { Banner, Button, Card, Field, Input, KpiCard, Select } from "@/src/components/ui";
import { ApiError, api, json } from "@/src/services/http";
import type { ExposureReport, Rig } from "@/src/services/types";
import { formatNumber } from "@/src/utils/format";

export function CalculatorTab({ rigs, initialRigId }: { rigs: Rig[]; initialRigId: string | null }) {
  const [mode, setMode] = useState<"rig" | "free">(rigs.length ? "rig" : "free");
  const [rigId, setRigId] = useState(initialRigId ?? rigs[0]?.id ?? "");
  const [free, setFree] = useState({ sensor_width_mm: "36", sensor_height_mm: "24", pixel_size_um: "5.9", focal_mm: "14", f_number: "2.8" });
  const [declination, setDeclination] = useState("0");
  const [tracking, setTracking] = useState(false);
  const [report, setReport] = useState<ExposureReport | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (initialRigId) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- kit escolhido em outra aba
      setRigId(initialRigId);
      setMode("rig");
    }
  }, [initialRigId]);

  const calculate = async (e?: React.FormEvent) => {
    e?.preventDefault();
    setError("");
    setLoading(true);
    const num = (s: string) => Number(s.replace(",", "."));
    const body =
      mode === "rig"
        ? { rig_id: rigId, declination_deg: num(declination), tracking }
        : { ...Object.fromEntries(Object.entries(free).map(([k, v]) => [k, num(v)])), declination_deg: num(declination), tracking };
    try {
      setReport(await api<ExposureReport>("/calculators/exposure", { method: "POST", body: json(body) }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível calcular.");
    } finally {
      setLoading(false);
    }
  };

  const setF = (k: keyof typeof free) => (e: React.ChangeEvent<HTMLInputElement>) => setFree((f) => ({ ...f, [k]: e.target.value }));

  return (
    <div className="grid gap-4 lg:grid-cols-5">
      <Card className="lg:col-span-2">
        <form onSubmit={calculate} className="space-y-4" data-tour="calculadora">
          <Field label="Calcular com">
            <Select value={mode} onChange={(e) => setMode(e.target.value as "rig" | "free")}>
              <option value="rig" disabled={!rigs.length}>
                Um dos meus kits
              </option>
              <option value="free">Valores livres</option>
            </Select>
          </Field>
          {mode === "rig" ? (
            <Field label="Kit">
              <Select required value={rigId} onChange={(e) => setRigId(e.target.value)}>
                {rigs.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
              </Select>
            </Field>
          ) : (
            <div className="grid grid-cols-2 gap-3">
              <Field label="Sensor: largura (mm)">
                <Input inputMode="decimal" required value={free.sensor_width_mm} onChange={setF("sensor_width_mm")} />
              </Field>
              <Field label="Sensor: altura (mm)">
                <Input inputMode="decimal" required value={free.sensor_height_mm} onChange={setF("sensor_height_mm")} />
              </Field>
              <Field label="Pixel (µm)">
                <Input inputMode="decimal" required value={free.pixel_size_um} onChange={setF("pixel_size_um")} />
              </Field>
              <Field label="Focal (mm)">
                <Input inputMode="decimal" required value={free.focal_mm} onChange={setF("focal_mm")} />
              </Field>
              <Field label="Abertura (f/)">
                <Input inputMode="decimal" required value={free.f_number} onChange={setF("f_number")} />
              </Field>
            </div>
          )}
          <Field
            label="Declinação do alvo (°)"
            hint="0° = equador celeste (pior caso). Ex.: Órion ≈ 0°, centro da Via Láctea ≈ −29°."
            help={{ text: "O que é declinação", guide: "core/calculadora-de-exposicao" }}
          >
            <Input inputMode="decimal" value={declination} onChange={(e) => setDeclination(e.target.value)} />
          </Field>
          <label className="flex items-center gap-2 text-sm text-ink-muted">
            <input type="checkbox" checked={tracking} onChange={(e) => setTracking(e.target.checked)} className="accent-[var(--accent)]" />
            Montagem acompanha o céu (rastreador/equatorial)
          </label>
          <Button type="submit" icon={Calculator} loading={loading} className="w-full">
            Calcular
          </Button>
        </form>
      </Card>
      <div className="space-y-4 lg:col-span-3">
        {error && <Banner tone="danger">{error}</Banner>}
        {report ? (
          <>
            <div className="grid gap-3 sm:grid-cols-3">
              <KpiCard icon={Timer} label="Recomendado" value={`${formatNumber(report.recommended_s)} s`} hint="NPF simplificada" tone="success" />
              <KpiCard icon={Star} label="NPF completa" value={`${formatNumber(report.npf_full_s)} s`} hint="estrelas perfeitamente pontuais" tone="info" />
              <KpiCard icon={Timer} label="Regra dos 500" value={`${formatNumber(report.rule_500_s)} s`} hint="mais permissiva" tone="warning" />
            </div>
            <Card className="grid gap-3 text-sm sm:grid-cols-2">
              <p className="text-ink-muted">
                Fator de corte: <span className="text-ink">{formatNumber(report.crop_factor, 2)}×</span> (focal equivalente {formatNumber(report.equivalent_focal_mm)} mm)
              </p>
              <p className="text-ink-muted">
                Campo de visão: <span className="text-ink">{formatNumber(report.fov_w_deg, 2)}° × {formatNumber(report.fov_h_deg, 2)}°</span>
              </p>
              <p className="text-ink-muted">
                Escala: <span className="text-ink">{formatNumber(report.pixel_scale_arcsec, 2)}″ por pixel</span>
              </p>
            </Card>
            <ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted">
              {report.notes.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
          </>
        ) : (
          <Card className="text-sm text-ink-muted">Escolha um kit (ou valores livres) e clique em Calcular para ver o tempo máximo de exposição sem riscar as estrelas.</Card>
        )}
      </div>
    </div>
  );
}
