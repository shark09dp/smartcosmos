"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { UserPlus } from "lucide-react";
import { Banner, Button, Card, Field, Input } from "@/src/components/ui";
import { PublicShell } from "@/src/components/shell/PublicShell";
import { ApiError, api, json } from "@/src/services/http";
import { useSession } from "@/src/providers/SessionProvider";

export default function CadastroPage() {
  const { signIn } = useSession();
  const router = useRouter();
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [adult, setAdult] = useState(false);
  const [terms, setTerms] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const out = await api<{ access_token: string }>("/auth/register", {
        method: "POST",
        body: json({ ...form, age_confirmed_18: adult, accept_terms: terms }),
      });
      await signIn(out.access_token);
      router.replace("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível criar a conta.");
    } finally {
      setLoading(false);
    }
  };

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [k]: e.target.value }));

  return (
    <PublicShell>
      <Card className="mt-8 space-y-5">
        <div>
          <h1 className="text-xl font-semibold text-ink">Criar conta</h1>
          <p className="text-sm text-ink-muted">Grátis para começar. Você pode mudar de plano depois.</p>
        </div>
        {error && <Banner tone="danger">{error}</Banner>}
        <form onSubmit={submit} className="space-y-4">
          <Field label="Nome">
            <Input required minLength={2} autoComplete="name" value={form.name} onChange={set("name")} autoFocus />
          </Field>
          <Field label="E-mail">
            <Input type="email" required autoComplete="email" value={form.email} onChange={set("email")} />
          </Field>
          <Field label="Senha" hint="Pelo menos 8 caracteres, com letras e números.">
            <Input type="password" required minLength={8} autoComplete="new-password" value={form.password} onChange={set("password")} />
          </Field>
          <label className="flex items-start gap-2 text-sm text-ink-muted">
            <input type="checkbox" checked={adult} onChange={(e) => setAdult(e.target.checked)} className="mt-1 accent-[var(--accent)]" required />
            Declaro que tenho 18 anos ou mais.
          </label>
          <label className="flex items-start gap-2 text-sm text-ink-muted">
            <input type="checkbox" checked={terms} onChange={(e) => setTerms(e.target.checked)} className="mt-1 accent-[var(--accent)]" required />
            <span>
              Li e aceito os{" "}
              <Link href="/termos" target="_blank" className="text-accent hover:underline">
                termos de uso
              </Link>
              .
            </span>
          </label>
          <Button type="submit" icon={UserPlus} loading={loading} className="w-full" disabled={!adult || !terms}>
            Criar conta
          </Button>
        </form>
        <p className="text-center text-sm text-ink-muted">
          Já tem conta?{" "}
          <Link href="/login" className="text-accent hover:underline">
            Entrar
          </Link>
        </p>
      </Card>
    </PublicShell>
  );
}
