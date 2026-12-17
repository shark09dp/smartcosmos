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
