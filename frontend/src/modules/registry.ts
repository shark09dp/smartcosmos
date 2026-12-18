import { adminManifest } from "./admin/manifest";
import { ceuManifest } from "./ceu/manifest";
import { coreManifest } from "./core/manifest";
import { processarManifest } from "./processar/manifest";
import type { ModuleManifest } from "./types";

/** Todos os módulos. Novo módulo = nova pasta + 1 linha aqui. */
export const MODULES: ModuleManifest[] = [coreManifest, ceuManifest, processarManifest, adminManifest];

export function visibleModules(isSuperadmin: boolean): ModuleManifest[] {
  return MODULES.filter((m) => !m.adminOnly || isSuperadmin);
}
