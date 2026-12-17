"use client";

import { useEffect, useMemo, useState } from "react";
import { visibleModules } from "@/src/modules/registry";
import type { HelpBlock, HelpGuide } from "@/src/help/types";
import { useSession } from "@/src/providers/SessionProvider";

/** Guias visíveis para o usuário (os de administração só para o superadmin). */
export function useGuides(): HelpGuide[] {
  const { me } = useSession();
  const admin = !!me?.is_superadmin;
  return useMemo(() => visibleModules(admin).flatMap((m) => m.help).filter((g) => !g.adminOnly || admin), [admin]);
}

const cache = new Map<string, HelpBlock[]>();

/** Corpo do guia, carregado uma vez. */
export function useGuideBody(guide: HelpGuide | undefined): HelpBlock[] | null {
  const key = guide ? `${guide.module}/${guide.slug}` : "";
  const [state, setState] = useState<{ key: string; blocks: HelpBlock[] } | null>(null);
  useEffect(() => {
    if (!guide || cache.has(key)) return;
    let alive = true;
    guide.body().then((m) => {
      cache.set(key, m.default);
      if (alive) setState({ key, blocks: m.default });
    });
    return () => {
      alive = false;
    };
  }, [guide, key]);
  if (!guide) return null;
  return cache.get(key) ?? (state?.key === key ? state.blocks : null);
}
