"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Upload } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { AISuggestionPanel } from "@/components/ai-panel";
import { DataState, Field, inputCls, NativeSelect, PageHeader, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { AISuggestion } from "@/lib/types";

type Row = { id: number; assessment_type: string; provider: string; assessment_date: string; extract_status: string; summary?: string | null;
  employee: { id: number; full_name: string; job_title: string; entity: string } };

export default function AssessmentsPage() {
  const { can } = useAuth();
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["assessments"], queryFn: () => api.get<Row[]>("/api/assessments") });
  const people = useQuery({ queryKey: ["assess-people"], queryFn: () => api.get<{ id: number; full_name: string; job_title: string; entity: string }[]>("/api/assessments/assigned"), enabled: can("assessment.upload") });
  const [f, setF] = useState({ employee_id: "", assessment_type: "COMPETENCY", provider: "", assessment_date: "" });
  const [file, setFile] = useState<File | null>(null);
  const [sugg, setSugg] = useState<AISuggestion | null>(null);
  const up = useMutation({
    mutationFn: () => {
      const fd = new FormData();
      Object.entries(f).forEach(([k, v]) => fd.append(k, v));
      fd.append("file", file!);
      return api.post("/api/assessments", fd);
    },
    onSuccess: () => { toast.success("Report uploaded"); setFile(null); qc.invalidateQueries({ queryKey: ["assessments"] }); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const read = useMutation({ mutationFn: (id: number) => api.post<AISuggestion>(`/api/assessments/${id}/ai/extract`), onSuccess: setSugg, onError: (e) => toast.error(errorMessage(e)) });
  return (
    <>
      <PageHeader title="Assessments" subtitle="Competency and psychometric reports. The AI reader extracts strengths, development areas and fit to role for the Talent Lead to confirm. Values are never scored by AI." />
      <div className="grid gap-4 lg:grid-cols-[1fr_2fr]">
        {can("assessment.upload") && (
          <Card>
            <CardHeader><CardTitle className="text-base">Upload report (PDF)</CardTitle></CardHeader>
            <CardContent className="grid gap-3">
              <Field label="Person">
                <NativeSelect value={f.employee_id} onChange={(e) => setF({ ...f, employee_id: e.target.value })}>
                  <option value="">Select…</option>
                  {people.data?.map((p) => <option key={p.id} value={p.id}>{p.full_name} — {p.entity}</option>)}
                </NativeSelect>
              </Field>
              <Field label="Type">
                <NativeSelect value={f.assessment_type} onChange={(e) => setF({ ...f, assessment_type: e.target.value })}>
                  <option value="COMPETENCY">Competency</option><option value="PSYCHOMETRIC">Psychometric</option><option value="LEADERSHIP_360">Leadership 360</option>
                </NativeSelect>
              </Field>
              <Field label="Provider"><input className={inputCls} value={f.provider} onChange={(e) => setF({ ...f, provider: e.target.value })} /></Field>
              <Field label="Assessment date"><input type="date" className={inputCls} value={f.assessment_date} onChange={(e) => setF({ ...f, assessment_date: e.target.value })} /></Field>
              <Field label="PDF report (max 10 MB)"><input type="file" accept="application/pdf,.pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="text-sm" /></Field>
              <Button disabled={!file || !f.employee_id || !f.provider || !f.assessment_date || up.isPending} onClick={() => up.mutate()}><Upload className="size-4" /> Upload</Button>
            </CardContent>
          </Card>
        )}
        <div className="grid content-start gap-4">
          <Card>
            <CardContent className="overflow-x-auto pt-4">
              <DataState q={list} empty={(d) => d.length === 0}>
                {(rows) => (
                  <Table>
                    <TableHeader><TableRow><TableHead>Person</TableHead><TableHead>Report</TableHead><TableHead>Status</TableHead><TableHead /></TableRow></TableHeader>
                    <TableBody>
                      {rows.slice(0, 100).map((a) => (
                        <TableRow key={a.id}>
                          <TableCell>{can("card.view") ? <Link className="text-primary" href={`/talent/${a.employee.id}#assessments`}>{a.employee.full_name}</Link> : a.employee.full_name}<div className="text-xs text-muted-foreground">{a.employee.entity}</div></TableCell>
                          <TableCell className="text-xs">{a.assessment_type.toLowerCase()} · {a.provider} · {a.assessment_date}</TableCell>
                          <TableCell><StatusBadge value={a.extract_status === "NONE" ? "PENDING" : a.extract_status} label={a.extract_status === "NONE" ? "Not read" : undefined} /></TableCell>
                          <TableCell>{can("assessment.view") && a.extract_status !== "CONFIRMED" && <Button size="sm" variant="outline" onClick={() => read.mutate(a.id)}><Bot className="size-4" /> Read</Button>}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </DataState>
            </CardContent>
          </Card>
          {sugg && <AISuggestionPanel suggestion={sugg} canDecide={can("assessment.edit")} onDecided={setSugg} />}
        </div>
      </div>
    </>
  );
}
