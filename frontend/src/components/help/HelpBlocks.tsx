"use client";

/** Renderiza o corpo de um guia: títulos, parágrafos, passos, avisos, fluxo entre telas e perguntas frequentes. */
import Link from "next/link";
import { AlertTriangle, ArrowRight, ChevronDown, Info, Lightbulb } from "lucide-react";
import type { HelpBlock } from "@/src/help/types";
import { cn } from "@/src/components/ui";

/** `**negrito**` é a única formatação aceita. */
export function RichText({ text }: { text: string }) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return (
    <>
      {parts.map((p, i) =>
        p.startsWith("**") && p.endsWith("**") ? (
          <strong key={i} className="font-semibold text-ink">
            {p.slice(2, -2)}
          </strong>
        ) : (
          <span key={i}>{p}</span>
        ),
      )}
    </>
  );
}

export function HelpBlocks({ blocks, onNavigate }: { blocks: HelpBlock[]; onNavigate?: () => void }) {
  return (
    <div className="space-y-4 text-sm leading-relaxed text-ink-muted">
      {blocks.map((b, i) => {
        switch (b.type) {
          case "h":
            return (
              <h3 key={i} className="pt-2 text-base font-semibold text-ink">
                {b.text}
              </h3>
            );
          case "p":
            return (
              <p key={i}>
                <RichText text={b.text} />
              </p>
            );
          case "steps":
            return (
              <ol key={i} className="space-y-3">
                {b.items.map((s, j) => (
                  <li key={j} className="flex gap-3">
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent-soft text-xs font-semibold text-accent-ink">{j + 1}</span>
                    <div className="space-y-1">
                      <p className="font-medium text-ink">{s.title}</p>
                      <p>
                        <RichText text={s.text} />
                      </p>
                      {s.href && (
                        <Link href={s.href} onClick={onNavigate} className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline">
                          Ir para esta tela <ArrowRight className="h-3 w-3" aria-hidden />
                        </Link>
                      )}
                    </div>
                  </li>
                ))}
              </ol>
            );
          case "callout": {
            const Icon = b.kind === "warning" ? AlertTriangle : b.kind === "tip" ? Lightbulb : Info;
            return (
              <div
                key={i}
                className={cn(
                  "flex gap-3 rounded-lg p-3",
                  b.kind === "warning" ? "bg-warning-soft text-warning-ink" : b.kind === "tip" ? "bg-success-soft text-success-ink" : "bg-info-soft text-info-ink",
                )}
              >
                <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                <div>
                  {b.title && <p className="font-semibold">{b.title}</p>}
                  <p>
                    <RichText text={b.text} />
                  </p>
                </div>
              </div>
            );
          }
          case "flow":
            return (
              <div key={i} className="flex flex-wrap items-center gap-2">
                {b.nodes.map((n, j) => (
                  <div key={j} className="flex items-center gap-2">
                    {j > 0 && <ArrowRight className="h-4 w-4 text-ink-faint" aria-hidden />}
                    {n.href ? (
                      <Link href={n.href} onClick={onNavigate} className="rounded-lg border border-line bg-surface-muted px-3 py-2 hover:border-accent">
                        <p className="font-medium text-ink">{n.label}</p>
                        {n.hint && <p className="text-xs">{n.hint}</p>}
                      </Link>
                    ) : (
                      <div className="rounded-lg border border-line bg-surface-muted px-3 py-2">
                        <p className="font-medium text-ink">{n.label}</p>
                        {n.hint && <p className="text-xs">{n.hint}</p>}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            );
          case "table":
            return (
              <div key={i} className="overflow-x-auto rounded-lg border border-line">
                <table className="w-full text-left text-sm">
                  {b.caption && <caption className="px-3 pt-2 text-left text-xs text-ink-faint">{b.caption}</caption>}
                  <thead>
                    <tr className="border-b border-line text-ink">
                      {b.headers.map((h, j) => (
                        <th key={j} scope="col" className="px-3 py-2 font-semibold">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {b.rows.map((r, j) => (
                      <tr key={j}>
                        {r.map((c, k) =>
                          k === 0 ? (
                            <th key={k} scope="row" className="px-3 py-2 font-medium text-ink">
                              {c}
                            </th>
                          ) : (
                            <td key={k} className="px-3 py-2">
                              <RichText text={c} />
                            </td>
                          ),
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
          case "checklist":
            return (
              <div key={i} className="rounded-lg border border-line p-3">
                {b.title && <p className="mb-2 font-semibold text-ink">{b.title}</p>}
                <ul className="grid gap-1.5 sm:grid-cols-2 print:grid-cols-2">
                  {b.items.map((it, j) => (
                    <li key={j} className="flex items-start gap-2">
                      <span aria-hidden className="mt-0.5 inline-block h-3.5 w-3.5 shrink-0 rounded-sm border border-ink-faint" />
                      <RichText text={it} />
                    </li>
                  ))}
                </ul>
              </div>
            );
          case "faq":
            return (
              <div key={i} className="divide-y divide-line rounded-lg border border-line">
                {b.items.map((f, j) => (
                  <details key={j} className="group px-3 py-2">
                    <summary className="flex cursor-pointer list-none items-center justify-between font-medium text-ink">
                      {f.q}
                      <ChevronDown className="h-4 w-4 transition-transform group-open:rotate-180" aria-hidden />
                    </summary>
                    <p className="mt-2">
                      <RichText text={f.a} />
                    </p>
                  </details>
                ))}
              </div>
            );
        }
      })}
    </div>
  );
}
