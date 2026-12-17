import { BookOpen, Calculator, Gauge, Home, Telescope } from "lucide-react";
import type { ModuleManifest } from "../types";
import { help } from "./help";

export const coreManifest: ModuleManifest = {
  key: "core",
  label: "SmartCosmos",
  nav: [
    {
      label: "Céu & equipamento",
      items: [
        { label: "Início", href: "/", icon: Home, hint: "G I" },
        { label: "Equipamentos", href: "/equipamentos", icon: Telescope, hint: "G E" },
        { label: "Calculadora de exposição", href: "/equipamentos?tab=calculadora", icon: Calculator },
      ],
    },
    {
      label: "Conta",
      items: [
        { label: "Plano e uso", href: "/conta", icon: Gauge },
        { label: "Ajuda", href: "/ajuda", icon: BookOpen, hint: "F1" },
      ],
    },
  ],
  help,
};
