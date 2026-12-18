"use client";

/** Kits: câmera + ótica (+ montagem e filtro). São o que a calculadora e o planejador usam. */
import { useState } from "react";
import { Boxes, Calculator, Pencil, Plus, Sparkles, Trash2 } from "lucide-react";
import { Banner, Button, Card, EmptyState, Field, Input, Select, SlideOverDrawer, useConfirm, useToast } from "@/src/components/ui";
import { ApiError, api, json } from "@/src/services/http";
import type { Equipment, Rig } from "@/src/services/types";
import { SmartTelescopeForm } from "./SmartTelescopeForm";
import { KIND_LABEL } from "./specs";

interface Draft {
  name: string;
  camera_id: string;
  optic_id: string;
  mount_id: string;
  filter_id: string;
}

export function RigsTab({ rigs, equipment, onChanged, onCalculate }: { rigs: Rig[]; equipment: Equipment[]; onChanged: () => void; onCalculate: (rigId: string) => void }) {
  const toast = useToast();
  const confirm = useConfirm();
  const [editing, setEditing] = useState<Rig | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [smartOpen, setSmartOpen] = useState(false);

  const byKind = (...kinds: string[]) => equipment.filter((e) => kinds.includes(e.kind));
  const nameOf = (id: string | null) => equipment.find((e) => e.id === id)?.name ?? "—";
  const cameras = byKind("camera");
  const optics = byKind("lens", "telescope");

  const openForm = (rig: Rig | null) => {
    setEditing(rig);
    setError("");
    setDraft(
      rig
        ? { name: rig.name, camera_id: rig.camera_id, optic_id: rig.optic_id, mount_id: rig.mount_id ?? "", filter_id: rig.filter_id ?? "" }
        : { name: "", camera_id: cameras[0]?.id ?? "", optic_id: optics[0]?.id ?? "", mount_id: "", filter_id: "" },
    );
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft) return;
    setSaving(true);
    setError("");
    try {
      const body = json({ ...draft, mount_id: draft.mount_id || null, filter_id: draft.filter_id || null });
      if (editing) await api(`/rigs/${editing.id}`, { method: "PUT", body });
      else await api("/rigs", { method: "POST", body });
      toast.success(editing ? "Kit atualizado." : "Kit criado.");
      setDraft(null);
      onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    } finally {
      setSaving(false);
    }
  };

  const remove = async (rig: Rig) => {
    if (!(await confirm({ title: "Excluir kit", text: `Excluir o kit "${rig.name}"? Os equipamentos continuam cadastrados.`, confirmLabel: "Excluir", danger: true }))) return;
    try {
      await api(`/rigs/${rig.id}`, { method: "DELETE" });
      toast.success("Kit excluído.");
      onChanged();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível excluir.");
    }
  };

  const canCreate = cameras.length > 0 && optics.length > 0;
  const select = (label: string, key: keyof Draft, list: Equipment[], optional = false) => (
    <Field label={label}>
      <Select required={!optional} value={draft?.[key] ?? ""} onChange={(e) => setDraft((d) => (d ? { ...d, [key]: e.target.value } : d))}>
        {optional && <option value="">Nenhum</option>}
        {list.map((e) => (
          <option key={e.id} value={e.id}>
            {e.name} ({KIND_LABEL[e.kind]})
          </option>
        ))}
      </Select>
    </Field>
  );

  return (
    <div className="space-y-4">
      {!canCreate && (
        <Banner tone="info" title="Falta equipamento">
          Para montar um kit, cadastre pelo menos uma câmera e uma lente ou telescópio. Tem um smart telescope? Use “Adicionar smart telescope”: o kit sai pronto.
        </Banner>
      )}
      {rigs.length === 0 ? (
        <EmptyState
          icon={Boxes}
          title="Nenhum kit ainda"
          text="Um kit é a combinação que vai a campo, como “Via Láctea com tripé”. A calculadora e o planejador usam o kit."
          help="core/equipamentos-e-kits"
          action={
            <div className="flex flex-wrap justify-center gap-2">
              <Button icon={Plus} onClick={() => openForm(null)} disabled={!canCreate} data-tour="novo-kit">
                Novo kit
              </Button>
              <Button variant="secondary" icon={Sparkles} onClick={() => setSmartOpen(true)}>
                Adicionar smart telescope
              </Button>
            </div>
          }
        />
      ) : (
        <>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" icon={Sparkles} onClick={() => setSmartOpen(true)}>
              Adicionar smart telescope
            </Button>
            <Button icon={Plus} onClick={() => openForm(null)} disabled={!canCreate} data-tour="novo-kit">
              Novo kit
            </Button>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {rigs.map((r) => (
              <Card key={r.id} className="space-y-2">
                <div className="flex items-start justify-between">
                  <p className="font-medium text-ink">{r.name}</p>
                  <div className="flex gap-1">
                    <Button variant="ghost" size="sm" icon={Calculator} aria-label="Calcular exposição" title="Calcular exposição" onClick={() => onCalculate(r.id)} />
                    <Button variant="ghost" size="sm" icon={Pencil} aria-label={`Editar ${r.name}`} onClick={() => openForm(r)} />
                    <Button variant="ghost" size="sm" icon={Trash2} aria-label={`Excluir ${r.name}`} onClick={() => remove(r)} />
                  </div>
                </div>
                <dl className="grid grid-cols-[auto_1fr] gap-x-3 text-sm">
                  <dt className="text-ink-faint">Câmera</dt>
                  <dd className="text-ink">{nameOf(r.camera_id)}</dd>
                  <dt className="text-ink-faint">Ótica</dt>
                  <dd className="text-ink">{nameOf(r.optic_id)}</dd>
                  <dt className="text-ink-faint">Montagem</dt>
                  <dd className="text-ink">{nameOf(r.mount_id)}</dd>
                  <dt className="text-ink-faint">Filtro</dt>
                  <dd className="text-ink">{nameOf(r.filter_id)}</dd>
                </dl>
              </Card>
            ))}
          </div>
        </>
      )}
      {smartOpen && <SmartTelescopeForm open onClose={() => setSmartOpen(false)} onSaved={onChanged} />}
      <SlideOverDrawer
        open={!!draft}
        onClose={() => setDraft(null)}
        title={editing ? "Editar kit" : "Novo kit"}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDraft(null)}>
              Cancelar
            </Button>
            <Button type="submit" form="rig-form" loading={saving}>
              Salvar
            </Button>
          </>
        }
      >
        <form id="rig-form" onSubmit={save} className="space-y-4">
          {error && <Banner tone="danger">{error}</Banner>}
          <Field label="Nome do kit" hint="Ex.: Via Láctea com tripé.">
            <Input required maxLength={120} value={draft?.name ?? ""} onChange={(e) => setDraft((d) => (d ? { ...d, name: e.target.value } : d))} autoFocus />
          </Field>
          {select("Câmera", "camera_id", cameras)}
          {select("Lente ou telescópio", "optic_id", optics)}
          {select("Montagem", "mount_id", byKind("mount"), true)}
          {select("Filtro", "filter_id", byKind("filter"), true)}
        </form>
      </SlideOverDrawer>
    </div>
  );
}
