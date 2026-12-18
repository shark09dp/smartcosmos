"use client";

import { useEffect, useRef } from "react";

/** Chama `fn` a cada `ms` enquanto `active` for verdadeiro (análise de frames, jobs na fila). Para com a aba oculta. */
export function usePoll(fn: () => void, active: boolean, ms = 3000) {
  const ref = useRef(fn);
  useEffect(() => {
    ref.current = fn;
  });
  useEffect(() => {
    if (!active) return;
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") ref.current();
    }, ms);
    return () => window.clearInterval(id);
  }, [active, ms]);
}
