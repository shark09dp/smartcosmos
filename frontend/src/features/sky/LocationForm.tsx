"use client";

/**
 * Cadastro de local: busca de cidade (base local do GeoNames; o texto digitado não sai do servidor), "usar minha
 * localização" (GPS do navegador) ou coordenadas à mão. O fuso vem da cidade escolhida ou da mais próxima.
 */
import { useEffect, useState } from "react";
import { LocateFixed, Search } from "lucide-react";
import { Banner, Button, Field, Input, SlideOverDrawer, Textarea, useToast } from "@/src/components/ui";
import { ApiError, api, json } from "@/src/services/http";
import type { GeoPlace, SkyLocation } from "@/src/services/types";
import { BORTLE_HINT } from "./labels";

type Values = { name: string; latitude: string; longitude: string; elevation_m: string; timezone: string; bortle: string; notes: string; is_default: boolean; geoname_id: number | null };

const empty = (): Values => ({
  name: "", latitude: "", longitude: "", elevation_m: "0",
  timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "America/Sao_Paulo",
  bortle: "", notes: "", is_default: false, geoname_id: null,
});

const num = (s: string) => Number(s.replace(",", "."));

export function LocationForm({ open, onClose, editing, onSaved }: { open: boolean; onClose: () => void; editing: SkyLocation | null; onSaved: (l: SkyLocation) => void }) {
  const toast = useToast();
  const [v, setV] = useState<Values>(() =>
    editing
      ? { name: editing.name, latitude: String(editing.latitude), longitude: String(editing.longitude), elevation_m: String(editing.elevation_m),
          timezone: editing.timezone, bortle: editing.bortle ? String(editing.bortle) : "", notes: editing.notes ?? "", is_default: editing.is_default, geoname_id: editing.geoname_id }
      : empty(),
  );
  const [q, setQ] = useState("");
  const [results, setResults] = useState<GeoPlace[]>([]);
  const [searching, setSearching] = useState(false);
  const [gps, setGps] = useState(false);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (q.trim().length < 2) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- limpa a lista ao apagar a busca
      setResults([]);
      return;
    }
    const id = setTimeout(async () => {
      setSearching(true);
      try {
        setResults(await api<GeoPlace[]>(`/geo/search?q=${encodeURIComponent(q.trim())}`));
      } catch {
        setResults([]);
      } finally {
        setSearching(false);
      }
    }, 250);
    return () => clearTimeout(id);
  }, [q]);

  const pick = (p: GeoPlace) => {
    setV((x) => ({ ...x, name: x.name || p.name, latitude: p.latitude.toFixed(4), longitude: p.longitude.toFixed(4),
      elevation_m: String(p.elevation_m ?? 0), timezone: p.timezone, geoname_id: p.geoname_id }));
    setResults([]);
    setQ("");
  };

  const useGps = () => {
    if (!navigator.geolocation) return setError("Este navegador não informa a localização.");
    setGps(true);
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const lat = pos.coords.latitude;
        const lon = pos.coords.longitude;
        let tz = v.timezone;
        try {
          const near = await api<GeoPlace | null>(`/geo/nearest?lat=${lat}&lon=${lon}`);
          if (near) tz = near.timezone;
        } catch {
          /* mantém o fuso do navegador */
        }
        setV((x) => ({ ...x, latitude: lat.toFixed(4), longitude: lon.toFixed(4), timezone: tz,
          elevation_m: pos.coords.altitude ? String(Math.round(pos.coords.altitude)) : x.elevation_m, geoname_id: null }));
        setGps(false);
      },
      () => {
        setGps(false);
        setError("Não foi possível obter a localização (permissão negada ou sem sinal). Busque a cidade ou digite as coordenadas.");
      },
      { enableHighAccuracy: true, timeout: 15000 },
    );
  };

  const set = (k: keyof Values) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setV((x) => ({ ...x, [k]: e.target.value }));

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSaving(true);
    const body = {
      name: v.name.trim(), latitude: num(v.latitude), longitude: num(v.longitude), elevation_m: Math.round(num(v.elevation_m || "0")),
      timezone: v.timezone.trim(), bortle: v.bortle ? Number(v.bortle) : null, notes: v.notes.trim() || null,
      is_default: v.is_default, geoname_id: v.geoname_id,
    };
    try {
      const saved = await api<SkyLocation>(editing ? `/locations/${editing.id}` : "/locations", { method: editing ? "PUT" : "POST", body: json(body) });
      toast.success(editing ? "Local atualizado." : "Local cadastrado.");
      onSaved(saved);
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
      title={editing ? "Editar local" : "Novo local"}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancelar
          </Button>
          <Button type="submit" form="location-form" loading={saving}>
            Salvar
          </Button>
        </>
      }
    >
      <form id="location-form" onSubmit={save} className="space-y-4">
        {error && <Banner tone="danger">{error}</Banner>}
        <div className="space-y-2 rounded-lg border border-line p-3">
          <Field label="Buscar cidade" hint="Preenche coordenadas, altitude e fuso. Depois ajuste as coordenadas para o ponto exato, se quiser.">
            <div className="relative">
              <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-ink-faint" aria-hidden />
              <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ex.: Campos do Jordão" className="pl-9" autoComplete="off" />
            </div>
          </Field>
          {searching && <p className="text-xs text-ink-faint">Buscando…</p>}
          {results.length > 0 && (
            <ul className="divide-y divide-line rounded-lg border border-line" role="listbox" aria-label="Cidades encontradas">
              {results.map((p) => (
                <li key={p.geoname_id}>
                  <button type="button" onClick={() => pick(p)} className="w-full px-3 py-2 text-left text-sm hover:bg-surface-muted">
                    <span className="font-medium text-ink">{p.name}</span>
                    <span className="text-ink-muted">
                      {p.admin1 ? `, ${p.admin1}` : ""} · {p.country_code}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          {q.trim().length >= 2 && !searching && results.length === 0 && (
            <p className="text-xs text-ink-faint">Nenhuma cidade encontrada. Se a lista de cidades ainda não foi carregada, use o GPS ou digite as coordenadas.</p>
          )}
          <Button type="button" variant="secondary" size="sm" icon={LocateFixed} onClick={useGps} loading={gps}>
            Usar minha localização
          </Button>
        </div>

        <Field label="Nome do local">
          <Input value={v.name} onChange={set("name")} required maxLength={120} placeholder="Ex.: Sítio do tio, Mirante da serra" />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Latitude" hint="Sul é negativo (ex.: -23,55)">
            <Input value={v.latitude} onChange={set("latitude")} required inputMode="decimal" />
          </Field>
          <Field label="Longitude" hint="Oeste é negativo (ex.: -46,63)">
            <Input value={v.longitude} onChange={set("longitude")} required inputMode="decimal" />
          </Field>
          <Field label="Altitude (m)">
            <Input value={v.elevation_m} onChange={set("elevation_m")} inputMode="numeric" />
          </Field>
          <Field label="Fuso horário" hint="Formato America/Sao_Paulo">
            <Input value={v.timezone} onChange={set("timezone")} required />
          </Field>
        </div>
        <Field label="Céu (escala de Bortle, opcional)" hint={BORTLE_HINT}>
          <Input value={v.bortle} onChange={set("bortle")} inputMode="numeric" placeholder="1 a 9" />
        </Field>
        <Field label="Observações" hint="Acesso, horizonte livre, onde estacionar…">
          <Textarea value={v.notes} onChange={set("notes")} rows={3} maxLength={1000} />
        </Field>
        <label className="flex items-center gap-2 text-sm text-ink">
          <input type="checkbox" checked={v.is_default} onChange={(e) => setV((x) => ({ ...x, is_default: e.target.checked }))} className="accent-[var(--accent)]" />
          Local padrão (aparece primeiro no planejador e no início)
        </label>
      </form>
    </SlideOverDrawer>
  );
}
