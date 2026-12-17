import { CalendarClock, CalendarDays, GraduationCap, MapPin } from "lucide-react";
import type { ModuleManifest } from "../types";
import { help } from "./help";

/** Fase 2: calendário astronômico, planejador de sessões, locais e tutoriais. */
export const ceuManifest: ModuleManifest = {
  key: "ceu",
  label: "Planejar",
  nav: [
    {
      label: "Planejar",
      items: [
        { label: "Calendário", href: "/calendario", icon: CalendarDays },
        { label: "Planejador", href: "/planejador", icon: CalendarClock },
        { label: "Locais", href: "/locais", icon: MapPin },
        { label: "Tutoriais", href: "/tutoriais", icon: GraduationCap },
      ],
    },
  ],
  help,
};
