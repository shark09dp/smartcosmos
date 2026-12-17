import type { LucideIcon } from "lucide-react";
import type { HelpGuide } from "@/src/help/types";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  /** Atalho do teclado exibido no menu e na paleta (Ctrl+K). */
  hint?: string;
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

/**
 * Manifesto de um módulo: menu lateral e guias de ajuda. Novo módulo = nova pasta em `modules/` + 1 linha em `registry.ts`.
 * `adminOnly`: o módulo inteiro só aparece para o administrador da plataforma.
 */
export interface ModuleManifest {
  key: string;
  label: string;
  adminOnly?: boolean;
  nav: NavGroup[];
  help: HelpGuide[];
}
