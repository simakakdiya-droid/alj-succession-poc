"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { api, errorMessage } from "@/lib/api";
import type { IDP, IDPActivity } from "@/lib/module-types";

const CAT: Record<string, string> = { EXPERIENCE: "70% · Experience", EXPOSURE: "20% · Exposure", EDUCATION: "10% · Education" };

/** IDP detail with 70-20-10 grouping, agreement and progress tracking (manager, employee, HR). */
export function IDPView({ idp, queryKey }: { idp: IDP; queryKey: unknown[] }) {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey });
  const agree = useMutation({
    mutationFn: () => api.post(`/api/idps/${idp.id}/agree`),
    onSuccess: () => { toast.success("Agreement recorded"); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const setStatus = useMutation({
    mutationFn: (status: string) => api.put(`/api/idps/${idp.id}`, { status }),
    onSuccess: () => { toast.success("Plan updated"); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const total = idp.activities.length || 1;
  return (
    <Card data-testid="idp">
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-2">
        <div>
          <CardTitle className="flex flex-wrap items-center gap-2 text-base">{idp.title} <StatusBadge value={idp.status} /></CardTitle>
          <p className="text-sm text-muted-foreground">{idp.employee.full_name} · {idp.start_date} → {idp.target_date}</p>
          <p className="mt-1 text-xs">Manager agreed: {idp.manager_agreed ? "✓" : "—"} · Employee agreed: {idp.employee_agreed ? "✓" : "—"}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {(idp.can?.agree_manager || idp.can?.agree_employee) && <Button size="sm" onClick={() => agree.mutate()}>Agree plan</Button>}
          {idp.can?.edit && idp.status === "AGREED" && <Button size="sm" variant="outline" onClick={() => setStatus.mutate("ACTIVE")}>Start plan</Button>}
        </div>
      </CardHeader>
      <CardContent className="grid gap-4">
        <div className="flex items-center gap-3"><Progress value={idp.progress} className="flex-1" /><span className="text-sm font-semibold">{idp.progress}%</span></div>
        <div className="text-xs text-muted-foreground">
          Mix: {Object.entries(idp.mix).map(([k, v]) => `${k.toLowerCase()} ${Math.round((v / total) * 100)}%`).join(" · ")} (target 70 / 20 / 10)
        </div>
        {idp.gaps.length > 0 && (
          <div className="text-sm"><b>Readiness gaps:</b> {idp.gaps.map((g) => `${g.skill}${g.required ? ` (${g.current ?? 0}→${g.required})` : ""}`).join("; ")}</div>
        )}
        {["EXPERIENCE", "EXPOSURE", "EDUCATION"].map((c) => (
          <div key={c}>
            <div className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{CAT[c]}</div>
            <div className="grid gap-2">
              {idp.activities.filter((a) => a.category === c).map((a) => <ActivityRow key={a.id} a={a} canUpdate={!!(idp.can?.edit || idp.can?.own)} onDone={refresh} />)}
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

function ActivityRow({ a, canUpdate, onDone }: { a: IDPActivity; canUpdate: boolean; onDone: () => void }) {
  const [pct, setPct] = useState(a.progress_pct);
  const [note, setNote] = useState(a.progress_note ?? "");
  const m = useMutation({
    mutationFn: () => api.put(`/api/idp-activities/${a.id}`, { progress_pct: pct, progress_note: note }),
    onSuccess: () => { toast.success("Progress saved"); onDone(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <div className={`rounded border p-2 text-sm ${a.overdue ? "border-red-300 bg-red-50/50" : ""}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><b>{a.title}</b> <span className="text-xs text-muted-foreground">· {a.activity_type.replaceAll("_", " ").toLowerCase()} · due {a.target_date}</span></div>
        <div className="flex items-center gap-2"><StatusBadge value={a.overdue ? "OVERDUE" : a.status} /><span className="text-xs">{a.progress_pct}%</span></div>
      </div>
      {a.milestone && <div className="text-xs text-muted-foreground">Milestone: {a.milestone}</div>}
      {canUpdate && a.status !== "DONE" && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <input type="range" min={0} max={100} step={10} value={pct} onChange={(e) => setPct(Number(e.target.value))} aria-label="Progress" />
          <span className="w-10 text-xs">{pct}%</span>
          <input className="h-7 flex-1 rounded border px-2 text-xs" placeholder="Progress note" value={note} onChange={(e) => setNote(e.target.value)} />
          <Button size="sm" variant="outline" onClick={() => m.mutate()} disabled={m.isPending}>Update</Button>
        </div>
      )}
      {a.progress_note && <div className="mt-1 text-xs">Note: {a.progress_note}</div>}
    </div>
  );
}
