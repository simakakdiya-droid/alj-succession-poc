"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { DataState, PageHeader } from "@/components/common";
import { Card, CardContent } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Roles = {
  roles: { code: string; name: string; description: string; default_scope: string; permissions: Record<string, string> }[];
  all_permissions: string[];
  scopes: string[];
};

export default function RolesPage() {
  const { can } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin-roles"], queryFn: () => api.get<Roles>("/api/admin/roles") });
  const m = useMutation({
    mutationFn: ({ role, perm, scope }: { role: string; perm: string; scope: string | null }) =>
      api.put(`/api/admin/roles/${role}/permissions/${perm}`, { scope }),
    onSuccess: () => {
      toast.success("Permission updated (takes effect on next request)");
      qc.invalidateQueries({ queryKey: ["admin-roles"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const editable = can("users.manage");
  return (
    <>
      <PageHeader
        title="Roles & permissions"
        subtitle="Access matrix from the POC plan (§2.1), enforced by the backend on every request. Scope: GLOBAL · ENTITY (tagged entities) · TEAM (reports) · TEAM_SELF · OWN · ASSIGNED."
      />
      <DataState q={q}>
        {(d) => (
          <Card>
            <CardContent className="overflow-x-auto pt-4">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b">
                    <th className="sticky left-0 bg-card p-2 text-left">Permission</th>
                    {d.roles.map((r) => (
                      <th key={r.code} className="p-2 text-left font-medium" title={r.description}>{r.name}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {d.all_permissions.map((p) => (
                    <tr key={p} className="border-b hover:bg-muted/40">
                      <td className="sticky left-0 bg-card p-2 font-mono">{p}</td>
                      {d.roles.map((r) => {
                        const v = r.permissions[p] ?? "";
                        return (
                          <td key={r.code} className="p-1">
                            {editable ? (
                              <select
                                aria-label={`${r.code} ${p}`}
                                className={`w-full rounded border px-1 py-0.5 ${v ? "bg-emerald-50" : "bg-background text-muted-foreground"}`}
                                value={v}
                                onChange={(e) => m.mutate({ role: r.code, perm: p, scope: e.target.value || null })}
                              >
                                <option value="">—</option>
                                {d.scopes.map((s) => <option key={s}>{s}</option>)}
                              </select>
                            ) : (
                              <span className={v ? "text-emerald-800" : "text-muted-foreground"}>{v || "—"}</span>
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        )}
      </DataState>
    </>
  );
}
