"use client";

/** Moldura das telas autenticadas: menu lateral, barra do topo (busca, ajuda, modo vermelho, conta), ⌘K e ajuda. */
import { useState } from "react";
import { HelpCircle, LogOut, Menu, Moon, Search, X } from "lucide-react";
import { Button, cn } from "@/src/components/ui";
import { FirstRunTour } from "@/src/components/help/FirstRunTour";
import { HelpDrawer } from "@/src/components/help/HelpDrawer";
import { openHelp } from "@/src/help/events";
import { useAppearance } from "@/src/providers/AppearanceProvider";
import { useSession } from "@/src/providers/SessionProvider";
import { CommandPalette } from "./CommandPalette";
import { NotificationBell } from "./NotificationBell";
import { Sidebar } from "./Sidebar";

export function AppShell({ children }: { children: React.ReactNode }) {
  const { me, signOut } = useSession();
  const { theme, toggleRed } = useAppearance();
  const [mobileOpen, setMobileOpen] = useState(false);

  const openPalette = () => window.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true }));

  return (
    <div className="flex min-h-screen">
      <aside className="no-print hidden w-60 shrink-0 border-r border-line bg-surface md:block">
        <div className="sticky top-0 h-screen">
          <Sidebar />
        </div>
      </aside>
      {mobileOpen && (
        <div className="no-print fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-[var(--overlay)]" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 border-r border-line bg-surface">
            <button onClick={() => setMobileOpen(false)} aria-label="Fechar menu" className="absolute top-4 right-3 text-ink-muted">
              <X className="h-5 w-5" aria-hidden />
            </button>
            <Sidebar onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print sticky top-0 z-30 flex h-14 items-center gap-2 border-b border-line bg-background/90 px-4 backdrop-blur">
          <button className="text-ink-muted md:hidden" onClick={() => setMobileOpen(true)} aria-label="Abrir menu">
            <Menu className="h-5 w-5" aria-hidden />
          </button>
          <button
            onClick={openPalette}
            className="flex h-9 flex-1 items-center gap-2 rounded-lg border border-line bg-surface px-3 text-sm text-ink-faint hover:border-accent sm:max-w-sm"
          >
            <Search className="h-4 w-4" aria-hidden />
            <span className="flex-1 text-left">Buscar…</span>
            <kbd className="hidden rounded border border-line px-1.5 text-xs sm:inline">Ctrl K</kbd>
          </button>
          <div className="ml-auto flex items-center gap-1">
            <NotificationBell />
            <Button variant="ghost" size="sm" icon={HelpCircle} onClick={() => openHelp()} aria-label="Ajuda (F1)" title="Ajuda (F1)" />
            <Button
              variant="ghost"
              size="sm"
              icon={Moon}
              onClick={toggleRed}
              aria-pressed={theme === "red"}
              title="Modo vermelho (R)"
              className={cn(theme === "red" && "bg-accent-soft text-accent-ink")}
            >
              <span className="hidden sm:inline">{theme === "red" ? "Vermelho ligado" : "Modo vermelho"}</span>
            </Button>
            <span className="hidden px-2 text-sm text-ink-muted lg:inline">{me?.name}</span>
            <Button variant="ghost" size="sm" icon={LogOut} onClick={signOut} aria-label="Sair" title="Sair" />
          </div>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6">{children}</main>
      </div>
      <CommandPalette />
      <HelpDrawer />
      <FirstRunTour />
    </div>
  );
}
