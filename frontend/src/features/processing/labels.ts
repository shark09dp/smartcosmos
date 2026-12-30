import type { Tone } from "@/src/components/ui";
import type { FrameType, JobKind, JobStatus, Severity } from "@/src/services/types";

export const FRAME_TYPES: { key: FrameType; label: string; hint: string }[] = [
  { key: "light", label: "Lights", hint: "As fotos do céu (o alvo)." },
  { key: "dark", label: "Darks", hint: "Mesma exposição, ISO e temperatura, com a tampa." },
  { key: "flat", label: "Flats", hint: "Tela branca uniforme, sem mexer no foco." },
  { key: "bias", label: "Bias", hint: "Exposição mais rápida possível, com a tampa." },
  { key: "flat_dark", label: "Flat-darks", hint: "Mesma exposição dos flats, com a tampa (no lugar do bias para os flats)." },
];

export const FRAME_TYPE_LABEL: Record<FrameType, string> = { light: "Light", dark: "Dark", flat: "Flat", bias: "Bias", flat_dark: "Flat-dark" };

export const FRAME_STATUS: Record<string, { label: string; tone: Tone }> = {
  uploaded: { label: "Na fila", tone: "neutral" },
  analyzing: { label: "Analisando", tone: "info" },
  ready: { label: "Pronto", tone: "success" },
  failed: { label: "Ilegível", tone: "danger" },
  archived: { label: "Original apagado", tone: "neutral" },
};

export const SEVERITY_TONE: Record<Severity, Tone> = { danger: "danger", warning: "warning", info: "info" };

export const JOB_STATUS: Record<JobStatus, { label: string; tone: Tone }> = {
  queued: { label: "Na fila", tone: "neutral" },
  running: { label: "Processando", tone: "info" },
  done: { label: "Concluído", tone: "success" },
  failed: { label: "Falhou", tone: "danger" },
  cancelled: { label: "Cancelado", tone: "neutral" },
};

export const JOB_KIND: Record<JobKind, string> = {
  stack: "Empilhamento",
  process_preview: "Prévia do tratamento",
  process: "Versão final",
  copilot: "Relatório do Copiloto",
  analysis: "Análise da imagem",
  treatment_ai: "Explicação do tratamento",
  night_copilot: "Copiloto da noite",
  photo_review: "Avaliação visual da IA",
  creative: "Peça criativa",
};

/** Vídeos de planeta ou Lua (o resto dos formatos é foto). */
export const VIDEO_EXTS = ["ser", "avi", "mp4", "mov"];

/** Ajustes que o tratamento da Lua usa, com o nome que faz sentido nela. */
export const LUNAR_LABEL = { deconvolution: "Nitidez das crateras", stretch: "Brilho", saturation: "Cor mineral do solo" } as const;

export const PLANET_LABEL = { deconvolution: "Nitidez dos detalhes", stretch: "Brilho", saturation: "Cor do planeta" } as const;

export const PROBLEM_TONE: Record<string, Tone> = { danger: "danger", warning: "warning", info: "info", success: "success" };

/** Nome legível de cada parâmetro do tratamento (motivos da recomendação). */
export const PARAM_LABEL: Record<string, string> = {
  preset: "Preset",
  stretch: "Brilho",
  gradient: "Gradiente",
  gradient_strength: "Força do gradiente",
  color_calibration: "Calibração de cor",
  scnr: "Remoção do verde (SCNR)",
  deconvolution: "Deconvolução",
  denoise: "Método de redução de ruído",
  denoise_strength: "Força da redução de ruído",
  star_reduction: "Redução de estrelas",
  hdr: "HDR (núcleos)",
  local_contrast: "Contraste local",
};

export const FORMAT_LABEL: Record<string, string> = {
  jpg: "JPG (para compartilhar)",
  png: "PNG 16 bits",
  tiff: "TIFF 16 bits (para editar)",
  fits: "FITS 32 bits (dado científico)",
};

export const isActive = (s: JobStatus) => s === "queued" || s === "running";

export function seconds(s: number | null | undefined): string {
  if (s == null) return "—";
  if (s < 1) return `${s.toFixed(2)} s`;
  if (s < 60) return `${Number.isInteger(s) ? s : s.toFixed(1)} s`;
  const m = Math.floor(s / 60);
  const r = Math.round(s % 60);
  return r ? `${m} min ${r} s` : `${m} min`;
}

/** Exposição como na câmera: 1/80 s, 30 s. */
export function exposure(s: number | null | undefined): string {
  if (!s) return "—";
  return s < 0.4 ? `1/${Math.round(1 / s)} s` : seconds(s);
}
