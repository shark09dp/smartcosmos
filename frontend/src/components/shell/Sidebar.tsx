"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Sparkles } from "lucide-react";
import { cn } from "@/src/components/ui";
import { useCurrentTab } from "@/src/hooks/useUrlTab";
import { visibleModules } from "@/src/modules/registry";
import { useSession } from "@/src/providers/SessionProvider";
import { isActive, notifyUrlChange } from "./nav";

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const tab = useCurrentTab();
  const { me } = useSession();
  const modules = visibleModules(!!me?.is_superadmin);

  return (
    <nav aria-label="Menu principal" className="flex h-full flex-col gap-6 overflow-y-auto px-3 py-4">
      <Link href="/" onClick={onNavigate} className="flex items-center gap-2 px-2 text-lg font-semibold text-ink">
        <Sparkles className="h-5 w-5 text-accent" aria-hidden /> SmartCosmos
      </Link>
      {modules.flatMap((m) => m.nav).map((group) => (
        <div key={group.label} className="space-y-1">
          <p className="px-2 text-xs uppercase tracking-wide text-ink-faint">{group.label}</p>
          {group.items.map((item) => {
            const active = isActive(item.href, pathname, tab);
            return (
              <Link
                key={item.href}
                href={item.href}
                data-tour={`nav:${item.href}`}
                aria-current={active ? "page" : undefined}
                onClick={() => {
                  notifyUrlChange();
                  onNavigate?.();
                }}
                className={cn(
                  "flex items-center gap-2 rounded-lg px-2 py-1.5 text-sm transition-colors",
                  active ? "bg-accent-soft text-accent-ink" : "text-ink-muted hover:bg-surface-muted hover:text-ink",
                )}
              >
                <item.icon className="h-4 w-4" aria-hidden />
                {item.label}
              </Link>
            );
          })}
        </div>
      ))}
    </nav>
  );
}
