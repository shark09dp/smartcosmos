"use client";

/** Locais de observação: onde você fotografa. O planejador e o calendário calculam a noite para estes pontos. */
import { useState } from "react";
import { MapPin, Pencil, Plus, Star, Trash2 } from "lucide-react";
import { Banner, Button, Card, EmptyState, ErrorState, PageHeader, SkeletonCard, StatusBadge, useConfirm, useToast } from "@/src/components/ui";
import { LocationForm } from "@/src/features/sky/LocationForm";
import { useLoad } from "@/src/hooks/useLoad";
import { ApiError, api } from "@/src/services/http";
import type { SkyLocation } from "@/src/services/types";
import { formatNumber } from "@/src/utils/format";

export default function LocaisPage() {
  const toast = useToast();
  const confirm = useConfirm();
  const [form, setForm] = useState<{ editing: SkyLocation | null } | null>(null);
  const { data, error, loading, reload } = useLoad(async () => {
    const [locations, geo] = await Promise.all([api<SkyLocation[]>("/locations"), api<{ places: number }>("/geo/status")]);
    return { locations, places: geo.places };
  });

  const remove = async (l: SkyLocation) => {
    const ok = await confirm({ title: `Apagar "${l.name}"?`, text: "Sessões já planejadas aqui continuam com a ficha salva, mas não poderão ser recalculadas.", confirmLabel: "Apagar", danger: true });
    if (!ok) return;
    try {
      await api(`/locations/${l.id}`, { method: "DELETE" });
      toast.success("Local apagado.");
      reload();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível apagar.");
    }
  };

  return (
    <>
      <PageHeader
        title="Locais"
        subtitle="Onde você fotografa. Os horários da noite, a Lua e a altura dos alvos são calculados para cada local."
        actions={<Button icon={Plus} onClick={() => setForm({ editing: null })}>Novo local</Button>}
      />
      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : loading || !data ? (
        <SkeletonCard lines={3} />
      ) : (
        <div className="space-y-4">
          {data.places === 0 && (
            <Banner tone="info" title="Lista de cidades ainda carregando">
              A busca por nome de cidade fica disponível em alguns minutos, depois que o sistema baixa a lista do GeoNames. Até lá, use
              &quot;Usar minha localização&quot; ou digite as coordenadas.
            </Banner>
          )}
          {data.locations.length === 0 ? (
            <EmptyState
              icon={MapPin}
              title="Nenhum local cadastrado"
              text="Cadastre sua casa ou o lugar escuro aonde você costuma ir. Dica: quanto mais longe das luzes da cidade, melhor."
              action={<Button icon={Plus} onClick={() => setForm({ editing: null })}>Cadastrar primeiro local</Button>}
              help="ceu/locais-de-observacao"
            />
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {data.locations.map((l) => (
                <Card key={l.id} className="flex items-start justify-between gap-3">
                  <div className="min-w-0 space-y-1">
                    <p className="flex items-center gap-2 font-medium text-ink">
                      {l.name}
                      {l.is_default && (
                        <StatusBadge tone="accent">
                          <Star className="mr-1 inline h-3 w-3" aria-hidden />
                          Padrão
                        </StatusBadge>
                      )}
                    </p>
                    <p className="text-sm text-ink-muted tabular-nums">
                      {formatNumber(l.latitude, 4)}, {formatNumber(l.longitude, 4)} · {l.elevation_m} m · {l.timezone}
                    </p>
                    {l.bortle && <p className="text-xs text-ink-faint">Bortle {l.bortle}</p>}
                    {l.notes && <p className="text-xs text-ink-faint">{l.notes}</p>}
                  </div>
                  <div className="flex shrink-0 gap-1">
                    <Button variant="ghost" size="sm" icon={Pencil} aria-label={`Editar ${l.name}`} onClick={() => setForm({ editing: l })} />
                    <Button variant="ghost" size="sm" icon={Trash2} aria-label={`Apagar ${l.name}`} onClick={() => remove(l)} />
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}
      {form && <LocationForm key={form.editing?.id ?? "novo"} open onClose={() => setForm(null)} editing={form.editing} onSaved={() => reload()} />}
    </>
  );
}
