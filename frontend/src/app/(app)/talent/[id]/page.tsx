"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Download, FileText } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { AISuggestionPanel } from "@/components/ai-panel";
import { DataState, NativeSelect, PageHeader, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { READINESS_LABEL, type AISuggestion } from "@/lib/types";

type Card_ = {
  id: number; employee_no: string; full_name: string; job_title: string; grade: string; entity: { name: string }; function: { name: string };
  level: { code: string; name: string }; location: string; manager: { id: number; full_name: string } | null; hire_date: string; tenure_years: number;
  willing_to_relocate: boolean; mobility_notes: string | null; career_aspirations: string | null; age: number | null; retention_risk: string;
  performance_history: { year: number; rating: number; comments: string | null }[]; potential_history: { year: number; potential: string }[];
  skills: { skill: string; proficiency: number }[];
  experience: { id: number; title: string; organisation: string; is_internal: boolean; start_date: string; end_date: string | null }[];
  assessments: { id: number; assessment_type: string; provider: string; assessment_date: string; summary: string | null; strengths: string[]; development_areas: string[]; extract_status: string; overall_score?: number | null; role_fit?: string | null }[];
  values_notes: { id: number; principles: string[]; note: string; created_at: string }[];
  succession: { entry_id: number; role_id: number; role_title: string; role_code: string; readiness: string; is_emergency_backup: boolean; status: string }[];
  holds_critical_roles: { id: number; code: string; title: string }[];
  nine_box: { cycle: string; cycle_id: number; box: number; label: string; status: string }[];
  idps: { id: number; title: string; status: string; progress: number }[];
  talent_summary: { content: string; approved_at: string; is_stale: boolean } | null;
  can: { edit: boolean; values: boolean; ai_summary: boolean; approve_summary: boolean; assessments_full: boolean; idp_edit: boolean };
};

export default function TalentCardPage() {
  const { id } = useParams<{ id: string }>();
  const eid = Number(id);
  const qc = useQueryClient();
  const { can } = useAuth();
  const q = useQuery({ queryKey: ["card", eid], queryFn: () => api.get<Card_>(`/api/talent/${eid}`) });
  const [sum, setSum] = useState<AISuggestion | null>(null);
  const [extract, setExtract] = useState<AISuggestion | null>(null);
  const [idp, setIdp] = useState<AISuggestion | null>(null);
  const refresh = () => qc.invalidateQueries({ queryKey: ["card", eid] });
  const genSummary = useMutation({ mutationFn: () => api.post<AISuggestion>(`/api/talent/${eid}/ai/summary`), onSuccess: setSum, onError: (e) => toast.error(errorMessage(e)) });
  const read = useMutation({ mutationFn: (aid: number) => api.post<AISuggestion>(`/api/assessments/${aid}/ai/extract`), onSuccess: setExtract, onError: (e) => toast.error(errorMessage(e)) });
  const draftIdp = useMutation({
    mutationFn: (roleId: number | null) => api.post<AISuggestion>("/api/idps/ai/draft", { employee_id: eid, target_role_id: roleId }),
    onSuccess: setIdp, onError: (e) => toast.error(errorMessage(e)),
  });
  async function exportPdf() {
    try {
      const res = await api.download(`/api/talent/${eid}/export.pdf`);
      const url = URL.createObjectURL(await res.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = `talent_card_${eid}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      toast.error(errorMessage(e));
    }
  }
  return (
    <DataState q={q}>
      {(c) => (
        <>
          <PageHeader
            title={c.full_name}
            subtitle={`${c.job_title} · ${c.entity.name} · ${c.function.name} · ${c.level.code} · ${c.tenure_years} yrs tenure · ${c.location}`}
            actions={
              <>
                <Button size="sm" variant="outline" onClick={exportPdf}><Download className="size-4" /> Export PDF</Button>
                {c.can.ai_summary && <Button size="sm" variant="outline" onClick={() => genSummary.mutate()} disabled={genSummary.isPending}><Bot className="size-4" /> Draft summary</Button>}
              </>
            }
          />
          <div className="grid gap-4 lg:grid-cols-3">
            <div className="grid gap-4 lg:col-span-2">
              <Card>
                <CardHeader><CardTitle className="flex items-center gap-2 text-base">One-page summary {c.talent_summary?.is_stale && <StatusBadge value="RETURNED" label="Out of date — regenerate" />}</CardTitle></CardHeader>
                <CardContent className="text-sm">
                  {c.talent_summary ? <p className="whitespace-pre-wrap">{c.talent_summary.content}</p> : <p className="text-muted-foreground">No HR-approved summary yet. Use “Draft summary”.</p>}
                </CardContent>
              </Card>
              {sum && <AISuggestionPanel suggestion={sum} canDecide={c.can.approve_summary} onDecided={(s) => { setSum(s); refresh(); }} />}
              <Card>
                <CardHeader><CardTitle className="text-base">Performance & potential</CardTitle></CardHeader>
                <CardContent className="grid gap-2 text-sm">
                  <div className="flex flex-wrap gap-2">
                    {c.performance_history.map((p) => <div key={p.year} className="rounded border px-3 py-1 text-center"><div className="text-xs text-muted-foreground">{p.year}</div><div className="font-semibold">{p.rating}/5</div></div>)}
                    {c.potential_history.map((p) => <div key={`p${p.year}`} className="rounded border border-violet-200 px-3 py-1 text-center"><div className="text-xs text-muted-foreground">Potential {p.year}</div><div className="font-semibold">{p.potential}</div></div>)}
                  </div>
                  {c.nine_box.length > 0 && <div>9-box: {c.nine_box.map((b) => <span key={b.cycle_id} className="mr-3">{b.cycle}: <b>box {b.box} {b.label}</b> ({b.status.toLowerCase()})</span>)}</div>}
                </CardContent>
              </Card>
              <Card id="assessments">
                <CardHeader><CardTitle className="text-base">Assessments</CardTitle></CardHeader>
                <CardContent className="grid gap-3 text-sm">
                  {c.assessments.length === 0 && <p className="text-muted-foreground">No assessments on file.</p>}
                  {c.assessments.map((a) => (
                    <div key={a.id} className="rounded border p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="font-medium">{a.assessment_type.toLowerCase()} · {a.provider} · {a.assessment_date} {a.overall_score != null && `· ${a.overall_score}/5`}</div>
                        <div className="flex items-center gap-2">
                          <StatusBadge value={a.extract_status === "NONE" ? "PENDING" : a.extract_status} label={a.extract_status === "NONE" ? "Not read" : undefined} />
                          {c.can.assessments_full && <a className="text-xs text-primary" href={`/api/assessments/${a.id}/file`} target="_blank" rel="noreferrer"><FileText className="inline size-3" /> Report</a>}
                          {c.can.assessments_full && a.extract_status !== "CONFIRMED" && <Button size="sm" variant="outline" onClick={() => read.mutate(a.id)}><Bot className="size-4" /> Read report</Button>}
                        </div>
                      </div>
                      {a.strengths.length > 0 && <div className="mt-1"><b>Strengths:</b> {a.strengths.join("; ")}</div>}
                      {a.development_areas.length > 0 && <div><b>Development:</b> {a.development_areas.join("; ")}</div>}
                      {a.role_fit && <div className="text-muted-foreground">{a.role_fit}</div>}
                    </div>
                  ))}
                  {extract && <AISuggestionPanel suggestion={extract} canDecide={can("assessment.edit")} onDecided={(s) => { setExtract(s); refresh(); }} />}
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle className="text-base">Experience</CardTitle></CardHeader>
                <CardContent>
                  <ul className="grid gap-1 text-sm">
                    {c.experience.map((x) => <li key={x.id}><b>{x.title}</b> · {x.organisation} · {x.start_date} – {x.end_date ?? "present"} {!x.is_internal && <span className="text-xs text-muted-foreground">(external)</span>}</li>)}
                  </ul>
                </CardContent>
              </Card>
              <ValuesCard card={c} onDone={refresh} />
            </div>
            <div className="grid content-start gap-4">
              <Card>
                <CardHeader><CardTitle className="text-base">Profile</CardTitle></CardHeader>
                <CardContent className="grid gap-1 text-sm">
                  <div>Grade {c.grade} · age {c.age ?? "n/a"}</div>
                  <div>Manager: {c.manager?.full_name ?? "—"}</div>
                  <div>Retention risk: <StatusBadge value={c.retention_risk} /></div>
                  <div className="mt-2 font-medium">Aspirations</div>
                  <div>{c.career_aspirations ?? <span className="text-muted-foreground">Not recorded</span>}</div>
                  <div className="mt-2 font-medium">Mobility</div>
                  <div>{c.willing_to_relocate ? "Open to relocation" : "Not open to relocation"}{c.mobility_notes && ` · ${c.mobility_notes}`}</div>
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle className="text-base">Skills</CardTitle></CardHeader>
                <CardContent className="grid gap-1 text-sm">
                  {c.skills.map((s) => (
                    <div key={s.skill} className="flex items-center gap-2"><span className="flex-1">{s.skill}</span>
                      <div className="h-1.5 w-20 rounded bg-muted"><div className="h-1.5 rounded bg-sky-600" style={{ width: `${s.proficiency * 20}%` }} /></div></div>
                  ))}
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle className="text-base">Succession & readiness</CardTitle></CardHeader>
                <CardContent className="grid gap-1 text-sm">
                  {c.holds_critical_roles.map((r) => <div key={r.id}>Holds <Link className="text-primary" href={`/roles/${r.id}`}>{r.code} {r.title}</Link></div>)}
                  {c.succession.map((s) => (
                    <div key={s.entry_id}>Successor for <Link className="text-primary" href={`/roles/${s.role_id}`}>{s.role_title}</Link> — {READINESS_LABEL[s.readiness]}{s.is_emergency_backup && " ★ backup"}</div>
                  ))}
                  {c.succession.length === 0 && c.holds_critical_roles.length === 0 && <span className="text-muted-foreground">Not on any slate</span>}
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle className="text-base">Development (IDP)</CardTitle></CardHeader>
                <CardContent className="grid gap-2 text-sm">
                  {c.idps.map((i) => <Link key={i.id} href={`/idps/${i.id}`} className="text-primary">{i.title} — {i.progress}% ({i.status.toLowerCase()})</Link>)}
                  {c.idps.length === 0 && <span className="text-muted-foreground">No IDP</span>}
                  {c.can.idp_edit && (
                    <div className="flex flex-wrap gap-2">
                      {c.succession.slice(0, 2).map((s) => <Button key={s.role_id} size="sm" variant="outline" onClick={() => draftIdp.mutate(s.role_id)}><Bot className="size-4" /> Draft IDP → {s.role_code}</Button>)}
                      {c.succession.length === 0 && <Button size="sm" variant="outline" onClick={() => draftIdp.mutate(null)}><Bot className="size-4" /> Draft IDP</Button>}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </div>
          {idp && <div className="mt-4"><AISuggestionPanel suggestion={idp} onDecided={(s) => { setIdp(s); refresh(); }} /></div>}
        </>
      )}
    </DataState>
  );
}

function ValuesCard({ card, onDone }: { card: Card_; onDone: () => void }) {
  const principles = useQuery({ queryKey: ["principles"], queryFn: () => api.get<string[]>("/api/talent/principles").catch(() => ["Integrity", "Customer focus", "Collaboration", "Accountability", "Innovation", "Developing people"]) });
  const [p, setP] = useState("Integrity");
  const [note, setNote] = useState("");
  const m = useMutation({
    mutationFn: () => api.post(`/api/talent/${card.id}/values`, { principles: [p], note }),
    onSuccess: () => { toast.success("Values note recorded"); setNote(""); onDone(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  if (!card.can.values && card.values_notes.length === 0) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Values & leadership principles</CardTitle>
        <p className="text-xs text-muted-foreground">Recorded by reviewers. AI does not score values or character.</p>
      </CardHeader>
      <CardContent className="grid gap-2 text-sm">
        {card.values_notes.map((v) => <div key={v.id} className="rounded border p-2"><b>{v.principles.join(", ")}</b>: {v.note} <span className="text-xs text-muted-foreground">({new Date(v.created_at).toLocaleDateString()})</span></div>)}
        {card.can.values && (
          <div className="grid gap-2">
            <NativeSelect value={p} onChange={(e) => setP(e.target.value)}>{(principles.data ?? []).map((x) => <option key={x}>{x}</option>)}</NativeSelect>
            <Textarea rows={2} placeholder="Observation (human judgement)" value={note} onChange={(e) => setNote(e.target.value)} />
            <Button size="sm" disabled={note.trim().length < 3 || m.isPending} onClick={() => m.mutate()}>Record note</Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
