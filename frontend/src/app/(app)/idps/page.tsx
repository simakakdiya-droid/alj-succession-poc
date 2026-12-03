"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { DataState, NativeSelect, PageHeader, StatusBadge } from "@/components/common";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, qs } from "@/lib/api";
import type { IDP } from "@/lib/module-types";

export default function IDPListPage() {
  const [status, setStatus] = useState("");
  const q = useQuery({ queryKey: ["idps", status], queryFn: () => api.get<IDP[]>(`/api/idps${qs({ status })}`) });
  return (
    <>
      <PageHeader title="Individual development plans" subtitle="70-20-10 plans linked to readiness gaps. Draft new plans from a talent card with the AI IDP drafter." />
      <div className="mb-3">
        <NativeSelect value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
          <option value="">All statuses</option>
          {["DRAFT", "AGREED", "ACTIVE", "COMPLETED", "CANCELLED"].map((s) => <option key={s}>{s}</option>)}
        </NativeSelect>
      </div>
      <Card>
        <CardContent className="overflow-x-auto pt-4">
          <DataState q={q} empty={(d) => d.length === 0}>
            {(rows) => (
              <Table>
                <TableHeader><TableRow><TableHead>Plan</TableHead><TableHead>Person</TableHead><TableHead>Status</TableHead><TableHead>Progress</TableHead><TableHead>Overdue</TableHead></TableRow></TableHeader>
                <TableBody>
                  {rows.map((i) => (
                    <TableRow key={i.id}>
                      <TableCell><Link className="font-medium text-primary hover:underline" href={`/idps/${i.id}`}>{i.title}</Link><div className="text-xs text-muted-foreground">target {i.target_date}</div></TableCell>
                      <TableCell>{i.employee.full_name}<div className="text-xs text-muted-foreground">{i.employee.entity}</div></TableCell>
                      <TableCell><StatusBadge value={i.status} /></TableCell>
                      <TableCell className="min-w-32"><div className="flex items-center gap-2"><Progress value={i.progress} /><span className="text-xs">{i.progress}%</span></div></TableCell>
                      <TableCell className={i.overdue_activities ? "text-red-700" : ""}>{i.overdue_activities}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </DataState>
        </CardContent>
      </Card>
    </>
  );
}
