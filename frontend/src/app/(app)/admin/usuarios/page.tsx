"use client";

import { useState } from "react";
import { Search, Users } from "lucide-react";
import { Button, DataTable, EmptyState, ErrorState, Input, PageHeader, Select, SkeletonCard, StatusBadge, useConfirm, useToast } from "@/src/components/ui";
import { useLoad } from "@/src/hooks/useLoad";
import { ApiError, api, json } from "@/src/services/http";
import type { AdminUser, Plan } from "@/src/services/types";
import { useSession } from "@/src/providers/SessionProvider";
import { formatDateTime } from "@/src/utils/format";

export default function AdminUsuariosPage() {
  const { me } = useSession();
  const toast = useToast();
  const confirm = useConfirm();
  const [q, setQ] = useState("");
  const [applied, setApplied] = useState("");
  const { data, error, loading, reload } = useLoad(async () => {
    const [users, plans] = await Promise.all([
      api<{ items: AdminUser[]; total: number }>(`/admin/users?limit=200${applied ? `&q=${encodeURIComponent(applied)}` : ""}`),
      api<Plan[]>("/admin/plans"),
    ]);
    return { users, plans };
  }, [applied]);

  const patch = async (u: AdminUser, body: Record<string, unknown>, ok: string) => {
    try {
      await api(`/admin/users/${u.id}`, { method: "PATCH", body: json(body) });
      toast.success(ok);
      reload();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Não foi possível salvar.");
    }
  };

  const toggleActive = async (u: AdminUser) => {
    if (u.is_active && !(await confirm({ title: "Desativar acesso", text: `${u.name} não conseguirá mais entrar. Os dados são mantidos.`, confirmLabel: "Desativar", danger: true }))) return;
    patch(u, { is_active: !u.is_active }, u.is_active ? "Acesso desativado." : "Acesso reativado.");
  };

  return (
    <>
      <PageHeader title="Usuários" subtitle="Plano, acesso e administradores. Toda alteração fica na auditoria." />
      <form
        className="mb-4 flex max-w-xl gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          setApplied(q.trim());
        }}
      >
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Nome ou e-mail" aria-label="Buscar usuário" />
        <Button type="submit" variant="secondary" icon={Search}>
          Buscar
        </Button>
      </form>
      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : loading || !data ? (
        <SkeletonCard lines={6} />
      ) : data.users.items.length === 0 ? (
        <EmptyState icon={Users} title="Nenhum usuário encontrado" help="admin/usuarios-e-planos" />
      ) : (
        <>
          <p className="mb-2 text-sm text-ink-muted">{data.users.total} usuário(s)</p>
          <DataTable
            rows={data.users.items}
            rowKey={(u) => u.id}
            columns={[
              {
                key: "name",
                header: "Usuário",
                render: (u) => (
                  <div>
                    <p className="font-medium">
                      {u.name} {u.id === me?.id && <StatusBadge tone="accent">você</StatusBadge>}
                    </p>
                    <p className="text-xs text-ink-muted">{u.email}</p>
                  </div>
                ),
              },
              {
                key: "plan",
                header: "Plano",
                render: (u) => (
                  <Select value={u.plan_code} onChange={(e) => patch(u, { plan_code: e.target.value }, "Plano alterado.")} aria-label={`Plano de ${u.name}`} className="min-w-32">
                    {data.plans.map((p) => (
                      <option key={p.code} value={p.code}>
                        {p.name}
                      </option>
                    ))}
                  </Select>
                ),
              },
              {
                key: "status",
                header: "Situação",
                render: (u) => (
                  <div className="flex flex-wrap gap-1">
                    <StatusBadge tone={u.is_active ? "success" : "neutral"}>{u.is_active ? "Ativo" : "Desativado"}</StatusBadge>
                    {u.is_superadmin && <StatusBadge tone="accent">Administrador</StatusBadge>}
                  </div>
                ),
              },
              { key: "login", header: "Último acesso", render: (u) => <span className="text-ink-muted">{formatDateTime(u.last_login_at)}</span> },
              {
                key: "actions",
                header: "",
                className: "text-right",
                render: (u) =>
                  u.id === me?.id ? null : (
                    <div className="flex justify-end gap-1">
                      <Button size="sm" variant="ghost" onClick={() => patch(u, { is_superadmin: !u.is_superadmin }, u.is_superadmin ? "Administrador removido." : "Agora é administrador.")}>
                        {u.is_superadmin ? "Tirar admin" : "Tornar admin"}
                      </Button>
                      <Button size="sm" variant={u.is_active ? "danger" : "secondary"} onClick={() => toggleActive(u)}>
                        {u.is_active ? "Desativar" : "Reativar"}
                      </Button>
                    </div>
                  ),
              },
            ]}
          />
        </>
      )}
    </>
  );
}
