"use client";

import { useQuery } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { DataState, inputCls, NativeSelect, PageHeader, StatusBadge } from "@/components/common";
import { RoleForm } from "@/components/role-form";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, qs } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useDebounced, useOrg } from "@/lib/hooks";
import type { RoleRow } from "@/lib/module-types";

function RolesInner() {
  const { can } = useAuth();
  const org = useOrg();
  const params = useSearchParams();
  const router = useRouter();
  const [status, setStatus] = useState(params.get("status") ?? "");
  const [entity, setEntity] = useState("");
  const [fn, setFn] = useState("");
  const [risk, setRisk] = useState("");
  const [q, setQ] = useState("");
  const [creating, setCreating] = useState(false);
  const dq = useDebounced(q);
  const list = useQuery({
    queryKey: ["roles", status, entity, fn, risk, dq],
    queryFn: () => api.get<RoleRow[]>(`/api/roles${qs({ status, entity_id: entity, function_id: fn, risk, q: dq })}`),
  });
  return (
    <>
      <PageHeader
        title="Critical roles"
        subtitle="Register scored on strategic importance, business impact, vacancy risk and continuity need. HRBPs propose; Programme Owner / Executive Reviewers approve."
        actions={can("role.edit", "role.propose") && <Button size="sm" onClick={() => setCreating(true)}><Plus className="size-4" /> Propose role</Button>}
      />
      <Card>
        <CardContent className="pt-4">
          <div className="mb-3 grid gap-2 sm:grid-cols-5">
            <input className={inputCls} placeholder="Search title / code" value={q} onChange={(e) => setQ(e.target.value)} />
            <NativeSelect value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
              <option value="">All statuses</option>
              {["DRAFT", "PROPOSED", "APPROVED", "RETURNED", "RETIRED"].map((s) => <option key={s}>{s}</option>)}
            </NativeSelect>
            <NativeSelect value={entity} onChange={(e) => setEntity(e.target.value)} aria-label="Entity">
              <option value="">All entities</option>
              {org.entities.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
            </NativeSelect>
            <NativeSelect value={fn} onChange={(e) => setFn(e.target.value)} aria-label="Function">
              <option value="">All functions</option>
              {org.functions.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
            </NativeSelect>
            <NativeSelect value={risk} onChange={(e) => setRisk(e.target.value)} aria-label="Risk">
              <option value="">Any risk</option>
              {["HIGH", "MEDIUM", "LOW"].map((s) => <option key={s}>{s}</option>)}
            </NativeSelect>
          </div>
          <DataState q={list} empty={(d) => d.length === 0}>
            {(rows) => (
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Role</TableHead>
                      <TableHead className="hidden md:table-cell">Entity</TableHead>
                      <TableHead>Level</TableHead>
                      <TableHead className="hidden lg:table-cell">Holder</TableHead>
                      <TableHead>Criticality</TableHead>
                      <TableHead>Risk</TableHead>
                      <TableHead>Bench</TableHead>
                      <TableHead>Status</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {rows.map((r) => (
                      <TableRow key={r.id} className="cursor-pointer" onClick={() => router.push(`/roles/${r.id}`)}>
                        <TableCell>
                          <Link href={`/roles/${r.id}`} className="font-medium text-primary hover:underline">{r.title}</Link>
                          <div className="text-xs text-muted-foreground">{r.code} · {r.function.name}</div>
                        </TableCell>
                        <TableCell className="hidden md:table-cell">{r.entity.name}</TableCell>
                        <TableCell>{r.level.code}</TableCell>
                        <TableCell className="hidden lg:table-cell">{r.incumbent?.full_name ?? "Vacant"}</TableCell>
                        <TableCell>{r.criticality_score.toFixed(2)}</TableCell>
                        <TableCell>
                          <StatusBadge value={r.risk_level ?? r.computed_risk?.level} />
                          {!r.risk_level && <div className="text-[10px] text-muted-foreground">unconfirmed</div>}
                        </TableCell>
                        <TableCell className="text-xs">
                          {r.computed_risk && `${r.computed_risk.stats.ready_now} now · ${r.computed_risk.stats.ready_soon} soon · ${r.computed_risk.stats.ready_later} later`}
                        </TableCell>
                        <TableCell><StatusBadge value={r.status} /></TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </DataState>
        </CardContent>
      </Card>
      {creating && <RoleForm onClose={() => setCreating(false)} />}
    </>
  );
}

export default function RolesPage() {
  return (
    <Suspense>
      <RolesInner />
    </Suspense>
  );
}
