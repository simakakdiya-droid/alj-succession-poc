"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Plus, ShieldCheck, Star, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { AISuggestionPanel } from "@/components/ai-panel";
import { DataState, Field, inputCls, NativeSelect, StatusBadge } from "@/components/common";
import { EmployeePicker } from "@/components/employee-picker";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import type { SlateEntry, SlateView } from "@/lib/module-types";
import { READINESS_LABEL, type AISuggestion } from "@/lib/types";

const EVIDENCE = ["PERFORMANCE", "POTENTIAL", "ASSESSMENT", "EXPERIENCE", "NINE_BOX", "NOTE"];

export function SlatePanel({ roleId }: { roleId: number }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["slate", roleId], queryFn: () => api.get<SlateView>(`/api/succession/roles/${roleId}`) });
  const [nominate, setNominate] = useState<{ id: number; full_name: string } | null | "open">(null);
  const [ai, setAi] = useState<AISuggestion | null>(null);
  const [evCheck, setEvCheck] = useState<AISuggestion | null>(null);
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["slate", roleId] });
    qc.invalidateQueries({ queryKey: ["role", roleId] });
  };
  const flow = useMutation({
    mutationFn: ({ step, comment }: { step: string; comment?: string }) => api.post(`/api/succession/roles/${roleId}/${step}`, { comment }),
    onSuccess: () => { toast.success("Slate updated"); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const suggest = useMutation({
    mutationFn: () => api.post<AISuggestion>(`/api/succession/roles/${roleId}/ai/suggest-successors`),
    onSuccess: setAi,
    onError: (e) => toast.error(errorMessage(e)),
  });
  const check = useMutation({
    mutationFn: (entryId: number) => api.post<AISuggestion>(`/api/succession/entries/${entryId}/ai/evidence-check`),
    onSuccess: setEvCheck,
    onError: (e) => toast.error(errorMessage(e)),
  });
  const upd = useMutation({
    mutationFn: ({ id, body }: { id: number; body: Record<string, unknown> }) => api.put(`/api/succession/entries/${id}`, body),
    onSuccess: () => { toast.success("Saved"); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <DataState q={q}>
      {(d) => (
        <div className="grid gap-4">
          <Card>
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2 text-base">
                Successor slate <StatusBadge value={d.slate?.status ?? "DRAFT"} />
              </CardTitle>
              <div className="flex flex-wrap gap-2">
                {d.can.propose && <Button size="sm" onClick={() => setNominate("open")}><Plus className="size-4" /> Nominate</Button>}
                {d.can.propose && <Button size="sm" variant="outline" onClick={() => suggest.mutate()} disabled={suggest.isPending}><Bot className="size-4" /> Suggest successors</Button>}
                {d.can.submit && d.entries.length > 0 && <Button size="sm" variant="outline" onClick={() => flow.mutate({ step: "submit" })}>Submit for review</Button>}
                {d.can.review && <Button size="sm" variant="outline" onClick={() => flow.mutate({ step: "review", comment: "Reviewed by HR" })}>Mark reviewed</Button>}
                {d.can.approve && ["SUBMITTED", "REVIEWED"].includes(d.slate?.status ?? "") && (
                  <>
                    <Button size="sm" onClick={() => flow.mutate({ step: "approve" })}><ShieldCheck className="size-4" /> Approve slate</Button>
                    <ReturnButton onReturn={(c) => flow.mutate({ step: "return", comment: c })} />
                  </>
                )}
              </div>
            </CardHeader>
            <CardContent className="grid gap-3">
              <div className="grid gap-2 sm:grid-cols-4">
                <MiniStat label="Ready Now" v={d.risk.stats.ready_now} bad={d.risk.stats.ready_now === 0} />
                <MiniStat label="Ready Soon" v={d.risk.stats.ready_soon} />
                <MiniStat label="Ready Later" v={d.risk.stats.ready_later} />
                <MiniStat label="Emergency backup" v={d.risk.stats.has_backup ? "Yes" : "No"} bad={!d.risk.stats.has_backup} />
              </div>
              {d.entries.length === 0 && <p className="text-sm text-muted-foreground">No successors named yet.</p>}
              {d.entries.map((e) => (
                <EntryRow key={e.id} e={e} canEdit={d.can.edit} onUpdate={(body) => upd.mutate({ id: e.id, body })} onCheck={() => check.mutate(e.id)} roleId={roleId} />
              ))}
            </CardContent>
          </Card>
          {evCheck && <AISuggestionPanel suggestion={evCheck} onDecided={setEvCheck} />}
          {ai && (
            <AISuggestionPanel suggestion={ai} onDecided={setAi}>
              <div className="grid gap-2">
                {((ai.output.structured.candidates as { employee_id: number; full_name: string; job_title: string; entity: string; score: number; indicative_readiness: string }[]) ?? []).map((c) => (
                  <div key={c.employee_id} className="flex flex-wrap items-center justify-between gap-2 rounded border bg-background p-2">
                    <div>
                      <div className="font-medium">{c.full_name} <span className="text-xs text-muted-foreground">· {c.job_title} · {c.entity}</span></div>
                      <div className="text-xs">Match {c.score} · indicative {READINESS_LABEL[c.indicative_readiness]}</div>
                    </div>
                    {d.can.propose && <Button size="sm" variant="outline" onClick={() => setNominate({ id: c.employee_id, full_name: c.full_name })}>Nominate…</Button>}
                  </div>
                ))}
              </div>
            </AISuggestionPanel>
          )}
          {d.history.length > 0 && (
            <Card>
              <CardHeader><CardTitle className="text-sm">Slate approval history</CardTitle></CardHeader>
              <CardContent>
                <ul className="space-y-1 text-sm">
                  {d.history.map((h, i) => (
                    <li key={i}>{new Date(h.at).toLocaleString()} — <b>{h.action}</b> by {h.by} ({h.from ?? "—"} → {h.to}){h.comment && `: ${h.comment}`}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}
          {nominate && (
            <NominateDialog roleId={roleId} preset={nominate === "open" ? null : nominate} onClose={() => setNominate(null)} onDone={refresh} />
          )}
        </div>
      )}
    </DataState>
  );
}

function MiniStat({ label, v, bad }: { label: string; v: number | string; bad?: boolean }) {
  return (
    <div className={`rounded-lg border p-2 text-center ${bad ? "border-red-200 bg-red-50" : ""}`}>
      <div className="text-[11px] uppercase text-muted-foreground">{label}</div>
      <div className={`text-lg font-semibold ${bad ? "text-red-700" : ""}`}>{v}</div>
    </div>
  );
}

function ReturnButton({ onReturn }: { onReturn: (c: string) => void }) {
  const [open, setOpen] = useState(false);
  const [c, setC] = useState("");
  return (
    <>
      <Button size="sm" variant="outline" onClick={() => setOpen(true)}>Return</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>Return for revision</DialogTitle></DialogHeader>
          <Textarea placeholder="What needs to change? (required)" value={c} onChange={(e) => setC(e.target.value)} />
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button disabled={!c.trim()} onClick={() => { onReturn(c); setOpen(false); }}>Return</Button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}

function EntryRow({ e, canEdit, onUpdate, onCheck, roleId }: { e: SlateEntry; canEdit: boolean; onUpdate: (b: Record<string, unknown>) => void; onCheck: () => void; roleId: number }) {
  const [changing, setChanging] = useState(false);
  const [readiness, setReadiness] = useState(e.readiness);
  const [reason, setReason] = useState("");
  return (
    <div className={`rounded-lg border p-3 ${e.status === "PROPOSED" ? "border-dashed border-sky-300 bg-sky-50/40" : ""}`} data-testid="slate-entry">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="flex flex-wrap items-center gap-2 font-medium">
            {e.employee.can_view_card ? <Link className="text-primary hover:underline" href={`/talent/${e.employee.id}`}>{e.employee.full_name}</Link> : e.employee.full_name}
            <StatusBadge value={e.readiness} label={READINESS_LABEL[e.readiness]} />
            {e.is_emergency_backup && <span className="flex items-center gap-1 text-xs text-amber-700"><Star className="size-3 fill-amber-400" /> Emergency backup</span>}
            {e.status === "PROPOSED" && <StatusBadge value="PROPOSED" label="Nomination pending HR" />}
            {e.other_slates >= 2 && <span className="text-xs text-red-700">Also on {e.other_slates} other slates</span>}
            {e.employee.retention_risk === "HIGH" && <span className="text-xs text-red-700">Retention risk</span>}
          </div>
          <div className="text-xs text-muted-foreground">{e.employee.job_title} · {e.employee.entity} · {e.employee.level}</div>
          {e.rationale && <div className="mt-1 text-sm">{e.rationale}</div>}
          <ul className="mt-1 text-xs text-muted-foreground">
            {e.evidence.map((x) => <li key={x.id}>• <b>{x.type.toLowerCase()}</b>: {x.description}</li>)}
            {e.evidence.length === 0 && <li className="text-red-700">• No evidence attached</li>}
          </ul>
        </div>
        <div className="flex flex-wrap gap-1">
          <Button size="sm" variant="ghost" onClick={onCheck}><Bot className="size-4" /> Evidence check</Button>
          {canEdit && e.status === "PROPOSED" && <Button size="sm" onClick={() => onUpdate({ status: "ACTIVE" })}>Accept</Button>}
          {canEdit && !e.is_emergency_backup && <Button size="sm" variant="outline" onClick={() => onUpdate({ is_emergency_backup: true })}>Make backup</Button>}
          {canEdit && <Button size="sm" variant="outline" onClick={() => setChanging(!changing)}>Change readiness</Button>}
          {canEdit && <Button size="sm" variant="ghost" aria-label="Remove" onClick={() => onUpdate({ status: "REMOVED" })}><Trash2 className="size-4" /></Button>}
        </div>
      </div>
      {changing && (
        <div className="mt-2 flex flex-wrap items-end gap-2">
          <NativeSelect value={readiness} onChange={(ev) => setReadiness(ev.target.value)}>
            {Object.entries(READINESS_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </NativeSelect>
          <input className={`${inputCls} max-w-sm`} placeholder="Reason for change (required)" value={reason} onChange={(ev) => setReason(ev.target.value)} />
          <Button size="sm" disabled={!reason.trim()} onClick={() => { onUpdate({ readiness, change_reason: reason }); setChanging(false); }}>Save</Button>
        </div>
      )}
      <span className="hidden">{roleId}</span>
    </div>
  );
}

function NominateDialog({ roleId, preset, onClose, onDone }: { roleId: number; preset: { id: number; full_name: string } | null; onClose: () => void; onDone: () => void }) {
  const [person, setPerson] = useState(preset);
  const [readiness, setReadiness] = useState("READY_SOON");
  const [backup, setBackup] = useState(false);
  const [rationale, setRationale] = useState("");
  const [evidence, setEvidence] = useState([{ evidence_type: "PERFORMANCE", description: "" }]);
  const [err, setErr] = useState<string | null>(null);
  const m = useMutation({
    mutationFn: () =>
      api.post<{ status: string }>(`/api/succession/roles/${roleId}/entries`, {
        employee_id: person!.id, readiness, is_emergency_backup: backup, rationale,
        evidence: evidence.filter((x) => x.description.trim()),
      }),
    onSuccess: (r) => {
      toast.success(r.status === "PROPOSED" ? "Nomination sent to HR for review" : "Successor added");
      onDone();
      onClose();
    },
    onError: (e) => setErr(errorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader><DialogTitle>Nominate successor</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Person"><EmployeePicker value={person} onChange={setPerson} /></Field>
          <Field label="Readiness">
            <NativeSelect value={readiness} onChange={(e) => setReadiness(e.target.value)}>
              {Object.entries(READINESS_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </NativeSelect>
          </Field>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={backup} onChange={(e) => setBackup(e.target.checked)} /> Emergency backup (can cover at short notice)</label>
          <Field label="Rationale"><Textarea rows={2} value={rationale} onChange={(e) => setRationale(e.target.value)} /></Field>
          <div>
            <div className="mb-1 text-sm font-medium">Evidence for the readiness rating (required)</div>
            {evidence.map((x, i) => (
              <div key={i} className="mb-1 flex gap-2">
                <NativeSelect value={x.evidence_type} onChange={(e) => setEvidence(evidence.map((y, j) => (j === i ? { ...y, evidence_type: e.target.value } : y)))}>
                  {EVIDENCE.map((t) => <option key={t}>{t}</option>)}
                </NativeSelect>
                <input className={inputCls} placeholder="e.g. 2025 rating 4/5; led ERP rollout" value={x.description}
                  onChange={(e) => setEvidence(evidence.map((y, j) => (j === i ? { ...y, description: e.target.value } : y)))} />
              </div>
            ))}
            <Button size="sm" variant="outline" onClick={() => setEvidence([...evidence, { evidence_type: "EXPERIENCE", description: "" }])}><Plus className="size-4" /> Add evidence</Button>
          </div>
          {err && <p role="alert" className="text-sm text-destructive">{err}</p>}
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={onClose}>Cancel</Button>
            <Button disabled={!person || m.isPending} onClick={() => m.mutate()}>{m.isPending ? "Saving…" : "Nominate"}</Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
