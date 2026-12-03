"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { DataState, Field, PageHeader } from "@/components/common";
import { IDPView } from "@/components/idp-view";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import type { IDP } from "@/lib/module-types";

type Own = { full_name: string; job_title: string; entity: { name: string }; level: { code: string }; tenure_years: number;
  career_aspirations: string | null; willing_to_relocate: boolean; mobility_notes: string | null;
  performance_history: { year: number; rating: number }[]; skills: { skill: string; proficiency: number }[];
  assessments: { id: number; assessment_type: string; assessment_date: string; summary: string | null; strengths: string[]; development_areas: string[] }[] };

export default function MyProfilePage() {
  const qc = useQueryClient();
  const card = useQuery({ queryKey: ["me-card"], queryFn: () => api.get<Own>("/api/me/card") });
  const idps = useQuery({ queryKey: ["me-idp"], queryFn: () => api.get<IDP[]>("/api/me/idp") });
  return (
    <>
      <PageHeader title="My profile & development" subtitle="Update your career aspirations and mobility, and track your development plan. Succession status and 9-box ratings are not shown here." />
      <div className="grid gap-4 lg:grid-cols-[1fr_1.4fr]">
        <DataState q={card}>
          {(c) => (
            <div className="grid content-start gap-4">
              <ProfileForm c={c} onSaved={() => qc.invalidateQueries({ queryKey: ["me-card"] })} />
              <Card>
                <CardHeader><CardTitle className="text-base">My assessments (summary)</CardTitle></CardHeader>
                <CardContent className="grid gap-2 text-sm">
                  {c.assessments.length === 0 && <span className="text-muted-foreground">No confirmed assessment summaries.</span>}
                  {c.assessments.map((a) => <div key={a.id}><b>{a.assessment_type.toLowerCase()} ({a.assessment_date})</b>: strengths — {a.strengths.join("; ")}; development — {a.development_areas.join("; ")}</div>)}
                </CardContent>
              </Card>
            </div>
          )}
        </DataState>
        <DataState q={idps} empty={(d) => d.length === 0}>
          {(rows) => <div className="grid gap-4">{rows.map((i) => <IDPView key={i.id} idp={i} queryKey={["me-idp"]} />)}</div>}
        </DataState>
      </div>
    </>
  );
}

function ProfileForm({ c, onSaved }: { c: Own; onSaved: () => void }) {
  const [f, setF] = useState({ career_aspirations: c.career_aspirations ?? "", willing_to_relocate: c.willing_to_relocate, mobility_notes: c.mobility_notes ?? "" });
  const save = useMutation({
    mutationFn: () => api.put("/api/me/profile", f),
    onSuccess: () => { toast.success("Saved"); onSaved(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <Card>
      <CardHeader><CardTitle className="text-base">{c.full_name}</CardTitle><p className="text-sm text-muted-foreground">{c.job_title} · {c.entity.name} · {c.level.code} · {c.tenure_years} yrs</p></CardHeader>
      <CardContent className="grid gap-3">
        <Field label="Career aspirations"><Textarea rows={3} value={f.career_aspirations} onChange={(e) => setF({ ...f, career_aspirations: e.target.value })} /></Field>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.willing_to_relocate} onChange={(e) => setF({ ...f, willing_to_relocate: e.target.checked })} /> Open to relocation</label>
        <Field label="Mobility preferences"><Textarea rows={2} value={f.mobility_notes} onChange={(e) => setF({ ...f, mobility_notes: e.target.value })} /></Field>
        <Button onClick={() => save.mutate()} disabled={save.isPending}>Save</Button>
      </CardContent>
    </Card>
  );
}
