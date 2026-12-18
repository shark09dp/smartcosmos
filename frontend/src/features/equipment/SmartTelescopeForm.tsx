"use client";

/** Smart telescope: escolhido no catálogo, vira câmera + telescópio + montagem e um kit com os três (POST /smart-telescopes). */
import { useEffect, useMemo, useState } from "react";
import { Banner, Button, Field, Input, Select, SlideOverDrawer, useToast } from "@/src/components/ui";
import { ApiError, api, json } from "@/src/services/http";
import type { CatalogItem } from "@/src/services/types";

function summary(c: CatalogItem): string {
  const t = c.specs.telescope as { aperture_mm: number; focal_mm: number };
  const cam = c.specs.camera as { resolution_x: number; resolution_y: number; pixel_size_um: number };
  const n = (v: number) => v.toLocaleString("pt-BR", { maximumFractionDigits: 2 });
  return `${n(t.aperture_mm)} mm · focal ${n(t.focal_mm)} mm · f/${n(t.focal_mm / t.aperture_mm)} · ${cam.resolution_x}×${cam.resolution_y} px · pixel ${n(cam.pixel_size_um)} µm`;
}

export function SmartTelescopeForm({ open, onClose, onSaved }: { open: boolean; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [items, setItems] = useState<CatalogItem[] | null>(null);
  const [loadError, setLoadError] = useState("");
  const [id, setId] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open || items) return;
    api<CatalogItem[]>("/equipment-catalog?kind=smart_telescope")
      .then(setItems)
      .catch((err) => setLoadError(err instanceof ApiError ? err.message : "Não foi possível carregar o catálogo."));
  }, [open, items]);

  const brands = useMemo(() => Array.from(new Set((items ?? []).map((c) => c.brand))), [items]);
  const chosen = items?.find((c) => c.id === id) ?? null;

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chosen) return;
    setSaving(true);
    setError("");
    try {
      await api("/smart-telescopes", { method: "POST", body: json({ catalog_id: chosen.id, name: name.trim() || null }) });
      toast.success("Smart telescope cadastrado: câmera, ótica, montagem e kit.");
      onSaved();
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <SlideOverDrawer
      open={open}
      onClose={onClose}
      title="Adicionar smart telescope"
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancelar
          </Button>
          <Button type="submit" form="smart-form" loading={saving} disabled={!chosen}>
            Adicionar
          </Button>
        </>
      }
    >
      <form id="smart-form" onSubmit={save} className="space-y-4">
        {(error || loadError) && <Banner tone="danger">{error || loadError}</Banner>}
        <p className="text-sm text-ink-muted">
          Um smart telescope junta câmera, telescópio e montagem num só aparelho. Ao adicionar, os três entram nos seus equipamentos e já formam um kit pronto para a
          calculadora e o planejador.
        </p>
        <Field label="Modelo">
          <Select required value={id} onChange={(e) => setId(e.target.value)} disabled={!items}>
            <option value="">{items ? "Escolha…" : "Carregando…"}</option>
            {brands.map((b) => (
              <optgroup key={b} label={b}>
                {(items ?? [])
                  .filter((c) => c.brand === b)
                  .map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.model}
                      {c.year ? ` (${c.year})` : ""}
                    </option>
                  ))}
              </optgroup>
            ))}
          </Select>
        </Field>
        {chosen && (
          <Banner tone="info" title={`${chosen.brand} ${chosen.model}`}>
            {summary(chosen)}
            {chosen.notes ? `. ${chosen.notes}` : ""}
          </Banner>
        )}
        <Field label="Nome do kit" hint="Opcional. Vazio = marca e modelo.">
          <Input maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
      </form>
    </SlideOverDrawer>
  );
}
