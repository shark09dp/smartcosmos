"use client";

/**
 * Envio dos arquivos da noite: arraste ou escolha, diga o tipo (lights, darks, flats, bias) e acompanhe cada arquivo.
 * Dois envios por vez; um erro num arquivo não para os outros. O arquivo vai cru para a API (sem multipart).
 */
import { useRef, useState } from "react";
import { CheckCircle2, Copy, UploadCloud, XCircle } from "lucide-react";
import { Banner, Button, Card, Field, ProgressBar, Select, cn } from "@/src/components/ui";
import { ApiError, uploadResumable } from "@/src/services/http";
import type { Frame, FrameType } from "@/src/services/types";
import { formatBytes } from "@/src/utils/format";
import { FRAME_TYPES, VIDEO_EXTS } from "./labels";

interface Item {
  key: string;
  file: File;
  type: FrameType;
  progress: number;
  state: "waiting" | "sending" | "done" | "duplicate" | "error";
  error?: string;
}

const PARALLEL = 2;

export function UploadPanel({ sessionId, exts, maxMb, maxVideoMb, onUploaded }: { sessionId: string; exts: string[]; maxMb: number; maxVideoMb: number; onUploaded: () => void }) {
  const [type, setType] = useState<FrameType>("light");
  const [items, setItems] = useState<Item[]>([]);
  const [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const queue = useRef<Item[]>([]);
  const running = useRef(0);
  const abort = useRef<AbortController | null>(null);

  const patch = (key: string, p: Partial<Item>) => setItems((list) => list.map((i) => (i.key === key ? { ...i, ...p } : i)));

  const pump = () => {
    while (running.current < PARALLEL && queue.current.length) {
      const item = queue.current.shift()!;
      running.current += 1;
      patch(item.key, { state: "sending" });
      uploadResumable<Frame>(sessionId, item.file, item.type, (f) => patch(item.key, { progress: f }), abort.current?.signal)
        .then((frame) => {
          patch(item.key, { state: frame.duplicate ? "duplicate" : "done", progress: 1 });
          onUploaded();
        })
        .catch((err) => patch(item.key, { state: "error", error: err instanceof ApiError ? err.message : "Falha no envio." }))
        .finally(() => {
          running.current -= 1;
          pump();
        });
    }
  };

  const add = (files: FileList | File[]) => {
    const list = Array.from(files);
    if (!list.length) return;
    if (!abort.current || abort.current.signal.aborted) abort.current = new AbortController();
    const now = Date.now();
    const fresh: Item[] = list.map((file, i) => {
      const ext = file.name.split(".").pop()?.toLowerCase() ?? "";
      const video = VIDEO_EXTS.includes(ext);
      const limit = video ? maxVideoMb : maxMb;
      const bad = !exts.includes(ext)
        ? "Formato não suportado."
        : video && type !== "light"
          ? "Vídeo só entra como Light."
          : file.size > limit * 1024 * 1024
            ? `Maior que ${limit} MB.`
            : undefined;
      return { key: `${now}-${i}-${file.name}`, file, type, progress: 0, state: bad ? "error" : "waiting", error: bad };
    });
    setItems((cur) => [...fresh, ...cur.filter((i) => i.state === "sending" || i.state === "waiting" || i.state === "error")].slice(0, 500));
    queue.current.push(...fresh.filter((i) => i.state === "waiting"));
    pump();
  };

  const cancel = () => {
    abort.current?.abort();
    queue.current = [];
    setItems((list) => list.map((i) => (i.state === "waiting" ? { ...i, state: "error", error: "Cancelado." } : i)));
  };

  const pending = items.filter((i) => i.state === "waiting" || i.state === "sending").length;
  const done = items.filter((i) => i.state === "done" || i.state === "duplicate").length;
  const failed = items.filter((i) => i.state === "error").length;
  const totalBytes = items.reduce((a, i) => a + i.file.size, 0);
  const sentBytes = items.reduce((a, i) => a + i.file.size * (i.state === "done" || i.state === "duplicate" ? 1 : i.progress), 0);

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <Field label="Tipo dos arquivos" hint={FRAME_TYPES.find((t) => t.key === type)?.hint} className="w-56">
          <Select value={type} onChange={(e) => setType(e.target.value as FrameType)}>
            {FRAME_TYPES.map((t) => (
              <option key={t.key} value={t.key}>
                {t.label}
              </option>
            ))}
          </Select>
        </Field>
        <p className="pb-6 text-xs text-ink-faint">RAW da câmera (CR2, CR3, NEF, ARW, DNG...), FITS, TIFF ou JPG, até {maxMb} MB. Vídeo de planeta ou da Lua (SER, AVI, MP4, MOV), até {maxVideoMb} MB.</p>
      </div>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDrag(true);
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          add(e.dataTransfer.files);
        }}
        className={cn("flex flex-col items-center gap-2 rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors", drag ? "border-accent bg-accent-soft" : "border-line")}
      >
        <UploadCloud className="h-8 w-8 text-ink-faint" aria-hidden />
        <p className="text-sm text-ink">Arraste os arquivos aqui</p>
        <Button variant="secondary" size="sm" onClick={() => input.current?.click()}>
          Escolher arquivos
        </Button>
        <input
          ref={input}
          type="file"
          multiple
          hidden
          accept={exts.map((e) => `.${e}`).join(",")}
          onChange={(e) => {
            if (e.target.files) add(e.target.files);
            e.target.value = "";
          }}
        />
      </div>
      {items.length > 0 && (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <span className="text-ink-muted">
              {done} enviado(s){pending ? ` · ${pending} na fila` : ""}{failed ? ` · ${failed} com erro` : ""} · {formatBytes(sentBytes)} de {formatBytes(totalBytes)}
            </span>
            <div className="flex gap-2">
              {pending > 0 && (
                <Button size="sm" variant="ghost" onClick={cancel}>
                  Cancelar envio
                </Button>
              )}
              {pending === 0 && (
                <Button size="sm" variant="ghost" onClick={() => setItems([])}>
                  Limpar lista
                </Button>
              )}
            </div>
          </div>
          <ProgressBar value={sentBytes} max={totalBytes || 1} tone="accent" />
          {failed > 0 && <Banner tone="warning">Alguns arquivos não foram enviados. Confira o motivo ao lado de cada um e tente de novo.</Banner>}
          <ul className="max-h-56 space-y-1 overflow-y-auto text-sm">
            {items.map((i) => (
              <li key={i.key} className="flex items-center gap-2">
                {i.state === "done" ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-success" aria-label="Enviado" />
                ) : i.state === "duplicate" ? (
                  <Copy className="h-4 w-4 shrink-0 text-info" aria-label="Já enviado" />
                ) : i.state === "error" ? (
                  <XCircle className="h-4 w-4 shrink-0 text-danger" aria-label="Erro" />
                ) : (
                  <span className="w-4 shrink-0 text-right text-xs tabular-nums text-ink-faint">{Math.round(i.progress * 100)}</span>
                )}
                <span className="min-w-0 flex-1 truncate text-ink">{i.file.name}</span>
                <span className="shrink-0 text-xs text-ink-faint">
                  {i.state === "error" ? i.error : i.state === "duplicate" ? "já estava na sessão" : formatBytes(i.file.size)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}
