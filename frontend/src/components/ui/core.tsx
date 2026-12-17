"use client";

/**
 * Design system (componentes base). Só tokens semânticos (globals.css): nada de cor solta, senão o modo vermelho quebra.
 * Proibido confirm()/alert(): use useConfirm/useToast (overlays.tsx).
 */
import Link from "next/link";
import { forwardRef } from "react";
import type { LucideIcon } from "lucide-react";
import { ArrowLeft, HelpCircle, Loader2 } from "lucide-react";
import { openHelp } from "@/src/help/events";

export const cn = (...parts: (string | false | null | undefined)[]) => parts.filter(Boolean).join(" ");

type Variant = "primary" | "secondary" | "ghost" | "danger";
const variants: Record<Variant, string> = {
  primary: "bg-accent text-on-accent hover:bg-accent-strong",
  secondary: "border border-line bg-surface-muted text-ink hover:border-accent",
  ghost: "text-ink-muted hover:bg-surface-muted hover:text-ink",
  danger: "bg-danger-soft text-danger-ink border border-danger hover:bg-danger hover:text-on-accent",
};

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: "sm" | "md";
  loading?: boolean;
  icon?: LucideIcon;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "primary", size = "md", loading, icon: Icon, className, children, disabled, ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      disabled={disabled || loading}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-50",
        size === "sm" ? "h-8 px-3 text-sm" : "h-10 px-4 text-sm",
        variants[variant],
        className,
      )}
      {...rest}
    >
      {loading ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : Icon ? <Icon className="h-4 w-4" aria-hidden /> : null}
      {children}
    </button>
  );
});

export function ButtonLink({ href, variant = "secondary", icon: Icon, children, className }: { href: string; variant?: Variant; icon?: LucideIcon; children: React.ReactNode; className?: string }) {
  return (
    <Link href={href} className={cn("inline-flex h-10 items-center gap-2 rounded-lg px-4 text-sm font-medium transition-colors", variants[variant], className)}>
      {Icon && <Icon className="h-4 w-4" aria-hidden />}
      {children}
    </Link>
  );
}

export const controlCls =
  "w-full rounded-lg border border-line bg-surface-muted px-3 py-2 text-sm text-ink placeholder:text-ink-faint focus:border-accent focus:outline-none disabled:opacity-60";

export const Input = forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement> & { invalid?: boolean }>(function Input(
  { className, invalid, ...rest },
  ref,
) {
  return <input ref={ref} aria-invalid={invalid || undefined} className={cn(controlCls, invalid && "border-danger", className)} {...rest} />;
});

export const Select = forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(function Select({ className, ...rest }, ref) {
  return <select ref={ref} className={cn(controlCls, className)} {...rest} />;
});

export const Textarea = forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea({ className, ...rest }, ref) {
  return <textarea ref={ref} className={cn(controlCls, className)} {...rest} />;
});

/** Campo com rótulo, dica, erro e "?" que abre o guia na ajuda (sem sair da tela). */
export function Field({
  label,
  hint,
  error,
  help,
  children,
  className,
}: {
  label: string;
  hint?: string;
  error?: string;
  help?: { text: string; guide?: string };
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <label className={cn("block space-y-1", className)}>
      <span className="flex items-center gap-1 text-sm font-medium text-ink">
        {label}
        {help && (
          <button
            type="button"
            title={help.text}
            aria-label={`Ajuda: ${help.text}`}
            onClick={(e) => {
              e.preventDefault();
              if (help.guide) openHelp(help.guide);
            }}
            className="text-ink-faint hover:text-accent"
          >
            <HelpCircle className="h-3.5 w-3.5" aria-hidden />
          </button>
        )}
      </span>
      {children}
      {error ? <span className="block text-xs text-danger">{error}</span> : hint ? <span className="block text-xs text-ink-faint">{hint}</span> : null}
    </label>
  );
}

