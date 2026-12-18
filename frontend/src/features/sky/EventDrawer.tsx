"use client";

/** Detalhe do evento: o que é, quando, como fica visto de um dos seus locais e o atalho para planejar a sessão. */
import { useState } from "react";
import { AlertTriangle, Bell, BellOff, CalendarPlus } from "lucide-react";
import { Banner, Button, ButtonLink, Field, Select, SkeletonCard, SlideOverDrawer, StatusBadge, useToast } from "@/src/components/ui";
import { useLoad } from "@/src/hooks/useLoad";
import { api } from "@/src/services/http";
import type { AstroEvent, EventAlert, SkyLocation } from "@/src/services/types";
import { formatInstant, formatNumber, localTime } from "@/src/utils/format";
import { EclipseMap } from "./EclipseMap";
import { EVENT_KIND, IMPORTANCE_TONE } from "./labels";

type Local = Record<string, unknown> & { visible?: boolean; message?: string };

/** Data AAAA-MM-DD da "noite" que contém o instante (antes do meio-dia local conta como a noite anterior). */
export function nightOf(iso: string, tz?: string) {
  const t = new Date(new Date(iso).getTime() - 12 * 3_600_000);
  const parts = new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit", ...(tz ? { timeZone: tz } : {}) }).format(t);
  return parts;
}

function suggestedTarget(ev: AstroEvent): string {
  const d = ev.data as Record<string, unknown>;
  if (ev.kind === "opposition" || ev.kind === "elongation") return `planet:${d.planet}`;
  if (ev.kind === "conjunction") return `planet:${(d.bodies as string[])[1]}`;
  if (ev.kind === "eclipse_lunar") return "moon";
  if (ev.kind === "moon_phase") return d.phase === "full" ? "moon" : d.phase === "new" ? "milky-way-core" : "";
  return "";
}

function LocalView({ ev, local }: { ev: AstroEvent; local: Local }) {
  const v = (k: string) => local[k] as string | number | null | undefined;
  if (local.visible === false) return <Banner tone="warning">{local.message}</Banner>;
  if (ev.kind === "eclipse_solar") {
    return (
      <div className="space-y-2">
        <Banner tone="danger" title="Proteja os olhos e a câmera">
          {String(v("warning"))}
        </Banner>
        <dl className="grid grid-cols-2 gap-2 text-sm">
          <dt className="text-ink-muted">Como fica aqui</dt>
          <dd className="font-medium text-ink">{v("local_type") === "total" ? "Total" : v("local_type") === "annular" ? "Anular" : "Parcial"}</dd>
          <dt className="text-ink-muted">Começa / máximo / termina</dt>
          <dd className="font-medium text-ink tabular-nums">
            {localTime(v("start") as string)} / {localTime(v("maximum") as string)} / {localTime(v("end") as string)}
          </dd>
          <dt className="text-ink-muted">Sol coberto no máximo</dt>
          <dd className="font-medium text-ink">{Math.round(Number(v("obscuration")) * 100)}%</dd>
          <dt className="text-ink-muted">Altura do Sol</dt>
          <dd className="font-medium text-ink">{formatNumber(Number(v("sun_altitude_deg")), 0)}°</dd>
        </dl>
      </div>
    );
  }
  if (ev.kind === "eclipse_lunar") {
    return local.visible_at_peak ? (
      <p className="text-sm text-ink-muted">
        A Lua estará a {formatNumber(Number(v("altitude_at_peak_deg")), 0)}° de altura no máximo do eclipse (acima do horizonte de{" "}
        {localTime(v("above_horizon_from") as string)} a {localTime(v("above_horizon_to") as string)}).
      </p>
    ) : (
      <Banner tone="warning">A Lua estará abaixo do horizonte no máximo do eclipse neste local.</Banner>
    );
  }
  if (ev.kind === "meteor_shower") {
    return (
      <p className="text-sm text-ink-muted">
        Noite de {String(v("night"))}: melhor por volta das <strong className="text-ink">{localTime(v("best_time") as string)}</strong>, com o radiante a{" "}
        {formatNumber(Number(v("radiant_altitude_deg")), 0)}°. Estimativa realista: <strong className="text-ink">~{String(v("estimated_rate_per_hour"))} meteoros/h</strong>{" "}
        em céu escuro. {String(v("tip"))}
      </p>
    );
  }
  if (["opposition", "elongation", "conjunction"].includes(ev.kind)) {
    return (
      <p className="text-sm text-ink-muted">
        Melhor momento: <strong className="text-ink">{localTime(v("best_time") as string)}</strong>, a {formatNumber(Number(v("max_altitude_deg")), 0)}° de altura.
        Nasce {localTime(v("rise") as string)} · se põe {localTime(v("set") as string)} (pôr do Sol {localTime(v("sunset") as string)}).
      </p>
    );
  }
  return null;
}

