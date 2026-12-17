"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { LogIn } from "lucide-react";
import { Banner, Button, Card, Field, Input } from "@/src/components/ui";
import { PublicShell } from "@/src/components/shell/PublicShell";
import { ApiError, api, json } from "@/src/services/http";
import type { Meta } from "@/src/services/types";
import { useSession } from "@/src/providers/SessionProvider";

function nextUrl() {
  const n = new URLSearchParams(window.location.search).get("next");
  return n && n.startsWith("/") && !n.startsWith("//") ? n : "/";
}

export default function LoginPage() {
  const { signIn, status } = useSession();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [meta, setMeta] = useState<Meta | null>(null);

  useEffect(() => {
    if (status === "authenticated") router.replace(nextUrl());
  }, [status, router]);

  useEffect(() => {
    api<Meta>("/meta").then(setMeta).catch(() => undefined);
  }, []);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const out = await api<{ access_token: string }>("/auth/login", { method: "POST", body: json({ email, password }) });
      await signIn(out.access_token);
      router.replace(nextUrl());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível entrar.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <PublicShell>
      <Card className="mt-8 space-y-5">
        <div>
          <h1 className="text-xl font-semibold text-ink">Entrar</h1>
          <p className="text-sm text-ink-muted">Planeje, fotografe, empilhe e aprenda com o céu.</p>
        </div>
        {error && <Banner tone="danger">{error}</Banner>}
        <form onSubmit={submit} className="space-y-4">
          <Field label="E-mail">
            <Input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoFocus />
          </Field>
          <Field label="Senha">
            <Input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <Button type="submit" icon={LogIn} loading={loading} className="w-full">
            Entrar
          </Button>
        </form>
        {meta?.registration_open !== false && (
          <p className="text-center text-sm text-ink-muted">
            Ainda não tem conta?{" "}
            <Link href="/cadastro" className="text-accent hover:underline">
              Criar conta
            </Link>
          </p>
        )}
      </Card>
    </PublicShell>
  );
}
