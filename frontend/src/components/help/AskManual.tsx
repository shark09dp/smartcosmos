"use client";

/** "Pergunte ao manual": a IA responde só com os guias mais ligados à pergunta. Marcado como gerado por IA. */
import { useState } from "react";
import { Sparkles } from "lucide-react";
import { Banner, Button, StatusBadge } from "@/src/components/ui";
import { guidesForQuestion } from "@/src/help/ask";
import type { HelpGuide } from "@/src/help/types";
import { ApiError, api } from "@/src/services/http";

export function AskManual({ guides, question, onOpen }: { guides: HelpGuide[]; question: string; onOpen: (g: HelpGuide) => void }) {
  const [state, setState] = useState<{ loading: boolean; text?: string; model?: string; error?: string; used?: HelpGuide[]; q?: string }>({ loading: false });

  const ask = async () => {
    setState({ loading: true, q: question });
    try {
      const picked = await guidesForQuestion(guides, question);
      if (!picked.length) {
        setState({ loading: false, q: question, error: "Não achei nenhum guia sobre isso. Tente outras palavras (ex.: gradiente, empilhar, NPF)." });
        return;
      }
      const r = await api<{ text: string; model: string }>("/help/ask", {
        method: "POST",
        body: JSON.stringify({ question, guides: picked.map(({ id, title, text }) => ({ id, title, text })) }),
      });
      setState({ loading: false, q: question, text: r.text, model: r.model, used: picked.map((p) => p.guide) });
    } catch (err) {
      setState({ loading: false, q: question, error: err instanceof ApiError ? err.message : "Não foi possível perguntar agora." });
    }
  };

  const stale = state.q !== undefined && state.q !== question;
  return (
    <section className="space-y-2 rounded-lg border border-line p-3">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm text-ink-muted">Não achou? Pergunte com suas palavras.</p>
        <Button size="sm" variant="secondary" icon={Sparkles} onClick={ask} loading={state.loading} disabled={question.trim().length < 3}>
          Perguntar ao manual
        </Button>
      </div>
      {!stale && state.error && <Banner tone="warning">{state.error}</Banner>}
      {!stale && state.text && (
        <div className="space-y-2">
          <StatusBadge tone="accent">Gerado por IA{state.model ? ` · ${state.model}` : ""}</StatusBadge>
          <div className="whitespace-pre-line text-sm text-ink">{state.text}</div>
          {state.used && (
            <div className="flex flex-wrap gap-1">
              {state.used.map((g) => (
                <button key={`${g.module}/${g.slug}`} onClick={() => onOpen(g)} className="rounded border border-line px-2 py-0.5 text-xs text-ink-muted hover:border-accent">
                  {g.title}
                </button>
              ))}
            </div>
          )}
          <p className="text-xs text-ink-faint">A resposta usa só o texto dos guias acima. Na dúvida, vale o guia.</p>
        </div>
      )}
    </section>
  );
}
