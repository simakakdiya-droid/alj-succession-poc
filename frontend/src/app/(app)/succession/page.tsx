"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { DataState, NativeSelect, PageHeader, Stat, StatusBadge } from "@/components/common";
import { OrgUnitChart, type OverviewRole } from "@/components/succession-chart";
import { Card, CardContent } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, qs } from "@/lib/api";
import { useOrg } from "@/lib/hooks";

const FLAG_LABEL: Record<string, string> = {
  NO_SUCCESSOR: "No successor", NO_CREDIBLE_SUCCESSOR: "No credible successor", SUCCESSOR_OVERUSED: "Successor on many roles",
  RETENTION_RISK: "Retention risk", HIGH_CONTINUITY_RISK: "High continuity risk",
};

export default function SuccessionPage() {
  const org = useOrg();
  const [entity, setEntity] = useState("");
  const [fn, setFn] = useState("");
  const [flag, setFlag] = useState("");
  const q = useQuery({
    queryKey: ["succession-overview", entity, fn],
    queryFn: () => api.get<OverviewRole[]>(`/api/succession/overview${qs({ entity_id: entity, function_id: fn })}`),
  });
  return (
    <>
      <PageHeader title="Succession charts & risk" subtitle="Coverage, readiness, emergency backup and gaps for every approved critical role you can see." />
      <div className="mb-3 grid gap-2 sm:grid-cols-3">
        <NativeSelect value={entity} onChange={(e) => setEntity(e.target.value)} aria-label="Entity">
          <option value="">All entities</option>
          {org.entities.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
        </NativeSelect>
        <NativeSelect value={fn} onChange={(e) => setFn(e.target.value)} aria-label="Function">
          <option value="">All functions</option>
          {org.functions.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
        </NativeSelect>
        <NativeSelect value={flag} onChange={(e) => setFlag(e.target.value)} aria-label="Risk flag">
          <option value="">Any flag</option>
          {Object.entries(FLAG_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </NativeSelect>
      </div>
      <DataState q={q} empty={(d) => d.length === 0}>
        {(all) => {
          const rows = flag ? all.filter((r) => r.flags.includes(flag)) : all;
          const n = all.length || 1;
          return (
            <div className="grid gap-4">
              <div className="grid gap-3 sm:grid-cols-4">
                <Stat label="Roles" value={all.length} />
                <Stat label="With a successor" value={`${Math.round((all.filter((r) => r.stats.successors > 0).length / n) * 100)}%`} />
                <Stat label="With Ready Now" value={`${Math.round((all.filter((r) => r.stats.ready_now > 0).length / n) * 100)}%`} tone="warn" />
                <Stat label="High risk" value={all.filter((r) => (r.risk_level ?? r.computed_risk) === "HIGH").length} tone="bad" />
              </div>
              <Tabs defaultValue="table">
                <TabsList>
                  <TabsTrigger value="table">Risk table</TabsTrigger>
                  <TabsTrigger value="chart">Org unit chart</TabsTrigger>
                </TabsList>
                <TabsContent value="table" className="mt-3">
                  <Card>
                    <CardContent className="overflow-x-auto pt-4">
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead>Role</TableHead>
                            <TableHead>Risk</TableHead>
                            <TableHead>Now / Soon / Later</TableHead>
                            <TableHead>Backup</TableHead>
                            <TableHead>Flags</TableHead>
                            <TableHead>Slate</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {rows.map((r) => (
                            <TableRow key={r.id}>
                              <TableCell>
                                <Link className="font-medium text-primary hover:underline" href={`/roles/${r.id}`}>{r.title}</Link>
                                <div className="text-xs text-muted-foreground">{r.code} · {r.entity.name} · {r.level} · {r.incumbent?.full_name ?? "Vacant"}</div>
                              </TableCell>
                              <TableCell><StatusBadge value={r.risk_level ?? r.computed_risk} /></TableCell>
                              <TableCell>{r.stats.ready_now} / {r.stats.ready_soon} / {r.stats.ready_later}</TableCell>
                              <TableCell>{r.stats.has_backup ? "✓" : <span className="text-red-700">✗</span>}</TableCell>
                              <TableCell className="text-xs">{r.flags.map((f) => FLAG_LABEL[f] ?? f).join(", ") || "—"}</TableCell>
                              <TableCell><StatusBadge value={r.slate_status} /></TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    </CardContent>
                  </Card>
                </TabsContent>
                <TabsContent value="chart" className="mt-3"><OrgUnitChart roles={rows} /></TabsContent>
              </Tabs>
            </div>
          );
        }}
      </DataState>
    </>
  );
}
