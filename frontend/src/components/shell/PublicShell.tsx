"use client";

import Link from "next/link";
import { Moon, Sparkles } from "lucide-react";
import { Button } from "@/src/components/ui";
import { useAppearance } from "@/src/providers/AppearanceProvider";

/** Moldura das telas públicas (entrar, cadastro, termos, créditos). */
export function PublicShell({ children, narrow = true }: { children: React.ReactNode; narrow?: boolean }) {
  const { theme, toggleRed } = useAppearance();
  return (
    <div className="min-h-screen">
      <header className="no-print flex items-center justify-between px-6 py-4">
        <Link href="/" className="flex items-center gap-2 text-lg font-semibold text-ink">
          <Sparkles className="h-5 w-5 text-accent" aria-hidden /> SmartCosmos
        </Link>
        <Button variant="ghost" size="sm" icon={Moon} onClick={toggleRed} aria-pressed={theme === "red"} title="Modo vermelho (R)">
          {theme === "red" ? "Vermelho ligado" : "Modo vermelho"}
        </Button>
      </header>
      <main className={narrow ? "mx-auto max-w-md px-6 pb-12" : "mx-auto max-w-3xl px-6 pb-12"}>{children}</main>
      <footer className="no-print pb-6 text-center text-xs text-ink-faint">
        <Link href="/termos" className="hover:text-accent">Termos de uso</Link> · <Link href="/creditos" className="hover:text-accent">Créditos e licenças</Link>
      </footer>
    </div>
  );
}
