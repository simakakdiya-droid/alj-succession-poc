"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot } from "lucide-react";
import { useParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Actions3BForRole } from "@/components/actions-3b";
import { AISuggestionPanel } from "@/components/ai-panel";
import { DataState, NativeSelect, PageHeader, StatusBadge, inputCls } from "@/components/common";
import { RoleForm } from "@/components/role-form";
import { SlatePanel } from "@/components/slate-panel";
import { SuccessionChart } from "@/components/succession-chart";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { RoleDetail } from "@/lib/module-types";
import type { AISuggestion } from "@/lib/types";

export default function RoleDetailPage() {
  const { id } = useParams<{ id: string }>();
  const rid = Number(id);
  const { can } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["role", rid], queryFn: () => api.get<RoleDetail>(`/api/roles/${rid}`) });
  const [editing, setEditing] = useState(false);
  const [ai, setAi] = useState<AISuggestion | null>(null);
  const [explain, setExplain] = useState<AISuggestion | null>(null);
  const [comment, setComment] = useState<{ step: string } | null>(null);
  const refresh = () => qc.invalidateQueries({ queryKey: ["role", rid] });
  const step = useMutation({
    mutationFn: ({ step, comment }: { step: string; comment?: string }) => api.post(`/api/roles/${rid}/${step}`, { comment }),
    onSuccess: () => { toast.success("Done"); refresh(); qc.invalidateQueries({ queryKey: ["roles"] }); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const aiRisk = useMutation({ mutationFn: () => api.post<AISuggestion>(`/api/roles/${rid}/ai/risk`), onSuccess: setAi, onError: (e) => toast.error(errorMessage(e)) });
  const aiExplain = useMutation({ mutationFn: () => api.post<AISuggestion>(`/api/succession/roles/${rid}/ai/risk-explain`), onSuccess: setExplain, onError: (e) => toast.error(errorMessage(e)) });

  return (
    <DataState q={q}>
      {(r) => (
        <>
          <PageHeader
            title={r.title}
            subtitle={<span className="flex flex-wrap items-center gap-2">{r.code} · {r.entity.name} · {r.function.name} · {r.level.code} <StatusBadge value={r.status} /></span>}
            actions={
              <>
                {r.can.edit && <Button size="sm" variant="outline" onClick={() => setEditing(true)}>Edit</Button>}
                {r.can.submit && <Button size="sm" onClick={() => step.mutate({ step: "submit" })}>Submit for approval</Button>}
                {r.can.approve && <Button size="sm" onClick={() => step.mutate({ step: "approve" })}>Approve</Button>}
                {r.can.approve && <Button size="sm" variant="outline" onClick={() => setComment({ step: "return" })}>Return for revision</Button>}
                {r.can.retire && <Button size="sm" variant="ghost" onClick={() => setComment({ step: "retire" })}>Retire</Button>}
              </>
            }
          />
          <Tabs defaultValue="overview">
            <TabsList className="flex-wrap">
              <TabsTrigger value="overview">Overview & scoring</TabsTrigger>
              <TabsTrigger value="risk">Risk</TabsTrigger>
              {r.can.view_succession && r.status === "APPROVED" && <TabsTrigger value="succession">Successors</TabsTrigger>}
              {r.can.view_succession && r.status === "APPROVED" && <TabsTrigger value="chart">Succession chart</TabsTrigger>}
              {can("b3.view") && r.status === "APPROVED" && <TabsTrigger value="actions">3Bs actions</TabsTrigger>}
              <TabsTrigger value="history">History</TabsTrigger>
            </TabsList>
            <TabsContent value="overview" className="mt-4 grid gap-4 lg:grid-cols-2">
              <Card>
                <CardHeader><CardTitle className="text-base">Criticality — {r.criticality_score.toFixed(2)} / 5</CardTitle></CardHeader>
                <CardContent className="grid gap-2 text-sm">
                  {Object.entries(r.scores).map(([k, v]) => (
                    <div key={k} className="flex items-center gap-2">
                      <span className="w-40 capitalize">{k.replaceAll("_", " ")}</span>
                      <div className="h-2 flex-1 rounded bg-muted"><div className="h-2 rounded bg-sky-600" style={{ width: `${v * 20}%` }} /></div>
                      <span className="w-6 text-right font-semibold">{v}</span>
                    </div>
                  ))}
                  <div className="mt-2">Role holder: <b>{r.incumbent?.full_name ?? "Vacant"}</b></div>
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle className="text-base">Requirements & competencies</CardTitle></CardHeader>
                <CardContent className="grid gap-2 text-sm">
                  <p>{r.description}</p>
                  <p className="text-muted-foreground">{r.requirements}</p>
                  <ul className="flex flex-wrap gap-1">
                    {r.required_skills.map((s) => <li key={s.skill} className="rounded-full border px-2 py-0.5 text-xs">{s.skill} · L{s.level}</li>)}
                  </ul>
                </CardContent>
              </Card>
            </TabsContent>
            <TabsContent value="risk" className="mt-4 grid gap-4">
              <Card>
                <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
                  <CardTitle className="flex items-center gap-2 text-base">
                    Succession risk: <StatusBadge value={r.risk_level} label={r.risk_level ? `${r.risk_level} (confirmed)` : "Not confirmed"} />
                    <span className="text-sm font-normal text-muted-foreground">rule-based: {r.computed_risk?.level} ({r.computed_risk?.points} pts)</span>
                  </CardTitle>
                  <div className="flex flex-wrap gap-2">
                    {r.can.ai_risk && <Button size="sm" variant="outline" onClick={() => aiRisk.mutate()} disabled={aiRisk.isPending}><Bot className="size-4" /> Suggest risk score</Button>}
                    {r.can.view_succession && <Button size="sm" variant="outline" onClick={() => aiExplain.mutate()}><Bot className="size-4" /> Explain risk</Button>}
                    {r.can.confirm_risk && <ConfirmRisk roleId={rid} onDone={refresh} />}
                  </div>
                </CardHeader>
                <CardContent>
                  <ul className="list-disc pl-5 text-sm">
                    {r.computed_risk?.drivers.map((d) => <li key={d.code}>{d.label} (+{d.points})</li>)}
                    {r.computed_risk?.drivers.length === 0 && <li>No risk drivers</li>}
                  </ul>
                  {r.computed_risk && r.computed_risk.flags.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1">{r.computed_risk.flags.map((f) => <StatusBadge key={f} value="HIGH" label={f.replaceAll("_", " ").toLowerCase()} />)}</div>
                  )}
                </CardContent>
              </Card>
              {ai && <AISuggestionPanel suggestion={ai} canDecide={r.can.confirm_risk} onDecided={(s) => { setAi(s); refresh(); }} />}
              {explain && <AISuggestionPanel suggestion={explain} onDecided={setExplain} />}
            </TabsContent>
            <TabsContent value="succession" className="mt-4"><SlatePanel roleId={rid} /></TabsContent>
            <TabsContent value="chart" className="mt-4"><SuccessionChart roleId={rid} /></TabsContent>
            <TabsContent value="actions" className="mt-4"><Actions3BForRole roleId={rid} /></TabsContent>
            <TabsContent value="history" className="mt-4">
              <Card>
                <CardContent className="pt-4">
                  <ul className="space-y-1 text-sm">
                    {r.history.map((h, i) => (
                      <li key={i}>{new Date(h.at).toLocaleString()} — <b>{h.action}</b> by {h.by} ({h.from ?? "—"} → {h.to}){h.comment && `: “${h.comment}”`}</li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
          {editing && <RoleForm role={r} onClose={() => setEditing(false)} />}
          {comment && (
            <CommentDialog
              title={comment.step === "return" ? "Return for revision" : "Retire role"}
              onClose={() => setComment(null)}
              onSubmit={(c) => { step.mutate({ step: comment.step, comment: c }); setComment(null); }}
            />
          )}
        </>
      )}
    </DataState>
  );
}

function CommentDialog({ title, onClose, onSubmit }: { title: string; onClose: () => void; onSubmit: (c: string) => void }) {
  const [c, setC] = useState("");
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>{title}</DialogTitle></DialogHeader>
        <Textarea value={c} onChange={(e) => setC(e.target.value)} placeholder="Comment (required)" />
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button disabled={!c.trim()} onClick={() => onSubmit(c)}>Confirm</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function ConfirmRisk({ roleId, onDone }: { roleId: number; onDone: () => void }) {
  const [open, setOpen] = useState(false);
  const [level, setLevel] = useState("HIGH");
  const [c, setC] = useState("");
  const m = useMutation({
    mutationFn: () => api.put(`/api/roles/${roleId}/risk-level`, { risk_level: level, comment: c }),
    onSuccess: () => { toast.success("Risk level confirmed"); setOpen(false); onDone(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <>
      <Button size="sm" variant="outline" onClick={() => setOpen(true)}>Set risk manually</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>Confirm risk level</DialogTitle></DialogHeader>
          <NativeSelect value={level} onChange={(e) => setLevel(e.target.value)}>{["HIGH", "MEDIUM", "LOW"].map((x) => <option key={x}>{x}</option>)}</NativeSelect>
          <input className={inputCls} placeholder="Reason (required)" value={c} onChange={(e) => setC(e.target.value)} />
          <div className="flex justify-end"><Button disabled={c.trim().length < 3} onClick={() => m.mutate()}>Save</Button></div>
        </DialogContent>
      </Dialog>
    </>
  );
}
