"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { DataState, Field, inputCls, PageHeader, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useOrg } from "@/lib/hooks";
import { ROLE_LABELS } from "@/lib/types";

type U = { id: number; email: string; full_name: string; is_active: boolean; employee_id: number | null; roles: string[]; entity_ids: number[]; last_login_at: string | null };

export default function UsersPage() {
  const { can } = useAuth();
  const org = useOrg();
  const q = useQuery({ queryKey: ["admin-users"], queryFn: () => api.get<U[]>("/api/admin/users") });
  const [edit, setEdit] = useState<U | "new" | null>(null);
  const entName = (id: number) => org.entities.find((e) => e.id === id)?.code ?? id;
  return (
    <>
      <PageHeader
        title="Users"
        subtitle="Local test logins with roles and entity tags. Production would map ALJ SSO groups to roles and entities."
        actions={can("users.manage") && <Button size="sm" onClick={() => setEdit("new")}><Plus className="size-4" /> New user</Button>}
      />
      <Card>
        <CardContent className="overflow-x-auto pt-4">
          <DataState q={q}>
            {(rows) => (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Name</TableHead>
                    <TableHead>Roles</TableHead>
                    <TableHead>Entities</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Last login</TableHead>
                    <TableHead />
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {rows.map((u) => (
                    <TableRow key={u.id}>
                      <TableCell>
                        <div className="font-medium">{u.full_name}</div>
                        <div className="text-xs text-muted-foreground">{u.email}</div>
                      </TableCell>
                      <TableCell className="text-xs">{u.roles.map((r) => ROLE_LABELS[r] ?? r).join(", ")}</TableCell>
                      <TableCell className="text-xs">{u.entity_ids.map(entName).join(", ") || "—"}</TableCell>
                      <TableCell><StatusBadge value={u.is_active ? "ACTIVE" : "REJECTED"} label={u.is_active ? "Active" : "Inactive"} /></TableCell>
                      <TableCell className="text-xs">{u.last_login_at ? new Date(u.last_login_at).toLocaleString() : "never"}</TableCell>
                      <TableCell>{can("users.manage") && <Button size="sm" variant="outline" onClick={() => setEdit(u)}>Edit</Button>}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </DataState>
        </CardContent>
      </Card>
      {edit && <UserDialog user={edit === "new" ? null : edit} onClose={() => setEdit(null)} />}
    </>
  );
}

function UserDialog({ user, onClose }: { user: U | null; onClose: () => void }) {
  const org = useOrg();
  const qc = useQueryClient();
  const [f, setF] = useState({
    email: user?.email ?? "",
    full_name: user?.full_name ?? "",
    password: "",
    roles: user?.roles ?? [],
    entity_ids: user?.entity_ids ?? [],
    employee_id: user?.employee_id ? String(user.employee_id) : "",
    is_active: user?.is_active ?? true,
    assigned: "",
  });
  const assigned = useQuery({
    queryKey: ["assign", user?.id],
    queryFn: () => api.get<number[]>(`/api/admin/users/${user!.id}/assignments`),
    enabled: !!user && user.roles.includes("ASSESSOR"),
  });
  const toggle = <T,>(arr: T[], v: T) => (arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v]);
  const m = useMutation({
    mutationFn: () => {
      const body = {
        email: f.email, full_name: f.full_name, password: f.password || null, roles: f.roles, entity_ids: f.entity_ids,
        employee_id: f.employee_id ? Number(f.employee_id) : null, is_active: f.is_active,
        assigned_employee_ids: (f.assigned || (assigned.data ?? []).join(",")).split(",").map((s) => Number(s.trim())).filter(Boolean),
      };
      return user ? api.put(`/api/admin/users/${user.id}`, body) : api.post("/api/admin/users", body);
    },
    onSuccess: () => {
      toast.success("User saved");
      qc.invalidateQueries({ queryKey: ["admin-users"] });
      onClose();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader><DialogTitle>{user ? "Edit user" : "New user"}</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Full name"><input className={inputCls} value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
          <Field label="Email"><input className={inputCls} value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
          <Field label={user ? "New password (leave blank to keep)" : "Password"} hint="At least 10 characters">
            <input className={inputCls} type="password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} autoComplete="new-password" />
          </Field>
          <Field label="Linked employee id (optional)"><input className={inputCls} value={f.employee_id} onChange={(e) => setF({ ...f, employee_id: e.target.value })} /></Field>
          <fieldset className="grid gap-1 text-sm">
            <legend className="font-medium">Roles</legend>
            <div className="grid grid-cols-2 gap-1">
              {Object.entries(ROLE_LABELS).map(([code, label]) => (
                <label key={code} className="flex items-center gap-2">
                  <input type="checkbox" checked={f.roles.includes(code)} onChange={() => setF({ ...f, roles: toggle(f.roles, code) })} /> {label}
                </label>
              ))}
            </div>
          </fieldset>
          <fieldset className="grid gap-1 text-sm">
            <legend className="font-medium">Entities (scope for HRBP / Executive Reviewer)</legend>
            <div className="grid grid-cols-2 gap-1">
              {org.entities.map((e) => (
                <label key={e.id} className="flex items-center gap-2">
                  <input type="checkbox" checked={f.entity_ids.includes(e.id)} onChange={() => setF({ ...f, entity_ids: toggle(f.entity_ids, e.id) })} /> {e.name}
                </label>
              ))}
            </div>
          </fieldset>
          {f.roles.includes("ASSESSOR") && (
            <Field label="Assigned employee ids (comma separated)" hint={assigned.data ? `Current: ${assigned.data.join(", ")}` : undefined}>
              <input className={inputCls} value={f.assigned} onChange={(e) => setF({ ...f, assigned: e.target.value })} />
            </Field>
          )}
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={f.is_active} onChange={(e) => setF({ ...f, is_active: e.target.checked })} /> Active
          </label>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={onClose}>Cancel</Button>
            <Button disabled={m.isPending || !f.roles.length} onClick={() => m.mutate()}>{m.isPending ? "Saving…" : "Save"}</Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
