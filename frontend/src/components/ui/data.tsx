"use client";

/** Abas (com setas do teclado) e tabela simples com rolagem própria no celular. */
import { cn } from "./core";

export interface TabDef {
  id: string;
  label: string;
  tour?: string;
}

export function Tabs({ tabs, value, onChange, ariaLabel }: { tabs: TabDef[]; value: string; onChange: (id: string) => void; ariaLabel: string }) {
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const i = tabs.findIndex((t) => t.id === value);
    const next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
    onChange(next.id);
  };
  return (
    <div role="tablist" aria-label={ariaLabel} onKeyDown={onKey} className="mb-5 flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map((t) => (
        <button
          key={t.id}
          role="tab"
          data-tour={t.tour}
          aria-selected={t.id === value}
          tabIndex={t.id === value ? 0 : -1}
          onClick={() => onChange(t.id)}
          className={cn(
            "-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium transition-colors",
            t.id === value ? "border-accent text-accent-ink" : "border-transparent text-ink-muted hover:text-ink",
          )}
        >
          {t.label}
        </button>
      ))}
    </div>
  );
}

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => React.ReactNode;
  className?: string;
}

export function DataTable<T>({ rows, columns, rowKey }: { rows: T[]; columns: Column<T>[]; rowKey: (row: T) => string }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-line">
      <table className="w-full text-left text-sm">
        <thead className="bg-surface-muted text-xs uppercase tracking-wide text-ink-faint">
          <tr>
            {columns.map((c) => (
              <th key={c.key} className={cn("px-4 py-2 font-medium", c.className)}>
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line bg-surface">
          {rows.map((r) => (
            <tr key={rowKey(r)} className="hover:bg-surface-muted">
              {columns.map((c) => (
                <td key={c.key} className={cn("px-4 py-2.5 text-ink", c.className)}>
                  {c.render(r)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