export function Card({ className, children, ...rest }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn("rounded-xl border border-line bg-surface p-5", className)} {...rest}>
      {children}
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
  back,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  back?: { label: string; href: string };
}) {
  return (
    <header className="mb-6 space-y-2">
      {back && (
        <Link href={back.href} className="inline-flex items-center gap-1 text-sm text-ink-muted hover:text-accent">
          <ArrowLeft className="h-4 w-4" aria-hidden /> {back.label}
        </Link>
      )}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">{title}</h1>
          {subtitle && <p className="mt-1 max-w-3xl text-sm text-ink-muted">{subtitle}</p>}
        </div>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </div>
    </header>
  );
}

export type Tone = "success" | "warning" | "danger" | "info" | "neutral" | "accent";
const tones: Record<Tone, string> = {
  success: "bg-success-soft text-success-ink",
  warning: "bg-warning-soft text-warning-ink",
  danger: "bg-danger-soft text-danger-ink",
  info: "bg-info-soft text-info-ink",
  neutral: "bg-neutral-soft text-neutral-ink",
  accent: "bg-accent-soft text-accent-ink",
};

export function StatusBadge({ tone = "neutral", children }: { tone?: Tone; children: React.ReactNode }) {
  return <span className={cn("inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium", tones[tone])}>{children}</span>;
}

export function Banner({ tone = "info", title, children, action }: { tone?: Tone; title?: string; children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div role="status" className={cn("flex flex-wrap items-start justify-between gap-3 rounded-xl px-4 py-3 text-sm", tones[tone])}>
      <div>
        {title && <p className="font-semibold">{title}</p>}
        <div>{children}</div>
      </div>
      {action}
    </div>
  );
}

export function KpiCard({ label, value, hint, icon: Icon, tone = "accent" }: { label: string; value: React.ReactNode; hint?: string; icon?: LucideIcon; tone?: Tone }) {
  return (
    <Card className="flex items-start gap-3">
      {Icon && (
        <span className={cn("rounded-lg p-2", tones[tone])}>
          <Icon className="h-5 w-5" aria-hidden />
        </span>
      )}
      <div>
        <p className="text-xs uppercase tracking-wide text-ink-faint">{label}</p>
        <p className="text-xl font-semibold text-ink">{value}</p>
        {hint && <p className="text-xs text-ink-muted">{hint}</p>}
      </div>
    </Card>
  );
}

export function ProgressBar({ value, max, tone }: { value: number; max: number | null; tone?: Tone }) {
  const pct = max ? Math.min(100, (value / max) * 100) : 0;
  const auto: Tone = pct >= 90 ? "danger" : pct >= 70 ? "warning" : "success";
  const fill = { success: "bg-success", warning: "bg-warning", danger: "bg-danger", info: "bg-info", neutral: "bg-ink-faint", accent: "bg-accent" }[tone ?? auto];
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-surface-muted" role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
      {max !== null && <div className={cn("h-full rounded-full", fill)} style={{ width: `${pct}%` }} />}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-lg bg-surface-muted", className)} />;
}

export function SkeletonCard({ lines = 3 }: { lines?: number }) {
  return (
    <Card className="space-y-3">
      {Array.from({ length: lines }).map((_, i) => (
        <Skeleton key={i} className={cn("h-4", i === 0 ? "w-1/3" : "w-full")} />
      ))}
    </Card>
  );
}

/** Lista vazia: diz o que fazer a seguir e, com `help`, oferece "Ver como funciona" (abre o guia no painel). */
export function EmptyState({
  icon: Icon,
  title,
  text,
  action,
  help,
}: {
  icon?: LucideIcon;
  title: string;
  text?: string;
  action?: React.ReactNode;
  help?: string;
}) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-line px-6 py-10 text-center">
      {Icon && <Icon className="h-8 w-8 text-ink-faint" aria-hidden />}
      <p className="font-medium text-ink">{title}</p>
      {text && <p className="max-w-md text-sm text-ink-muted">{text}</p>}
      <div className="flex flex-wrap justify-center gap-2">
        {action}
        {help && (
          <Button variant="ghost" size="sm" icon={HelpCircle} onClick={() => openHelp(help)}>
            Ver como funciona
          </Button>
        )}
      </div>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Banner tone="danger" title="Não foi possível carregar" action={onRetry && <Button size="sm" variant="secondary" onClick={onRetry}>Tentar de novo</Button>}>
      {message}
    </Banner>
  );
}
