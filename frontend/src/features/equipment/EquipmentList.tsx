"use client";

import { Pencil, Plus, Trash2 } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Button, Card, EmptyState, StatusBadge, useConfirm, useToast } from "@/src/components/ui";
import { ApiError, api } from "@/src/services/http";
import type { Equipment } from "@/src/services/types";
import { KIND_LABEL, specSummary } from "./specs";

export function EquipmentList({
  items,
  icon,
  emptyTitle,
  emptyText,
  onNew,
  onEdit,
  onChanged,
}: {
  items: Equipment[];
  icon: LucideIcon;
  emptyTitle: string;
  emptyText: string;
  onNew: () => void;
  onEdit: (e: Equipment) => void;
  onChanged: () => void;
}) {
  const confirm = useConfirm();
  const toast = useToast();

  const remove = async (e: Equipment) => {
    if (!(await confirm({ title: "Excluir equipamento", text: `Excluir "${e.name}"? Esta ação não pode ser desfeita.`, confirmLabel: "Excluir", danger: true }))) return;
    try {
      await api(`/equipment/${e.id}`, { method: "DELETE" });
      toast.success("Equipamento excluído.");
      onChanged();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível excluir.");
    }
  };

  if (!items.length) {
    return (
      <EmptyState
        icon={icon}
        title={emptyTitle}
        text={emptyText}
        help="core/equipamentos-e-kits"
        action={
          <Button icon={Plus} onClick={onNew}>
            Novo equipamento
          </Button>
        }
      />
    );
  }
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {items.map((e) => (
        <Card key={e.id} className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="flex items-center gap-2 font-medium text-ink">
              {e.name} <StatusBadge>{KIND_LABEL[e.kind]}</StatusBadge>
            </p>
            <p className="text-sm text-ink-muted">{specSummary(e.kind, e.specs)}</p>
            {e.notes && <p className="mt-1 text-xs text-ink-faint">{e.notes}</p>}
          </div>
          <div className="flex shrink-0 gap-1">
            <Button variant="ghost" size="sm" icon={Pencil} aria-label={`Editar ${e.name}`} onClick={() => onEdit(e)} />
            <Button variant="ghost" size="sm" icon={Trash2} aria-label={`Excluir ${e.name}`} onClick={() => remove(e)} />
          </div>
        </Card>
      ))}
    </div>
  );
}
