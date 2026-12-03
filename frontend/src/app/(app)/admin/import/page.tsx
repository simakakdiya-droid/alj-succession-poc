"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Upload } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { AISuggestionPanel } from "@/components/ai-panel";
import { DataState, Field, NativeSelect, PageHeader, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, errorMessage } from "@/lib/api";
import type { AISuggestion } from "@/lib/types";

type Issue = { row: number; field: string; severity: "error" | "warning"; code: string; message: string };
type Batch = {
  id: number; kind: string; filename: string; status: string; total_rows: number; valid_rows: number; error_rows: number;
  issues: Issue[]; ai_suggestion_id: number | null; created_at: string; preview?: Record<string, unknown>[];
  ai_suggestion?: AISuggestion;
};

export default function ImportPage() {
  const qc = useQueryClient();
  const [kind, setKind] = useState("employees");
  const [file, setFile] = useState<File | null>(null);
  const [batch, setBatch] = useState<Batch | null>(null);
  const history = useQuery({ queryKey: ["imports"], queryFn: () => api.get<Batch[]>("/api/imports") });
  const template = useQuery({ queryKey: ["import-template", kind], queryFn: () => api.get<{ columns: string[]; required: string[] }>(`/api/imports/templates/${kind}`) });
  const sugg = useQuery({
    queryKey: ["ai", batch?.ai_suggestion_id],
    queryFn: () => api.get<AISuggestion>(`/api/ai/suggestions/${batch!.ai_suggestion_id}`),
    enabled: !!batch?.ai_suggestion_id,
  });

  const upload = useMutation({
    mutationFn: () => {
      const fd = new FormData();
      fd.append("kind", kind);
      fd.append("file", file!);
      return api.post<Batch>("/api/imports", fd);
    },
    onSuccess: (b) => {
      setBatch(b);
      qc.invalidateQueries({ queryKey: ["imports"] });
      toast.success(`Validated: ${b.valid_rows} of ${b.total_rows} rows ready`);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const commit = useMutation({
    mutationFn: () => api.post<Batch & { result: { created: number; updated: number } }>(`/api/imports/${batch!.id}/commit`),
    onSuccess: (r) => {
      toast.success(`Imported: ${r.result.created} created, ${r.result.updated} updated`);
      setBatch({ ...batch!, status: r.status });
      qc.invalidateQueries();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="HR data import"
        subtitle="Upload a CSV or Excel file. Rows are validated and checked for data quality before anything is saved. A live HR system connector would plug into the same pipeline."
      />
      <div className="grid gap-4 lg:grid-cols-[1fr_1.4fr]">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">1 · Upload file</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-3">
            <Field label="Data type">
              <NativeSelect value={kind} onChange={(e) => setKind(e.target.value)}>
                <option value="employees">Employees (master data)</option>
                <option value="performance">Performance & potential history</option>
              </NativeSelect>
            </Field>
            <Field label="File (.csv or .xlsx, max 10 MB)">
              <input type="file" accept=".csv,.xlsx" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="text-sm" aria-label="Import file" />
            </Field>
            {template.data && (
              <p className="text-xs text-muted-foreground">
                Columns: {template.data.columns.join(", ")}. Required: {template.data.required.join(", ")}. Sample files are in <code>sample-data/</code>.
              </p>
            )}
            <Button disabled={!file || upload.isPending} onClick={() => upload.mutate()}>
              <Upload className="size-4" /> {upload.isPending ? "Validating…" : "Validate"}
            </Button>
          </CardContent>
        </Card>
        <div className="grid gap-4">
          {batch ? (
            <Card>
              <CardHeader>
                <CardTitle className="flex flex-wrap items-center gap-2 text-base">
                  2 · Review “{batch.filename}” <StatusBadge value={batch.status} />
                </CardTitle>
                <p className="text-sm text-muted-foreground">
                  {batch.total_rows} rows · <span className="text-emerald-700">{batch.valid_rows} valid</span> ·{" "}
                  <span className="text-red-700">{batch.error_rows} blocked</span> · {batch.issues.filter((i) => i.severity === "warning").length} warnings
                </p>
              </CardHeader>
              <CardContent className="grid gap-3">
                {batch.issues.length > 0 && (
                  <div className="max-h-64 overflow-auto rounded border">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Row</TableHead>
                          <TableHead>Field</TableHead>
                          <TableHead>Severity</TableHead>
                          <TableHead>Issue</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {batch.issues.map((i, k) => (
                          <TableRow key={k}>
                            <TableCell>{i.row}</TableCell>
                            <TableCell>{i.field}</TableCell>
                            <TableCell className={i.severity === "error" ? "text-red-700" : "text-amber-700"}>{i.severity}</TableCell>
                            <TableCell>{i.message}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                )}
                {sugg.data && <AISuggestionPanel suggestion={sugg.data} />}
                {batch.status === "VALIDATED" && (
                  <Button disabled={batch.valid_rows === 0 || commit.isPending} onClick={() => commit.mutate()}>
                    {commit.isPending ? "Importing…" : `3 · Import ${batch.valid_rows} valid row(s)`}
                  </Button>
                )}
              </CardContent>
            </Card>
          ) : (
            <Card>
              <CardContent className="py-10 text-center text-sm text-muted-foreground">Upload a file to see validation results and the AI data-quality check.</CardContent>
            </Card>
          )}
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Recent imports</CardTitle>
            </CardHeader>
            <CardContent>
              <DataState q={history} empty={(d) => d.length === 0}>
                {(rows) => (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>File</TableHead>
                        <TableHead>Type</TableHead>
                        <TableHead>Rows</TableHead>
                        <TableHead>Status</TableHead>
                        <TableHead>When</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {rows.map((b) => (
                        <TableRow key={b.id} className="cursor-pointer" onClick={() => api.get<Batch>(`/api/imports/${b.id}`).then(setBatch)}>
                          <TableCell>{b.filename}</TableCell>
                          <TableCell>{b.kind}</TableCell>
                          <TableCell>{b.valid_rows}/{b.total_rows}</TableCell>
                          <TableCell><StatusBadge value={b.status} /></TableCell>
                          <TableCell>{new Date(b.created_at).toLocaleString()}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </DataState>
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  );
}
