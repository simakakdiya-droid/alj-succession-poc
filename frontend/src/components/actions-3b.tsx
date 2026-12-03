"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { AISuggestionPanel } from "@/components/ai-panel";
import { DataState, Field, inputCls, NativeSelect, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage, qs } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Action3B } from "@/lib/module-types";
import type { AISuggestion } from "@/lib/types";

const TYPE_HELP: Record<string, string> = { BUILD: "Develop internally (IDP)", BUY: "Hire externally", BORROW: "Interim / temporary resourcing" };

export function ActionsTable({ rows, onChange }: { rows: Action3B[]; onChange: () => void }) {
  const m = useMutation({
    mutationFn: ({ id, path, body }: { id: number; path: string; body: Record<string, unknown> }) =>
      path === "update" ? api.put(`/api/actions/${id}`, body) : api.post(`/api/actions/${id}/${path}`, body),
    onSuccess: () => { toast.success("Saved"); onChange(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  if (!rows.length) return <p className="text-sm text-muted-foreground">No 3Bs decisions recorded.</p>;
  return (
    <div className="grid gap-2">
      {rows.map((a) => (
        <div key={a.id} className={`rounded-lg border p-3 ${a.overdue ? "border-red-300 bg-red-50/40" : ""}`}>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <div className="flex flex-wrap items-center gap-2 font-medium">
                <span className="rounded bg-slate-900 px-2 py-0.5 text-xs text-white">{a.decision_type}</span>
                <Link className="text-primary hover:underline" href={`/roles/${a.role.id}`}>{a.role.code} {a.role.title}</Link>
                <StatusBadge value={a.status} />
                {a.overdue && <StatusBadge value="OVERDUE" label="Overdue" />}
                {a.requires_po_signoff && <span className="text-xs text-muted-foreground">Programme Owner sign-off</span>}
              </div>
              <div className="mt-1 text-sm">{a.rationale}</div>
              <div className="text-xs text-muted-foreground">Gap: {a.gap_description} · Owner {a.owner.full_name} · due {a.due_date} · {a.role.entity}</div>
            </div>
            <div className="flex flex-wrap gap-1">
              {a.can.approve && <Button size="sm" onClick={() => m.mutate({ id: a.id, path: "approve", body: {} })}>Approve</Button>}
              {a.can.approve && <Button size="sm" variant="outline" onClick={() => m.mutate({ id: a.id, path: "return", body: { comment: "Please revise" } })}>Return</Button>}
              {a.can.edit && a.status === "APPROVED" && <Button size="sm" variant="outline" onClick={() => m.mutate({ id: a.id, path: "update", body: { status: "IN_PROGRESS" } })}>Start</Button>}
              {a.can.edit && a.status === "IN_PROGRESS" && <Button size="sm" variant="outline" onClick={() => m.mutate({ id: a.id, path: "update", body: { status: "DONE" } })}>Mark done</Button>}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

export function Actions3BForRole({ roleId }: { roleId: number }) {
  const { can } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["actions", "role", roleId], queryFn: () => api.get<Action3B[]>(`/api/actions${qs({ role_id: roleId })}`) });
  const [ai, setAi] = useState<AISuggestion | null>(null);
  const [creating, setCreating] = useState(false);
  const refresh = () => qc.invalidateQueries({ queryKey: ["actions"] });
  const advise = useMutation({ mutationFn: () => api.post<AISuggestion>(`/api/roles/${roleId}/ai/advise-3b`), onSuccess: setAi, onError: (e) => toast.error(errorMessage(e)) });
  return (
    <div className="grid gap-4">
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <CardTitle className="text-base">Build / Buy / Borrow decisions</CardTitle>
          {can("b3.edit", "b3.propose") && (
            <div className="flex gap-2">
              <Button size="sm" variant="outline" onClick={() => advise.mutate()} disabled={advise.isPending}><Bot className="size-4" /> Suggest 3Bs option</Button>
              <Button size="sm" onClick={() => setCreating(true)}><Plus className="size-4" /> Record decision</Button>
            </div>
          )}
        </CardHeader>
        <CardContent><DataState q={q}>{(rows) => <ActionsTable rows={rows} onChange={refresh} />}</DataState></CardContent>
      </Card>
      {ai && <AISuggestionPanel suggestion={ai} onDecided={(s) => { setAi(s); refresh(); }} />}
      {creating && <ActionDialog roleId={roleId} onClose={() => setCreating(false)} onDone={refresh} />}
    </div>
  );
}

function ActionDialog({ roleId, onClose, onDone }: { roleId: number; onClose: () => void; onDone: () => void }) {
  const users = useQuery({ queryKey: ["user-lookup"], queryFn: () => api.get<{ id: number; full_name: string }[]>("/api/users/lookup") });
  const [f, setF] = useState({ decision_type: "BUILD", gap_description: "", rationale: "", owner_user_id: "", due_date: "" });
  const [err, setErr] = useState<string | null>(null);
  const m = useMutation({
    mutationFn: () => api.post("/api/actions", { ...f, critical_role_id: roleId, owner_user_id: Number(f.owner_user_id) }),
    onSuccess: () => { toast.success("Decision recorded (proposed)"); onDone(); onClose(); },
    onError: (e) => setErr(errorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>Record 3Bs decision</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Decision">
            <NativeSelect value={f.decision_type} onChange={(e) => setF({ ...f, decision_type: e.target.value })}>
              {Object.entries(TYPE_HELP).map(([k, v]) => <option key={k} value={k}>{k} — {v}</option>)}
            </NativeSelect>
          </Field>
          <Field label="Gap"><input className={inputCls} value={f.gap_description} onChange={(e) => setF({ ...f, gap_description: e.target.value })} /></Field>
          <Field label="Rationale"><Textarea rows={3} value={f.rationale} onChange={(e) => setF({ ...f, rationale: e.target.value })} /></Field>
          <Field label="Owner">
            <NativeSelect value={f.owner_user_id} onChange={(e) => setF({ ...f, owner_user_id: e.target.value })}>
              <option value="">Select…</option>
              {users.data?.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
            </NativeSelect>
          </Field>
          <Field label="Due date"><input type="date" className={inputCls} value={f.due_date} onChange={(e) => setF({ ...f, due_date: e.target.value })} /></Field>
          {err && <p role="alert" className="text-sm text-destructive">{err}</p>}
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={onClose}>Cancel</Button>
            <Button disabled={!f.owner_user_id || !f.due_date || m.isPending} onClick={() => m.mutate()}>Save</Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
