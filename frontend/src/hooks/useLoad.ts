"use client";

import { useCallback, useEffect, useRef, useState } from "react";

/** Carrega dados com estados de carregando/erro e `reload`. Recarrega quando `deps` (valores simples) mudam. */
export function useLoad<T>(loader: () => Promise<T>, deps: (string | number | boolean | null)[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const loaderRef = useRef(loader);
  useEffect(() => {
    loaderRef.current = loader;
  });
  const key = JSON.stringify(deps);

  const reload = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await loaderRef.current());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Erro ao carregar.");
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `key` resume as dependências do chamador
  }, [key]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- carga inicial e ao mudar as dependências
    reload();
  }, [reload]);

  return { data, error, loading, reload, setData };
}
