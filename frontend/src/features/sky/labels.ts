import { CalendarDays, CircleDot, Moon, Orbit, Sparkles, Sun, SunDim, Telescope, type LucideIcon } from "lucide-react";
import type { Tone } from "@/src/components/ui/core";
import type { EventKind, NightProfile, Recommendation } from "@/src/services/types";

export const RATING: Record<NightProfile["rating"], { label: string; tone: Tone }> = {
  excelente: { label: "Noite excelente", tone: "success" },
  boa: { label: "Noite boa", tone: "info" },
  regular: { label: "Noite regular", tone: "warning" },
  ruim: { label: "Noite ruim para céu profundo", tone: "danger" },
};

export const EVENT_KIND: Record<EventKind, { label: string; icon: LucideIcon }> = {
  moon_phase: { label: "Fase da Lua", icon: Moon },
  season: { label: "Estação do ano", icon: CalendarDays },
  opposition: { label: "Oposição de planeta", icon: Orbit },
  elongation: { label: "Elongação", icon: SunDim },
  conjunction: { label: "Conjunção", icon: CircleDot },
  eclipse_solar: { label: "Eclipse solar", icon: Sun },
  eclipse_lunar: { label: "Eclipse lunar", icon: Moon },
  meteor_shower: { label: "Chuva de meteoros", icon: Sparkles },
};

export const KIND_FILTERS: { id: string; label: string; kinds: EventKind[] }[] = [
  { id: "destaques", label: "Destaques", kinds: [] },
  { id: "meteoros", label: "Chuvas de meteoros", kinds: ["meteor_shower"] },
  { id: "eclipses", label: "Eclipses", kinds: ["eclipse_solar", "eclipse_lunar"] },
  { id: "lua", label: "Lua", kinds: ["moon_phase"] },
  { id: "planetas", label: "Planetas", kinds: ["opposition", "conjunction", "elongation"] },
  { id: "todos", label: "Tudo", kinds: [] },
];

export const IMPORTANCE_TONE: Record<number, Tone> = { 3: "accent", 2: "info", 1: "neutral" };

export const MODE: Record<Recommendation["mode"], { label: string; icon: LucideIcon }> = {
  landscape: { label: "Paisagem com Via Láctea", icon: Sparkles },
  deep_sky: { label: "Céu profundo", icon: Telescope },
  moon: { label: "Lua", icon: Moon },
  planet: { label: "Planeta", icon: Orbit },
};

export const DIFFICULTY: Record<string, string> = { iniciante: "Iniciante", intermediario: "Intermediário", avancado: "Avançado", personalizado: "Meu alvo" };

export const STATUS: Record<string, { label: string; tone: Tone }> = {
  planned: { label: "Planejada", tone: "info" },
  done: { label: "Realizada", tone: "success" },
  cancelled: { label: "Cancelada", tone: "neutral" },
};

export const BORTLE_HINT =
  "Escala de Bortle: 1 = céu de deserto, 4 = rural, 6 = subúrbio, 8-9 = centro de cidade. Na dúvida, deixe em branco.";
