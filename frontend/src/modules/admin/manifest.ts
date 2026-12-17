import { Activity, Bot, Layers, Users } from "lucide-react";
import type { ModuleManifest } from "../types";
import { help } from "./help";

export const adminManifest: ModuleManifest = {
  key: "admin",
  label: "Administração",
  adminOnly: true,
  nav: [
    {
      label: "Administração",
      items: [
        { label: "Usuários", href: "/admin/usuarios", icon: Users },
        { label: "Planos e cotas", href: "/admin/planos", icon: Layers },
        { label: "Provedores de IA", href: "/admin/ia", icon: Bot },
        { label: "Sistema e filas", href: "/admin/sistema", icon: Activity },
      ],
    },
  ],
  help,
};
