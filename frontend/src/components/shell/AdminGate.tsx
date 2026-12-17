"use client";

import { ShieldAlert } from "lucide-react";
import { EmptyState } from "@/src/components/ui";
import { useSession } from "@/src/providers/SessionProvider";

/** Telas de /admin: só para o administrador da plataforma (o backend também barra com 403). */
export function AdminGate({ children }: { children: React.ReactNode }) {
  const { me } = useSession();
  if (!me?.is_superadmin) {
    return <EmptyState icon={ShieldAlert} title="Área do administrador" text="Esta tela é só para o administrador da plataforma." />;
  }
  return <>{children}</>;
}
