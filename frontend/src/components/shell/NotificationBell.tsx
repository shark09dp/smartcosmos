"use client";

/** Sino do topo: avisos do app (lembretes de eventos, retenção dos originais). Consulta a cada minuto; com a aba
 *  aberta e permissão do navegador, também mostra a notificação do sistema. Sem e-mail por enquanto. */
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Bell, BellRing, Check, Trash2 } from "lucide-react";
import { Button, ButtonLink, cn, EmptyState } from "@/src/components/ui";
import { api } from "@/src/services/http";
import type { AppNotification } from "@/src/services/types";

const POLL_MS = 60_000;
const SEEN_KEY = "sc-notified-ids";

function seenIds(): Set<string> {
  try {
    return new Set(JSON.parse(localStorage.getItem(SEEN_KEY) || "[]") as string[]);
  } catch {
    return new Set();
  }
}

export function NotificationBell() {
  const [items, setItems] = useState<AppNotification[]>([]);
  const [unread, setUnread] = useState(0);
  const [open, setOpen] = useState(false);
  const [failed, setFailed] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    try {
      const r = await api<{ items: AppNotification[]; unread: number }>("/notifications");
      setItems(r.items);
      setUnread(r.unread);
      setFailed(false);
      // Notificação do sistema só para avisos novos e não lidos (uma vez cada).
      if (typeof Notification !== "undefined" && Notification.permission === "granted") {
        const seen = seenIds();
        for (const n of r.items.filter((x) => !x.read_at && !seen.has(x.id))) {
          new Notification(n.title, { body: n.body, tag: n.id });
          seen.add(n.id);
        }
        localStorage.setItem(SEEN_KEY, JSON.stringify([...seen].slice(-200)));
      }
    } catch {
      setFailed(true);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- primeira carga e consulta periódica
    load();
    const id = window.setInterval(load, POLL_MS);
    return () => window.clearInterval(id);
  }, [load]);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  const markRead = async (n: AppNotification) => {
    if (!n.read_at) await api(`/notifications/${n.id}/read`, { method: "POST" }).catch(() => null);
    load();
  };
  const remove = async (n: AppNotification) => {
    await api(`/notifications/${n.id}`, { method: "DELETE" }).catch(() => null);
    load();
  };
  const readAll = async () => {
    await api("/notifications/read-all", { method: "POST" }).catch(() => null);
    load();
  };
  const canAsk = typeof Notification !== "undefined" && Notification.permission === "default";

  return (
    <div className="relative" ref={box}>
      <Button
        variant="ghost"
        size="sm"
        icon={unread ? BellRing : Bell}
        onClick={() => setOpen((v) => !v)}
        aria-label={unread ? `Avisos (${unread} novos)` : "Avisos"}
        title="Avisos"
        aria-expanded={open}
        className={cn(unread > 0 && "text-accent-ink")}
      >
        {unread > 0 && <span className="rounded-full bg-accent px-1.5 text-xs font-semibold text-on-accent">{unread}</span>}
      </Button>
      {open && (
        <div className="absolute right-0 z-40 mt-2 w-80 rounded-lg border border-line bg-surface shadow-lg" role="dialog" aria-label="Avisos">
          <div className="flex items-center justify-between border-b border-line px-3 py-2">
            <span className="text-sm font-semibold text-ink">Avisos</span>
            {unread > 0 && (
              <button onClick={readAll} className="text-xs text-accent-ink hover:underline">
                Marcar todos como lidos
              </button>
            )}
          </div>
          <div className="max-h-96 overflow-y-auto">
            {failed ? (
              <p className="p-3 text-sm text-danger-ink">Não foi possível carregar os avisos. Tentamos de novo em 1 minuto.</p>
            ) : items.length === 0 ? (
              <div className="p-2">
                <EmptyState
                  title="Nenhum aviso"
                  text="Abra um evento no Calendário e use “Lembrar-me” para receber o aviso aqui antes do pico."
                  action={<ButtonLink href="/calendario" variant="secondary">Abrir o calendário</ButtonLink>}
                />
              </div>
            ) : (
              <ul className="divide-y divide-line">
                {items.map((n) => (
                  <li key={n.id} className={cn("flex gap-2 px-3 py-2 text-sm", !n.read_at && "bg-accent-soft")}>
                    <div className="min-w-0 flex-1">
                      {n.link ? (
                        <Link href={n.link} onClick={() => { markRead(n); setOpen(false); }} className="font-medium text-ink hover:underline">
                          {n.title}
                        </Link>
                      ) : (
                        <span className="font-medium text-ink">{n.title}</span>
                      )}
                      {n.body && <p className="line-clamp-2 text-xs text-ink-muted">{n.body}</p>}
                      <p className="text-xs text-ink-faint">{new Date(n.created_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}</p>
                    </div>
                    <div className="flex flex-col gap-1">
                      {!n.read_at && (
                        <button onClick={() => markRead(n)} aria-label="Marcar como lido" title="Marcar como lido" className="text-ink-muted hover:text-ink">
                          <Check className="h-4 w-4" aria-hidden />
                        </button>
                      )}
                      <button onClick={() => remove(n)} aria-label="Apagar aviso" title="Apagar" className="text-ink-muted hover:text-danger-ink">
                        <Trash2 className="h-4 w-4" aria-hidden />
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
          {canAsk && (
            <div className="border-t border-line px-3 py-2">
              <button onClick={() => Notification.requestPermission().then(() => load())} className="text-xs text-accent-ink hover:underline">
                Mostrar também como notificação do navegador
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
