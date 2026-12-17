"use client";

/** Telas autenticadas: sem sessão, vai para /login (voltando depois para onde estava). */
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { Loader2 } from "lucide-react";
import { AppShell } from "@/src/components/shell/AppShell";
import { useSession } from "@/src/providers/SessionProvider";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const { status } = useSession();
  const router = useRouter();

  useEffect(() => {
    if (status === "anonymous") {
      const next = window.location.pathname + window.location.search;
      router.replace(`/login${next && next !== "/" ? `?next=${encodeURIComponent(next)}` : ""}`);
    }
  }, [status, router]);

  if (status !== "authenticated") {
    return (
      <div className="flex min-h-screen items-center justify-center text-ink-muted" role="status">
        <Loader2 className="mr-2 h-5 w-5 animate-spin" aria-hidden /> Carregando…
      </div>
    );
  }
  return <AppShell>{children}</AppShell>;
}
