"use client";

/**
 * Frames da sessão: envio, grade com miniatura, nota e avisos de cada arquivo, decisão (usar ou descartar) e ações em
 * lote. A sugestão vem do diagnóstico determinístico; a decisão da pessoa sempre vale mais.
 */
import { useMemo, useState } from "react";
import { Check, ImageIcon, RotateCcw, Ruler, Trash2, X } from "lucide-react";
import {
  Banner, Button, Checkbox, EmptyState, Modal, Photo, Select, StatusBadge, Tabs, cn, useConfirm, useToast,
} from "@/src/components/ui";
import { ApiError, api, fileUrl, json } from "@/src/services/http";
import type { Frame, FrameType, ProcessingOptions } from "@/src/services/types";
import { formatBytes, formatDateTime } from "@/src/utils/format";
import { FRAME_STATUS, FRAME_TYPES, FRAME_TYPE_LABEL, SEVERITY_TONE, exposure, seconds } from "./labels";
import { UploadPanel } from "./UploadPanel";

type Filter = "all" | FrameType;

function num(v: number | null | undefined, d = 1) {
  return v == null ? "—" : v.toLocaleString("pt-BR", { maximumFractionDigits: d, minimumFractionDigits: d });
}

function DecisionButtons({ frame, onSet }: { frame: Frame; onSet: (d: "accept" | "reject" | null) => void }) {
  const opt = (value: "accept" | "reject" | null, label: string, Icon: typeof Check) => {
    const active = frame.user_decision === value;
    return (
      <button
        type="button"
        onClick={() => onSet(value)}
        aria-pressed={active}
        title={label}
        className={cn("inline-flex h-7 items-center gap-1 rounded-md border px-2 text-xs", active ? "border-accent bg-accent-soft text-accent-ink" : "border-line text-ink-muted hover:text-ink")}
      >
        <Icon className="h-3.5 w-3.5" aria-hidden />
        {label}
      </button>
    );
  };
  return (
    <div className="flex flex-wrap gap-1">
      {opt("accept", "Usar", Check)}
      {opt("reject", "Descartar", X)}
      {opt(null, "Automático", RotateCcw)}
    </div>
  );
}

