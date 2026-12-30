"use client";

/**
 * Modo criativo: cartões, pôster e papel de parede com a foto REAL, e a limpeza de fios e postes na paisagem.
 * Separado do tratamento: o astro nunca é redesenhado pela IA e toda peça com IA sai marcada.
 */
import { useEffect, useState } from "react";
import { Brush, Eraser, Palette, Trash2 } from "lucide-react";
import { Banner, Button, Card, Checkbox, EmptyState, Field, Input, Photo, Select, StatusBadge, Tabs, cn, useToast } from "@/src/components/ui";
import { ApiError, api, fileUrl, json } from "@/src/services/http";
import type { CreativeOptions, Job } from "@/src/services/types";
import { formatDateTime } from "@/src/utils/format";
import { JobCard } from "./JobCard";
import { JOB_KIND, isActive } from "./labels";
import { type Region, RegionPicker } from "./RegionPicker";

const MAX_AREA = 0.35;

export function CreativeTab({ jobs, refresh }: { jobs: Job[]; refresh: () => void }) {
  const toast = useToast();
  const treated = jobs.filter((j) => (j.kind === "process" || j.kind === "process_preview") && j.status === "done" && j.urls.after);
  const [sourceId, setSourceId] = useState("");
  const [options, setOptions] = useState<CreativeOptions | null>(null);
  const [failed, setFailed] = useState(false);
  const [kind, setKind] = useState<"card" | "cleanup">("card");
  const [card, setCard] = useState({ format: "portrait", style: "deep_blue", background: "template" as "template" | "ai", title: "", subtitle: "", mood: "" });
  const [regions, setRegions] = useState<Region[]>([]);
  const [targets, setTargets] = useState<string[]>(["wires"]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<CreativeOptions>("/creative/options")
      .then(setOptions)
      .catch(() => setFailed(true));
  }, []);

  const source = treated.find((j) => j.id === sourceId) ?? treated.find((j) => j.kind === "process") ?? treated[0];
  const pieces = jobs.filter((j) => j.kind === "creative");

  if (!source) {
    return <EmptyState icon={Palette} title="Trate uma foto primeiro" text="O modo criativo parte de um tratamento pronto. Gere uma prévia ou a versão final na aba Tratar." help="processar/modo-criativo" />;
  }
  if (failed) return <Banner tone="danger">Não foi possível carregar as opções do modo criativo. Recarregue a página.</Banner>;

  const area = regions.reduce((a, r) => a + r.w * r.h, 0);
  const aiOff = options ? !options.ai_images : true;
  const wantsAi = kind === "cleanup" || card.background === "ai";
  const running = pieces.some((j) => j.source_job_id === source.id && isActive(j.status));
  const ready = kind === "card" || (regions.length > 0 && targets.length > 0 && area <= MAX_AREA);

  const create = async () => {
    setBusy(true);
    try {
      const body = kind === "card" ? { kind, ...card } : { kind, regions, targets };
      await api(`/jobs/${source.id}/creative`, { method: "POST", body: json(body) });
      toast.success("Peça na fila. Ela aparece abaixo quando terminar.");
      refresh();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível criar a peça.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <Card className="space-y-4">
        <p className="text-sm text-ink-muted">
          Peças para compartilhar e imprimir. Não são resultado científico e não mudam o seu tratamento. A Lua, os planetas e as estrelas são sempre os da sua foto.
        </p>
        {treated.length > 1 && (
          <Field label="Foto de origem" className="max-w-sm">
            <Select
              value={source.id}
              onChange={(e) => {
                setSourceId(e.target.value);
                setRegions([]);
              }}
            >
              {treated.map((j) => (
                <option key={j.id} value={j.id}>
                  {JOB_KIND[j.kind]} · {formatDateTime(j.created_at)}
                </option>
              ))}
            </Select>
          </Field>
        )}
        <Tabs
          ariaLabel="Tipo de peça"
          value={kind}
          onChange={(v) => setKind(v as typeof kind)}
          tabs={[{ id: "card", label: "Cartão ou pôster" }, { id: "cleanup", label: "Limpar a paisagem" }]}
        />
        {kind === "card" ? (
          <div className="grid gap-4 md:grid-cols-[14rem_1fr]">
            <Photo src={fileUrl(source.urls.after)} alt="Foto de origem" fit="contain" className="max-h-64 w-full rounded-lg" />
            <div className="grid content-start gap-4 sm:grid-cols-2">
              <Field label="Formato">
                <Select value={card.format} onChange={(e) => setCard({ ...card, format: e.target.value })}>
                  {options?.formats.map((f) => (
                    <option key={f.key} value={f.key}>
                      {f.label} · {f.size[0]} × {f.size[1]} px
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Estilo do fundo">
                <Select value={card.style} onChange={(e) => setCard({ ...card, style: e.target.value })}>
                  {options?.styles.map((s) => (
                    <option key={s.key} value={s.key}>
                      {s.label}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Título (opcional)">
                <Input value={card.title} maxLength={60} placeholder="Lua cheia" onChange={(e) => setCard({ ...card, title: e.target.value })} />
              </Field>
              <Field label="Legenda (opcional)">
                <Input value={card.subtitle} maxLength={140} placeholder="Data, lugar ou equipamento" onChange={(e) => setCard({ ...card, subtitle: e.target.value })} />
              </Field>
              <Field label="Fundo" hint={aiOff ? (options?.ai_images_reason ?? undefined) : "Com IA, só o fundo é gerado. Cada imagem é cobrada na sua chave."}>
                <Select value={card.background} onChange={(e) => setCard({ ...card, background: e.target.value as "template" | "ai" })}>
                  <option value="template">Degradê do SmartCosmos (sem IA, sem custo)</option>
                  <option value="ai" disabled={aiOff}>
                    Arte gerada por IA
                  </option>
                </Select>
              </Field>
              {card.background === "ai" && (
                <Field label="Clima do fundo (opcional)">
                  <Input value={card.mood} maxLength={200} placeholder="Calmo, textura de papel" onChange={(e) => setCard({ ...card, mood: e.target.value })} />
                </Field>
              )}
            </div>
          </div>
        ) : aiOff ? (
          <Banner tone="info" title="A limpeza precisa de um modelo de imagem">
            {options?.ai_images_reason ?? "Carregando…"} Depois do upgrade da chave, clique em Configuração recomendada em Admin › Provedores de IA.
          </Banner>
        ) : (
          <div className="space-y-3">
            <p className="text-sm text-ink-muted">
              Arraste sobre a foto para marcar o que sai, só na paisagem. Tudo fora das marcas continua igual ao original. A foto é enviada ao provedor de IA e cada imagem é cobrada na sua chave.
            </p>
            <RegionPicker src={fileUrl(source.urls.after) ?? ""} regions={regions} onChange={setRegions} />
            <div className="flex flex-wrap items-center gap-3 text-sm">
              <span className={cn(area > MAX_AREA ? "text-danger" : "text-ink-muted")}>
                {regions.length} área(s), {Math.round(area * 100)}% da foto (até 35%)
              </span>
              {regions.length > 0 && (
                <Button size="sm" variant="ghost" icon={Trash2} onClick={() => setRegions([])}>
                  Limpar marcas
                </Button>
              )}
            </div>
            <div className="flex flex-wrap gap-4">
              {options?.targets.map((t) => (
                <Checkbox key={t.key} checked={targets.includes(t.key)} onChange={(on) => setTargets((cur) => (on ? [...cur, t.key] : cur.filter((x) => x !== t.key)))} label={t.label} />
              ))}
            </div>
          </div>
        )}
        <Button icon={kind === "card" ? Brush : Eraser} onClick={create} loading={busy} disabled={!options || !ready || running || (wantsAi && aiOff)}>
          {running ? "Criando…" : kind === "card" ? "Criar peça" : "Limpar as áreas marcadas"}
        </Button>
      </Card>

      {pieces.length === 0 && <Banner tone="info">Ainda não há peças nesta sessão.</Banner>}
      <div className="grid items-start gap-4 lg:grid-cols-2">
        {pieces.map((j) => (
          <JobCard key={j.id} job={j} onChanged={refresh}>
            {j.status === "done" && (
              <div className="space-y-2">
                <Photo src={fileUrl(j.urls.view)} alt="Peça criativa" fit="contain" className="max-h-[32rem] w-full rounded-lg" />
                <StatusBadge tone="accent">
                  {!j.result.ai_generated
                    ? "Montagem sem IA"
                    : `${j.params.kind === "cleanup" ? "Áreas marcadas editadas por IA" : "Fundo gerado por IA"}${j.result.model ? ` · ${j.result.model}` : ""}`}
                </StatusBadge>
              </div>
            )}
          </JobCard>
        ))}
      </div>
    </div>
  );
}