const REMIND_OPTIONS = [
  { h: 2, label: "2 horas antes" },
  { h: 12, label: "12 horas antes" },
  { h: 24, label: "1 dia antes" },
  { h: 72, label: "3 dias antes" },
  { h: 168, label: "1 semana antes" },
];

/** "Lembrar-me": o aviso aparece no sino do topo (e no navegador, se permitido) antes do pico. */
function AlertControl({ event }: { event: AstroEvent }) {
  const toast = useToast();
  const alerts = useLoad(() => api<EventAlert[]>("/event-alerts"), []);
  const mine = alerts.data?.find((a) => a.event_id === event.id);
  const [hours, setHours] = useState(24);
  const [busy, setBusy] = useState(false);
  const [openedAt] = useState(() => Date.now());
  if (new Date(event.peak_at).getTime() < openedAt) return null;

  const save = async () => {
    setBusy(true);
    try {
      await api(`/events/${event.id}/alert`, { method: "PUT", body: JSON.stringify({ remind_hours_before: hours }) });
      toast.success("Lembrete criado: o aviso aparece no sino do topo.");
      alerts.reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Não foi possível criar o lembrete.");
    } finally {
      setBusy(false);
    }
  };
  const remove = async () => {
    setBusy(true);
    try {
      await api(`/events/${event.id}/alert`, { method: "DELETE" });
      toast.info("Lembrete removido.");
      alerts.reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Não foi possível remover o lembrete.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2 rounded-lg border border-line p-3">
      <h3 className="font-semibold text-ink">Lembrar-me</h3>
      {alerts.loading ? (
        <SkeletonCard lines={1} />
      ) : alerts.error ? (
        <Banner tone="warning">{alerts.error}</Banner>
      ) : mine ? (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-ink-muted">
            Aviso {REMIND_OPTIONS.find((o) => o.h === mine.remind_hours_before)?.label ?? `${mine.remind_hours_before} h antes`} do pico
            {mine.notified_at ? " (já enviado)." : "."}
          </p>
          <Button size="sm" variant="ghost" icon={BellOff} loading={busy} onClick={remove}>
            Remover
          </Button>
        </div>
      ) : (
        <div className="flex flex-wrap items-end gap-2">
          <Field label="Quando avisar">
            <Select value={hours} onChange={(e) => setHours(Number(e.target.value))}>
              {REMIND_OPTIONS.map((o) => (
                <option key={o.h} value={o.h}>
                  {o.label}
                </option>
              ))}
            </Select>
          </Field>
          <Button size="sm" icon={Bell} loading={busy} onClick={save}>
            Lembrar-me
          </Button>
        </div>
      )}
      <p className="text-xs text-ink-faint">O aviso aparece no sino do topo do SmartCosmos. Ainda não enviamos e-mail.</p>
    </div>
  );
}

export function EventDrawer({ event, locations, onClose }: { event: AstroEvent; locations: SkyLocation[]; onClose: () => void }) {
  const [locationId, setLocationId] = useState(locations[0]?.id ?? "");
  const kind = EVENT_KIND[event.kind];
  const hasLocal = ["eclipse_solar", "eclipse_lunar", "meteor_shower", "opposition", "elongation", "conjunction"].includes(event.kind);
  const loc = locations.find((l) => l.id === locationId);
  const local = useLoad(
    () => (hasLocal && locationId ? api<{ local: Local | null }>(`/events/${event.id}/local?location_id=${locationId}`) : Promise.resolve(null)),
    [event.id, locationId, hasLocal],
  );
  const night = nightOf(event.peak_at, loc?.timezone);
  const target = suggestedTarget(event);
  const href = `/planejador?tab=noite&date=${night}&event=${event.id}${target ? `&target=${encodeURIComponent(target)}` : ""}`;
  const d = event.data as Record<string, unknown>;

  return (
    <SlideOverDrawer
      open
      onClose={onClose}
      title={event.title}
      footer={
        <ButtonLink href={href} variant="primary" icon={CalendarPlus}>
          Planejar sessão para este evento
        </ButtonLink>
      }
    >
      <div className="space-y-4 text-sm">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge tone={IMPORTANCE_TONE[event.importance]}>
            <kind.icon className="mr-1 inline h-3.5 w-3.5" aria-hidden />
            {kind.label}
          </StatusBadge>
          {d.supermoon ? <StatusBadge tone="accent">Superlua</StatusBadge> : null}
        </div>
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
          <dt className="text-ink-muted">{event.kind === "meteor_shower" ? "Pico" : "Quando"}</dt>
          <dd className="font-medium text-ink">{formatInstant(event.peak_at, loc?.timezone, true)}</dd>
          {event.starts_at && event.ends_at && (
            <>
              <dt className="text-ink-muted">Atividade</dt>
              <dd className="text-ink">
                {new Date(event.starts_at).toLocaleDateString("pt-BR", { day: "numeric", month: "short", timeZone: "UTC" })} a{" "}
                {new Date(event.ends_at).toLocaleDateString("pt-BR", { day: "numeric", month: "short", timeZone: "UTC" })}
              </dd>
            </>
          )}
        </dl>
        <p className="text-ink-muted">{event.summary}</p>
        {event.kind === "eclipse_solar" && (
          <p className="flex gap-2 text-xs text-warning-ink">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden />
            Nunca aponte a câmera ou o binóculo para o Sol sem filtro solar próprio na frente da lente.
          </p>
        )}

        <AlertControl event={event} />

        {event.kind === "eclipse_solar" && d.eclipse_type !== "partial" && (
          <div className="space-y-2 rounded-lg border border-line p-3">
            <h3 className="font-semibold text-ink">Faixa de {d.eclipse_type === "annular" ? "anel" : "totalidade"}</h3>
            <EclipseMap eventId={event.id} tz={loc?.timezone} here={loc ? { lat: loc.latitude, lon: loc.longitude, name: loc.name } : undefined} />
          </div>
        )}

        {hasLocal && (
          <div className="space-y-2 rounded-lg border border-line p-3">
            <h3 className="font-semibold text-ink">Visto do seu local</h3>
            {locations.length === 0 ? (
              <p className="text-ink-muted">Cadastre um local em Locais para ver horários e visibilidade daqui.</p>
            ) : (
              <>
                <Field label="Local">
                  <Select value={locationId} onChange={(e) => setLocationId(e.target.value)}>
                    {locations.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.name}
                      </option>
                    ))}
                  </Select>
                </Field>
                {local.loading ? (
                  <SkeletonCard lines={2} />
                ) : local.error ? (
                  <Banner tone="warning">{local.error}</Banner>
                ) : local.data?.local ? (
                  <LocalView ev={event} local={local.data.local} />
                ) : null}
              </>
            )}
          </div>
        )}
        <p className="text-xs text-ink-faint">
          {event.source === "imo"
            ? "Source: International Meteor Organization (IMO) – www.imo.net. Datas do pico calculadas pela longitude solar."
            : "Calculado pelo SmartCosmos com as efemérides JPL DE421."}
        </p>
      </div>
    </SlideOverDrawer>
  );
}
