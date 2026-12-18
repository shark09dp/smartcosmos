import { Images } from "lucide-react";
import type { ModuleManifest } from "../types";
import { help } from "./help";

/** Fases 3 e 4: envio de frames, diagnóstico, empilhamento, tratamento "Auto-Cosmos" e Copiloto IA. */
export const processarManifest: ModuleManifest = {
  key: "processar",
  label: "Processar",
  nav: [
    {
      label: "Processar",
      items: [{ label: "Processar fotos", href: "/processar", icon: Images }],
    },
  ],
  help,
};
