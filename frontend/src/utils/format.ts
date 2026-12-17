export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let v = n / 1024;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i++;
  }
  return `${v.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} ${units[i]}`;
}

export function formatNumber(n: number, digits = 1): string {
  return n.toLocaleString("pt-BR", { maximumFractionDigits: digits });
}

export function formatDateTime(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

export function formatUsage(kind: string, v: number | null): string {
  if (v === null) return "sem limite";
  return kind === "storage_bytes" ? formatBytes(v) : formatNumber(v, 0);
}

/** "HH:MM" de um horário ISO já no fuso do local (o backend manda com o deslocamento: 2027-01-07T20:31-03:00). */
export function localTime(iso: string | null | undefined): string {
  return iso ? iso.slice(11, 16) : "—";
}

/** Data AAAA-MM-DD como "sáb., 8 de mai. de 2027" (sem mexer no fuso). */
export function formatNightDate(ymd: string, style: "long" | "short" = "long"): string {
  const [y, m, d] = ymd.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d, 12));
  return dt.toLocaleDateString("pt-BR", style === "long" ? { weekday: "short", day: "numeric", month: "short", year: "numeric", timeZone: "UTC" } : { day: "2-digit", month: "2-digit", year: "numeric", timeZone: "UTC" });
}

/** Instante UTC mostrado no fuso do navegador (ou no informado). */
export function formatInstant(iso: string, tz?: string, withWeekday = false): string {
  return new Date(iso).toLocaleString("pt-BR", { ...(withWeekday ? { weekday: "short" } : {}), day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", ...(tz ? { timeZone: tz } : {}) });
}

/** Hoje (AAAA-MM-DD) no fuso do navegador. */
export function todayYmd(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export function hours(h: number): string {
  return `${formatNumber(h, 1)} h`;
}
