"use client";

/** Processar: sessões com o que já foi enviado e empilhado. "Nova sessão" cria uma só para processar (sem planejar). */
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Images, Plus } from "lucide-react";
import {
  Button, EmptyState, ErrorState, Field, Input, Modal, PageHeader, Photo, Select, SkeletonCard, StatusBadge, useToast,
} from "@/src/components/ui";
import { STATUS } from "@/src/features/sky/labels";
import { useLoad } from "@/src/hooks/useLoad";
import { ApiError, api, fileUrl, json } from "@/src/services/http";
import type { ImagingSession, ProcessingSession, Rig } from "@/src/services/types";
import { formatBytes, formatNightDate, todayYmd } from "@/src/utils/format";

export default function ProcessarPage() {
  const router = useRouter();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ title: "", date: todayYmd(), rigId: "" });
  const [saving, setSaving] = useState(false);
  const { data, error, loading, reload } = useLoad(async () => {
    const [sessions, rigs] = await Promise.all([api<ProcessingSession[]>("/processing/sessions"), api<Rig[]>("/rigs")]);
    return { sessions, rigs };
  });

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const s = await api<ImagingSession>("/sessions", {
        method: "POST",
        body: json({ title: form.title.trim(), night_date: form.date, rig_id: form.rigId || null }),
      });
      toast.success("Sessão criada. Agora envie os arquivos.");
      router.push(`/processar/${s.id}`);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível criar a sessão.");
    } finally {
      setSaving(false);
    }
  };

  const newButton = (
    <Button icon={Plus} onClick={() => setOpen(true)}>
      Nova sessão
    </Button>
  );

  return (
    <>
      <PageHeader title="Processar" subtitle="Envie as fotos de uma noite, veja o diagnóstico de cada frame, empilhe e trate. Sessões do planejador aparecem aqui também." actions={newButton} />
      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : loading || !data ? (
        <SkeletonCard lines={4} />
      ) : data.sessions.length === 0 ? (
        <EmptyState
          icon={Images}
          title="Nenhuma sessão ainda"
          text="Crie uma sessão para a noite que você fotografou (ou planeje uma no Planejador) e envie os arquivos."
          action={newButton}
          help="processar/enviar-e-diagnosticar-frames"
        />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {data.sessions.map((s) => {
            const total = s.counts.light + s.counts.dark + s.counts.flat + s.counts.bias;
            return (
              <Link key={s.id} href={`/processar/${s.id}`} className="block overflow-hidden rounded-xl border border-line bg-surface hover:border-accent">
                <Photo src={fileUrl(s.stack_thumb_url)} alt={`Empilhamento de ${s.title}`} className="aspect-[3/1] w-full" />
                <div className="p-4">
                  <div className="flex items-start justify-between gap-2">
                    <p className="font-medium text-ink">{s.title}</p>
                    <StatusBadge tone={STATUS[s.status].tone}>{STATUS[s.status].label}</StatusBadge>
                  </div>
                  <p className="mt-1 text-sm text-ink-muted">
                    {formatNightDate(s.night_date)}
                    {s.rig_name ? ` · ${s.rig_name}` : ""}
                  </p>
                  <p className="mt-2 text-xs text-ink-faint">
                    {total
                      ? `${s.counts.light} lights · ${s.counts.dark} darks · ${s.counts.flat} flats · ${s.counts.bias} bias · ${formatBytes(s.size_bytes)}`
                      : "Nenhum arquivo enviado"}
                  </p>
                </div>
              </Link>
            );
          })}
        </div>
      )}

      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title="Nova sessão para processar"
        footer={
          <>
            <Button variant="ghost" onClick={() => setOpen(false)}>
              Cancelar
            </Button>
            <Button type="submit" form="nova-sessao" loading={saving} disabled={!form.title.trim()}>
              Criar
            </Button>
          </>
        }
      >
        <form id="nova-sessao" onSubmit={create} className="space-y-3">
          <Field label="Nome" hint="Ex.: Órion no sítio, Via Láctea de agosto">
            <Input value={form.title} maxLength={160} onChange={(e) => setForm({ ...form, title: e.target.value })} autoFocus />
          </Field>
          <Field label="Noite das fotos">
            <Input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
          </Field>
          <Field label="Kit usado" hint="Opcional, mas o diagnóstico fica melhor: ele sabe a focal e se a montagem acompanha o céu.">
            <Select value={form.rigId} onChange={(e) => setForm({ ...form, rigId: e.target.value })}>
              <option value="">Sem kit</option>
              {data?.rigs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </Select>
          </Field>
        </form>
      </Modal>
    </>
  );
}