export function FramesTab({ sessionId, frames, options, refresh }: { sessionId: string; frames: Frame[]; options: ProcessingOptions; refresh: () => void }) {
  const toast = useToast();
  const confirm = useConfirm();
  const [filter, setFilter] = useState<Filter>("all");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [open, setOpen] = useState<Frame | null>(null);
  const [busy, setBusy] = useState(false);

  const visible = useMemo(() => (filter === "all" ? frames : frames.filter((f) => f.frame_type === filter)), [frames, filter]);
  const counts = useMemo(() => {
    const c: Record<string, number> = { all: frames.length, light: 0, dark: 0, flat: 0, bias: 0, flat_dark: 0 };
    frames.forEach((f) => (c[f.frame_type] += 1));
    return c;
  }, [frames]);

  const toggle = (id: string, on: boolean) =>
    setSelected((s) => {
      const n = new Set(s);
      if (on) n.add(id);
      else n.delete(id);
      return n;
    });

  const decide = async (f: Frame, d: "accept" | "reject" | null) => {
    try {
      await api(`/frames/${f.id}`, { method: "PATCH", body: json({ user_decision: d }) });
      refresh();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível salvar a decisão.");
    }
  };

  const bulk = async (action: "accept" | "reject" | "auto" | "delete" | "set_type" | "reanalyze", frameType?: FrameType) => {
    const ids = Array.from(selected);
    if (!ids.length) return;
    if (action === "delete") {
      const ok = await confirm({ title: `Excluir ${ids.length} arquivo(s)?`, text: "Os originais saem do armazenamento e o espaço volta para a sua cota.", confirmLabel: "Excluir", danger: true });
      if (!ok) return;
    }
    setBusy(true);
    try {
      await api(`/sessions/${sessionId}/frames/bulk`, { method: "POST", body: json({ ids, action, frame_type: frameType ?? null }) });
      toast.success(action === "delete" ? "Arquivos excluídos." : "Pronto.");
      setSelected(new Set());
      refresh();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível aplicar.");
    } finally {
      setBusy(false);
    }
  };

  const reanalyze = async (f: Frame) => {
    try {
      await api(`/frames/${f.id}/reanalyze`, { method: "POST" });
      toast.success("Arquivo na fila de análise de novo.");
      refresh();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível reanalisar.");
    }
  };

  return (
    <div className="space-y-4">
      <UploadPanel sessionId={sessionId} exts={options.supported_exts} maxMb={options.max_upload_mb} maxVideoMb={options.max_video_mb} onUploaded={refresh} />
      <RetentionNotice frames={frames} />

      {frames.length === 0 ? (
        <EmptyState
          icon={ImageIcon}
          title="Nenhum arquivo enviado ainda"
          text="Envie os lights da noite (de preferência em RAW) e, se tiver, os darks, flats e bias. Cada arquivo é medido sozinho: estrelas, foco, rastro e fundo."
          help="processar/enviar-e-diagnosticar-frames"
        />
      ) : (
        <>
          <Tabs
            ariaLabel="Filtrar por tipo"
            value={filter}
            onChange={(v) => setFilter(v as Filter)}
            tabs={[{ id: "all", label: `Todos (${counts.all})` }, ...FRAME_TYPES.map((t) => ({ id: t.key, label: `${t.label} (${counts[t.key]})` }))]}
          />
          <div className="flex flex-wrap items-center gap-2">
            <Checkbox
              checked={visible.length > 0 && visible.every((f) => selected.has(f.id))}
              onChange={(on) => setSelected(on ? new Set(visible.map((f) => f.id)) : new Set())}
              label={selected.size ? `${selected.size} selecionado(s)` : "Selecionar todos"}
            />
            {selected.size > 0 && (
              <>
                <Button size="sm" variant="secondary" icon={Check} onClick={() => bulk("accept")} loading={busy}>
                  Usar
                </Button>
                <Button size="sm" variant="secondary" icon={X} onClick={() => bulk("reject")} loading={busy}>
                  Descartar
                </Button>
                <Button size="sm" variant="secondary" icon={RotateCcw} onClick={() => bulk("auto")} loading={busy}>
                  Automático
                </Button>
                <Button size="sm" variant="secondary" icon={Ruler} onClick={() => bulk("reanalyze")} loading={busy}>
                  Medir de novo
                </Button>
                <Select className="h-8 w-40" value="" onChange={(e) => e.target.value && bulk("set_type", e.target.value as FrameType)} aria-label="Mudar o tipo">
                  <option value="">Mudar tipo para…</option>
                  {FRAME_TYPES.map((t) => (
                    <option key={t.key} value={t.key}>
                      {t.label}
                    </option>
                  ))}
                </Select>
                <Button size="sm" variant="danger" icon={Trash2} onClick={() => bulk("delete")} loading={busy}>
                  Excluir
                </Button>
              </>
            )}
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {visible.map((f) => {
              const st = FRAME_STATUS[f.status];
              const rejected = f.frame_type === "light" && f.decision === "reject";
              return (
                <div key={f.id} className={cn("overflow-hidden rounded-xl border bg-surface", rejected ? "border-danger" : "border-line")}>
                  <button type="button" className="relative block w-full" onClick={() => setOpen(f)} aria-label={`Ver ${f.filename}`}>
                    <Photo src={fileUrl(f.thumb_url)} alt={f.filename} className={cn("aspect-[3/2] w-full", rejected && "opacity-50")} />
                    {f.score != null && (
                      <span className="absolute right-2 top-2 rounded bg-surface px-1.5 py-0.5 text-xs font-semibold text-ink">{f.score}</span>
                    )}
                  </button>
                  <div className="space-y-2 p-3">
                    <div className="flex items-start gap-2">
                      <Checkbox checked={selected.has(f.id)} onChange={(on) => toggle(f.id, on)} label={<span className="sr-only">Selecionar {f.filename}</span>} />
                      <p className="min-w-0 flex-1 truncate text-sm font-medium text-ink" title={f.filename}>
                        {f.filename}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-1">
                      <StatusBadge tone="accent">{FRAME_TYPE_LABEL[f.frame_type]}</StatusBadge>
                      <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
                      {f.flags.slice(0, 2).map((fl) => (
                        <StatusBadge key={fl.code} tone={SEVERITY_TONE[fl.severity]}>
                          {fl.label.split(":")[0]}
                        </StatusBadge>
                      ))}
                    </div>
                    {f.status === "ready" && f.frame_type === "light" && (
                      <p className="text-xs text-ink-muted">
                        {f.metrics.video
                          ? `Vídeo · ${f.metrics.video.frames.toLocaleString("pt-BR")} quadros · planeta em ${f.metrics.video.found_pct}%`
                          : f.metrics.disk
                          ? `Lua · nitidez ${num(f.metrics.disk.sharpness * 1000)} · ${f.metrics.disk.cut_pct > 1.5 ? "cortada" : "inteira"} · ${exposure(f.exif.exposure_s)}`
                          : `HFR ${num(f.metrics.hfr_px)} px · ${f.metrics.stars ?? 0} estrelas · exc. ${num(f.metrics.eccentricity, 2)}`}
                      </p>
                    )}
                    {f.status === "ready" && f.frame_type !== "light" && (
                      <p className="text-xs text-ink-muted">Nível médio {num((f.metrics.median ?? 0) * 100, 1)}% · {seconds(f.exif.exposure_s)}</p>
                    )}
                    {f.status === "failed" && (
                      <p className="text-xs text-danger">
                        {f.error}{" "}
                        <button type="button" className="underline" onClick={() => reanalyze(f)}>
                          Tentar de novo
                        </button>
                      </p>
                    )}
                    {f.frame_type === "light" && f.status === "ready" && <DecisionButtons frame={f} onSet={(d) => decide(f, d)} />}
                  </div>
                </div>
              );
            })}
          </div>
        </>
      )}

      <Modal open={!!open} onClose={() => setOpen(null)} title={open?.filename ?? ""} size="lg">
        {open && (
          <div className="space-y-4">
            <Photo src={fileUrl(open.preview_url)} alt={open.filename} fit="contain" className="max-h-[60vh] w-full rounded-lg" />
            {open.status === "archived" && <Banner tone="info">{open.error}</Banner>}
            {open.original_url && (
              <p className="text-sm">
                <a href={fileUrl(open.original_url) ?? undefined} className="text-accent hover:underline" download>
                  Baixar o original
                </a>
                {open.expires_at && <span className="text-ink-muted"> · guardado até {formatDateTime(open.expires_at)}</span>}
              </p>
            )}
            {open.flags.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {open.flags.map((fl) => (
                  <StatusBadge key={fl.code} tone={SEVERITY_TONE[fl.severity]}>
                    {fl.label}
                  </StatusBadge>
                ))}
              </div>
            )}
            <dl className="grid grid-cols-2 gap-x-6 gap-y-1 text-sm sm:grid-cols-3">
              {[
                ["Câmera", open.exif.camera ?? "—"],
                ["Exposição", seconds(open.exif.exposure_s)],
                ["ISO / ganho", open.exif.iso ?? open.exif.gain ?? "—"],
                ["Tamanho", open.exif.width ? `${open.exif.width} × ${open.exif.height}` : "—"],
                ["Arquivo", formatBytes(open.size_bytes)],
                ["Data da foto", open.captured_at ? formatDateTime(open.captured_at) : "—"],
                ...(open.frame_type === "light" && open.metrics.video
                  ? [
                      ["Quadros", open.metrics.video.frames.toLocaleString("pt-BR")],
                      ["Duração", seconds(open.metrics.video.duration_s)],
                      ["Planeta aparece em", `${open.metrics.video.found_pct}% dos quadros`],
                      ["Diâmetro", open.metrics.video.surface ? "maior que o quadro" : `${num(open.metrics.video.diameter_px, 0)} px`],
                      ["Estourado", `${num(open.metrics.video.clipped_pct, 2)}%`],
                      ["Nota na sessão", open.score ?? "—"],
                    ]
                  : open.frame_type === "light" && open.metrics.disk
                  ? [
                      ["Raio da Lua", `${num(open.metrics.disk.radius_px, 0)} px`],
                      ["Fora da foto", `${num(open.metrics.disk.cut_pct)}%`],
                      ["Nitidez da superfície", num(open.metrics.disk.sharpness * 1000)],
                      ["Lua estourada", `${num(open.metrics.disk.clipped_pct, 2)}%`],
                      ["Nota na sessão", open.score ?? "—"],
                    ]
                  : open.frame_type === "light"
                  ? [
                      ["Estrelas", open.metrics.stars ?? "—"],
                      ["HFR (foco)", `${num(open.metrics.hfr_px)} px`],
                      ["FWHM", `${num(open.metrics.fwhm_px)} px`],
                      ["Excentricidade", num(open.metrics.eccentricity, 2)],
                      ["Fundo do céu", `${num((open.metrics.background ?? 0) * 100, 2)}%`],
                      ["Nota na sessão", open.score ?? "—"],
                    ]
                  : [["Nível médio", `${num((open.metrics.median ?? 0) * 100, 2)}%`], ["Desvio", num(open.metrics.std, 4)]]),
              ].map(([k, v]) => (
                <div key={String(k)}>
                  <dt className="text-xs text-ink-faint">{k}</dt>
                  <dd className="text-ink">{String(v)}</dd>
                </div>
              ))}
            </dl>
            {open.frame_type === "light" && open.status === "ready" && (
              <DecisionButtons
                frame={open}
                onSet={(d) => {
                  decide(open, d);
                  setOpen({ ...open, user_decision: d });
                }}
              />
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}

/** Aviso da retenção do plano: originais que vão ser apagados nos próximos 7 dias (empilhamentos e tratamentos ficam). */
function RetentionNotice({ frames }: { frames: Frame[] }) {
  const [now] = useState(() => Date.now());
  const soon = frames.filter((f) => f.expires_at && new Date(f.expires_at).getTime() - now < 7 * 86400000);
  if (!soon.length) return null;
  const first = soon.reduce((a, b) => (new Date(a.expires_at!) < new Date(b.expires_at!) ? a : b));
  return (
    <Banner tone="warning" title="Originais com data para sair">
      {soon.length} original(is) desta sessão será(ão) apagado(s) a partir de {formatDateTime(first.expires_at)}, pela retenção do seu plano, se a sessão já tiver um
      empilhamento pronto. Miniaturas, empilhamentos e tratamentos ficam. Para guardar, abra o arquivo e use &quot;Baixar o original&quot;.
    </Banner>
  );
}
