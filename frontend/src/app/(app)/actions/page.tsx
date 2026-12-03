"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { ActionsTable } from "@/components/actions-3b";
import { DataState, NativeSelect, PageHeader } from "@/components/common";
import { Card, CardContent } from "@/components/ui/card";
import { api, qs } from "@/lib/api";
import type { Action3B } from "@/lib/module-types";

function Inner() {
  const params = useSearchParams();
  const qc = useQueryClient();
  const [type, setType] = useState("");
  const [status, setStatus] = useState("");
  const [overdue, setOverdue] = useState(params.get("overdue") === "1");
  const q = useQuery({
    queryKey: ["actions", type, status, overdue],
    queryFn: () => api.get<Action3B[]>(`/api/actions${qs({ decision_type: type, status, overdue: overdue || undefined })}`),
  });
  return (
    <>
      <PageHeader title="3Bs decisions" subtitle="Each succession gap linked to a Build, Buy or Borrow decision with owner, due date and status. Create decisions from a critical role." />
      <div className="mb-3 flex flex-wrap gap-2">
        <NativeSelect value={type} onChange={(e) => setType(e.target.value)} aria-label="Type">
          <option value="">All types</option>
          {["BUILD", "BUY", "BORROW"].map((t) => <option key={t}>{t}</option>)}
        </NativeSelect>
        <NativeSelect value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
          <option value="">All statuses</option>
          {["PROPOSED", "APPROVED", "IN_PROGRESS", "DONE", "RETURNED", "CANCELLED"].map((t) => <option key={t}>{t}</option>)}
        </NativeSelect>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={overdue} onChange={(e) => setOverdue(e.target.checked)} /> Overdue only</label>
      </div>
      <Card><CardContent className="pt-4"><DataState q={q}>{(rows) => <ActionsTable rows={rows} onChange={() => qc.invalidateQueries({ queryKey: ["actions"] })} />}</DataState></CardContent></Card>
    </>
  );
}

export default function ActionsPage() {
  return <Suspense><Inner /></Suspense>;
}
