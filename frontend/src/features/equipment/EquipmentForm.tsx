"use client";

/** Formulário de equipamento em painel lateral. Câmera: escolha no catálogo preenche sensor, resolução e pixel. */
import { useEffect, useMemo, useState } from "react";
import { Banner, Button, Field, Input, Select, SlideOverDrawer, Textarea, useToast } from "@/src/components/ui";
import { ApiError, api, json } from "@/src/services/http";
import type { CatalogCamera, Equipment, EquipmentKind } from "@/src/services/types";
import { FIELDS, KIND_LABEL } from "./specs";

type Values = Record<string, string | boolean>;

function toValues(specs: Record<string, unknown>): Values {
  const out: Values = {};
  for (const [k, v] of Object.entries(specs)) {
    if (typeof v === "boolean") out[k] = v;
    else if (v !== null && v !== undefined) out[k] = String(v);
  }
  return out;
}

function toSpecs(kind: EquipmentKind, values: Values): Record<string, unknown> {
  const specs: Record<string, unknown> = {};
  for (const f of FIELDS[kind]) {
    const v = values[f.key];
    if (f.type === "checkbox") specs[f.key] = Boolean(v);
    else if (typeof v === "string" && v.trim() !== "") specs[f.key] = f.type === "number" ? Number(v.replace(",", ".")) : v.trim();
  }
  if (kind === "camera" && typeof values.catalog_model === "string" && values.catalog_model) specs.catalog_model = values.catalog_model;
  return specs;
}

export function EquipmentForm({
  open,
  onClose,
  kinds,
  editing,
  onSaved,
}: {
  open: boolean;
  onClose: () => void;
  kinds: EquipmentKind[];
  editing: Equipment | null;
  onSaved: () => void;
}) {
  const toast = useToast();
  const [kind, setKind] = useState<EquipmentKind>(editing?.kind ?? kinds[0]);
  const [name, setName] = useState(editing?.name ?? "");
  const [notes, setNotes] = useState(editing?.notes ?? "");
  const [values, setValues] = useState<Values>(editing ? toValues(editing.specs) : kinds[0] === "telescope" ? { reducer_factor: "1" } : {});
  const [catalog, setCatalog] = useState<CatalogCamera[]>([]);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (kind === "camera" && open && catalog.length === 0) api<CatalogCamera[]>("/camera-catalog").then(setCatalog).catch(() => undefined);
  }, [kind, open, catalog.length]);

  const brands = useMemo(() => Array.from(new Set(catalog.map((c) => c.brand))), [catalog]);

  const pickCatalog = (id: string) => {
    const c = catalog.find((x) => x.id === id);
    if (!c) return;
    setValues((v) => ({
      ...v,
      sensor_width_mm: String(c.sensor_width_mm),
      sensor_height_mm: String(c.sensor_height_mm),
      resolution_x: String(c.resolution_x),
      resolution_y: String(c.resolution_y),
      pixel_size_um: String(c.pixel_size_um),
      catalog_model: c.model,
    }));
    if (!name) setName(`${c.brand} ${c.model}`);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      const body = json({ kind, name, notes: notes || null, specs: toSpecs(kind, values) });
      if (editing) await api(`/equipment/${editing.id}`, { method: "PUT", body });
      else await api("/equipment", { method: "POST", body });
      toast.success(editing ? "Equipamento atualizado." : `${KIND_LABEL[kind]} cadastrada(o).`);
      onSaved();
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    } finally {
      setSaving(false);
    }
  };

  const set = (k: string, v: string | boolean) => setValues((old) => ({ ...old, [k]: v }));

  return (
    <SlideOverDrawer
      open={open}
      onClose={onClose}
      title={editing ? `Editar ${KIND_LABEL[kind].toLowerCase()}` : "Novo equipamento"}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancelar
          </Button>
          <Button type="submit" form="equipment-form" loading={saving}>
            Salvar
          </Button>
        </>
      }
    >
      <form id="equipment-form" onSubmit={save} className="space-y-4">
        {error && <Banner tone="danger">{error}</Banner>}
        {kinds.length > 1 && !editing && (
          <Field label="Tipo">
            <Select
              value={kind}
              onChange={(e) => {
                const k = e.target.value as EquipmentKind;
                setKind(k);
                setValues(k === "telescope" ? { reducer_factor: "1" } : {});
              }}
            >
              {kinds.map((k) => (
                <option key={k} value={k}>
                  {KIND_LABEL[k]}
                </option>
              ))}
            </Select>
          </Field>
        )}
        {kind === "camera" && !editing && catalog.length > 0 && (
          <Field label="Escolher no catálogo" hint="Preenche sensor, resolução e pixel. Você pode ajustar depois.">
            <Select defaultValue="" onChange={(e) => pickCatalog(e.target.value)} data-tour="catalogo-camera">
              <option value="">Minha câmera não está na lista / preencher à mão</option>
              {brands.map((b) => (
                <optgroup key={b} label={b}>
                  {catalog
                    .filter((c) => c.brand === b)
                    .map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.model}
                      </option>
                    ))}
                </optgroup>
              ))}
            </Select>
          </Field>
        )}
        <Field label="Nome" hint="Como você chama este equipamento.">
          <Input required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          {FIELDS[kind].map((f) => {
            if (f.type === "checkbox") {
              return (
                <label key={f.key} className="flex items-start gap-2 text-sm text-ink-muted sm:col-span-2">
                  <input type="checkbox" checked={Boolean(values[f.key])} onChange={(e) => set(f.key, e.target.checked)} className="mt-1 accent-[var(--accent)]" />
                  {f.label}
                </label>
              );
            }
            const value = typeof values[f.key] === "string" ? (values[f.key] as string) : "";
            return (
              <Field
                key={f.key}
                label={f.type === "number" && f.unit ? `${f.label} (${f.unit})` : f.label}
                hint={"hint" in f ? f.hint : undefined}
                help={"help" in f && f.help ? { text: "Como este dado é usado", guide: f.help } : undefined}
              >
                {f.type === "select" ? (
                  <Select required={f.required} value={value} onChange={(e) => set(f.key, e.target.value)}>
                    <option value="">Escolha…</option>
                    {f.options.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </Select>
                ) : (
                  <Input
                    type={f.type === "number" ? "number" : "text"}
                    inputMode={f.type === "number" ? "decimal" : undefined}
                    step={f.type === "number" ? f.step : undefined}
                    required={f.required}
                    value={value}
                    onChange={(e) => set(f.key, e.target.value)}
                  />
                )}
              </Field>
            );
          })}
        </div>
        <Field label="Observações">
          <Textarea rows={3} maxLength={1000} value={notes ?? ""} onChange={(e) => setNotes(e.target.value)} />
        </Field>
      </form>
    </SlideOverDrawer>
  );
}
