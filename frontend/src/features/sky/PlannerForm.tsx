"use client";

/** Escolhas do planejador: data, local, kit e alvo. "Sugerir alvos" ordena o catálogo pelas horas úteis da noite. */
import { useState } from "react";
import { Crosshair, Wand2 } from "lucide-react";
import { Button, Card, Field, Input, Select, SlideOverDrawer, SkeletonCard, StatusBadge } from "@/src/components/ui";
import { ApiError, api } from "@/src/services/http";
import type { Rig, SkyLocation, Target, TargetRank } from "@/src/services/types";
import { hours, localTime } from "@/src/utils/format";
import { CustomTargetsDrawer } from "./CustomTargets";
import { DIFFICULTY } from "./labels";

export interface PlannerChoice {
  date: string;
  locationId: string;
  rigId: string;
  targetKey: string;
}

const GROUPS: { label: string; kinds: string[] }[] = [
  { label: "Via Láctea e regiões amplas", kinds: ["milky_way", "region", "dark_nebula"] },
  { label: "Nebulosas", kinds: ["nebula", "planetary"] },
  { label: "Galáxias", kinds: ["galaxy"] },
  { label: "Aglomerados", kinds: ["cluster", "globular"] },
  { label: "Lua e planetas", kinds: ["moon", "planet"] },
];

export function PlannerForm({
  value, onChange, locations, rigs, targets, onSubmit, loading, onTargetsChanged,
}: {
  value: PlannerChoice;
  onChange: (v: PlannerChoice) => void;
  locations: SkyLocation[];
  rigs: Rig[];
  targets: Target[];
  onSubmit: () => void;
  loading: boolean;
  onTargetsChanged: (selectKey?: string) => void;
}) {
  const [customOpen, setCustomOpen] = useState(false);
  const [suggest, setSuggest] = useState<{ loading: boolean; items: TargetRank[] | null; error: string } | null>(null);
  const set = (k: keyof PlannerChoice) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => onChange({ ...value, [k]: e.target.value });

  const openSuggest = async () => {
    setSuggest({ loading: true, items: null, error: "" });
    try {
      const items = await api<TargetRank[]>(`/planner/targets?location_id=${value.locationId}&date=${value.date}`);
      setSuggest({ loading: false, items, error: "" });
    } catch (err) {
      setSuggest({ loading: false, items: null, error: err instanceof ApiError ? err.message : "Não foi possível sugerir alvos." });
    }
  };

  return (
    <Card>
      <form
        className="grid gap-4 md:grid-cols-2 lg:grid-cols-5 lg:items-end"
        onSubmit={(e) => {
          e.preventDefault();
          onSubmit();
        }}
      >
        <Field label="Noite de">
          <Input type="date" value={value.date} onChange={set("date")} required min="1901-01-01" max="2052-12-31" />
        </Field>
        <Field label="Local">
          <Select value={value.locationId} onChange={set("locationId")} required>
            {locations.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Kit (opcional)">
          <Select value={value.rigId} onChange={set("rigId")}>
            <option value="">Sem kit</option>
            {rigs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Alvo (opcional)">
          <div className="flex gap-1">
            <Select value={value.targetKey} onChange={set("targetKey")} className="min-w-0 flex-1">
              <option value="">Só a noite (Lua e Via Láctea)</option>
              {targets.some((t) => t.custom) && (
                <optgroup label="Meus alvos">
                  {targets
                    .filter((t) => t.custom)
                    .map((t) => (
                      <option key={t.key} value={t.key}>
                        {t.name}
                      </option>
                    ))}
                </optgroup>
              )}
              {GROUPS.map((g) => (
                <optgroup key={g.label} label={g.label}>
                  {targets
                    .filter((t) => !t.custom && g.kinds.includes(t.kind))
                    .map((t) => (
                      <option key={t.key} value={t.key}>
                        {t.name}
                        {t.designation !== t.name ? ` (${t.designation})` : ""}
                      </option>
                    ))}
                </optgroup>
              ))}
            </Select>
            <Button type="button" variant="secondary" icon={Crosshair} onClick={() => setCustomOpen(true)} aria-label="Meus alvos por coordenadas (RA/Dec)" title="Meus alvos por coordenadas (RA/Dec)" />
            <Button type="button" variant="secondary" icon={Wand2} onClick={openSuggest} aria-label="Sugerir alvos para esta noite" title="Sugerir alvos para esta noite" />
          </div>
        </Field>
        <Button type="submit" loading={loading}>
          Calcular a noite
        </Button>
      </form>

      {customOpen && (
        <CustomTargetsDrawer
          targets={targets}
          onClose={() => setCustomOpen(false)}
          onChanged={(key) => {
            onTargetsChanged(key);
            if (key) setCustomOpen(false);
          }}
        />
      )}

      {suggest && (
        <SlideOverDrawer open onClose={() => setSuggest(null)} title="Melhores alvos desta noite" wide>
          <p className="mb-3 text-sm text-ink-muted">Ordem: horas acima de 30° com céu escuro e sem Lua. Escolha um para ver o plano completo.</p>
          {suggest.loading ? (
            <SkeletonCard lines={6} />
          ) : suggest.error ? (
            <p className="text-sm text-danger">{suggest.error}</p>
          ) : (
            <ul className="divide-y divide-line rounded-lg border border-line">
              {(suggest.items ?? []).map((t) => (
                <li key={t.key}>
                  <button
                    type="button"
                    className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left hover:bg-surface-muted"
                    onClick={() => {
                      onChange({ ...value, targetKey: t.key });
                      setSuggest(null);
                    }}
                  >
                    <span>
                      <span className="block font-medium text-ink">{t.name}</span>
                      <span className="text-xs text-ink-faint">
                        {DIFFICULTY[t.difficulty]} · máx. {t.max_alt_dark === null ? "—" : `${Math.round(t.max_alt_dark)}°`} às {localTime(t.best_time)}
                      </span>
                    </span>
                    <StatusBadge tone={t.hours_moonless >= 2 ? "success" : t.hours_dark >= 1 ? "warning" : "neutral"}>
                      {t.hours_moonless > 0 ? `${hours(t.hours_moonless)} sem Lua` : t.hours_dark > 0 ? `${hours(t.hours_dark)} com Lua` : "não sobe"}
                    </StatusBadge>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </SlideOverDrawer>
      )}
    </Card>
  );
}
