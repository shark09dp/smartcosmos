import { adminManifest } from "./admin/manifest";
import { coreManifest } from "./core/manifest";
import type { ModuleManifest } from "./types";

/** Todos os módulos. Novo módulo = nova pasta + 1 linha aqui. */
export const MODULES: ModuleManifest[] = [coreManifest, adminManifest];

export function visibleModules(isSuperadmin: boolean): ModuleManifest[] {
  return MODULES.filter((m) => !m.adminOnly || isSuperadmin);
}
