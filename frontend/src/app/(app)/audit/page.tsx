"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Fragment, useState } from "react";

import { DataState, inputCls, NativeSelect, PageHeader, Pager } from "@/components/common";
import { Card, CardContent } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, qs } from "@/lib/api";
import { useDebounced } from "@/lib/hooks";
import type { Page } from "@/lib/types";

type Row = { id: number; at: string; user_email: string | null; action: string; entity_type: string; entity_id: string | null; summary: string; details: unknown };
const ACTIONS = ["", "LOGIN", "LOGIN_FAILED", "LOGOUT", "VIEW", "CREATE", "UPDATE", "DELETE", "SUBMIT", "APPROVE", "RETURN", "SIGN_OFF",
  "AI_SUGGEST", "AI_DECISION", "IMPORT_VALIDATE", "IMPORT_COMMIT", "EXPORT", "CALIBRATE"];

export default function AuditPage() {
  const [action, setAction] = useState("");
  const [entityType, setEntityType] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const dq = useDebounced(q);
  const list = useQuery({
    queryKey: ["audit", action, entityType, dq, page],
    queryFn: () => api.get<Page<Row>>(`/api/audit${qs({ action, entity_type: entityType, q: dq, page, page_size: 50 })}`),
    placeholderData: keepPreviousData,
  });
  const [open, setOpen] = useState<number | null>(null);
  return (
    <>
      <PageHeader title="Audit log" subtitle="Append-only record of logins, views, changes, approvals and every AI suggestion and decision." />
      <Card>
        <CardContent className="pt-4">
          <div className="mb-3 grid gap-2 sm:grid-cols-3">
            <NativeSelect value={action} onChange={(e) => { setAction(e.target.value); setPage(1); }} aria-label="Action">
              {ACTIONS.map((a) => <option key={a} value={a}>{a || "All actions"}</option>)}
            </NativeSelect>
            <input className={inputCls} placeholder="Record type (e.g. critical_role)" value={entityType} onChange={(e) => { setEntityType(e.target.value); setPage(1); }} />
            <input className={inputCls} placeholder="Search summary" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
          </div>
          <DataState q={list} empty={(d) => d.items.length === 0}>
            {(d) => (
              <>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>When</TableHead>
                        <TableHead>User</TableHead>
                        <TableHead>Action</TableHead>
                        <TableHead>Record</TableHead>
                        <TableHead>Summary</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {d.items.map((r) => (
                        <Fragment key={r.id}>
                          <TableRow className="cursor-pointer" onClick={() => setOpen(open === r.id ? null : r.id)}>
                            <TableCell className="whitespace-nowrap text-xs">{new Date(r.at).toLocaleString()}</TableCell>
                            <TableCell className="text-xs">{r.user_email ?? "—"}</TableCell>
                            <TableCell className="text-xs font-medium">{r.action}</TableCell>
                            <TableCell className="text-xs">{r.entity_type}{r.entity_id ? ` #${r.entity_id}` : ""}</TableCell>
                            <TableCell className="text-sm">{r.summary}</TableCell>
                          </TableRow>
                          {open === r.id && r.details != null && (
                            <TableRow>
                              <TableCell colSpan={5}>
                                <pre className="max-h-60 overflow-auto rounded bg-muted p-2 text-xs">{JSON.stringify(r.details, null, 2)}</pre>
                              </TableCell>
                            </TableRow>
                          )}
                        </Fragment>
                      ))}
                    </TableBody>
                  </Table>
                </div>
                <Pager page={d.page} pageSize={d.page_size} total={d.total} onPage={setPage} />
              </>
            )}
          </DataState>
        </CardContent>
      </Card>
    </>
  );
}
