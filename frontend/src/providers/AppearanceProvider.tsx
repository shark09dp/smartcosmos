"use client";

/** Tema noturno (padrão) e modo vermelho, salvo neste navegador. Tecla R liga/desliga (fora de campos de texto). */
import { createContext, useCallback, useContext, useEffect, useState } from "react";

type Theme = "dark" | "red";
const KEY = "sc-theme";

const Ctx = createContext<{ theme: Theme; toggleRed: () => void } | null>(null);

export function useAppearance() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAppearance fora do AppearanceProvider");
  return ctx;
}

export function isTypingTarget(t: EventTarget | null) {
  const el = t as HTMLElement | null;
  return !!el && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName));
}

export function AppearanceProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<Theme>("dark");

  useEffect(() => {
    // Lido depois da montagem: o HTML do servidor sai no tema padrão e o script do layout já aplicou o salvo.
    const saved = localStorage.getItem(KEY);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- sincroniza com o valor salvo neste navegador
    if (saved === "red") setTheme("red");
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem(KEY, theme);
  }, [theme]);

  const toggleRed = useCallback(() => setTheme((t) => (t === "red" ? "dark" : "red")), []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === "r" && !e.ctrlKey && !e.metaKey && !e.altKey && !isTypingTarget(e.target)) toggleRed();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggleRed]);

  return <Ctx.Provider value={{ theme, toggleRed }}>{children}</Ctx.Provider>;
}

/** Script inline do <head>: aplica o tema salvo antes da pintura (sem piscar branco/claro no modo vermelho). */
export const themeBootScript = `try{if(localStorage.getItem("${KEY}")==="red")document.documentElement.dataset.theme="red"}catch(e){}`;
