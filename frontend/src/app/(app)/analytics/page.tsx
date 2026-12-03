"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { baseAxis, Chart, VIZ } from "@/components/chart";
import { DataState, NativeSelect, PageHeader, Stat, StatusBadge } from "@/components/common";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, qs } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useOrg } from "@/lib/hooks";

type Mix = { key: string; count: number; share: number }[];
type Summary = {
  kpis: { critical_roles: number; coverage: number; ready_now_coverage: number; pipeline_strength: number; bench_strength: number; backup_coverage: number; high_risk: number; unique_successors: number };
  role_risk: Record<string, number>;
  readiness_mix: Record<string, number>;
  by_entity: { entity: string; roles: number; covered: number; ready_now: number; HIGH: number; MEDIUM: number; LOW: number }[];
  diversity: { successors_gender: Mix; population_gender: Mix; successors_nationality: Mix; population_nationality: Mix };
  nine_box: { cycle: string | null; counts: Record<string, number>; labels: Record<string, string> };
  idp: { plans: number; by_status: Record<string, number>; activities: number; activities_done: number; avg_progress: number; mix: Record<string, number> };
  actions_3b: { by_type: Record<string, number>; by_status: Record<string, number>; overdue: number };
  top_risk_roles: { id: number; code: string; title: string; entity: string; level: string; drivers: string[] }[];
  definitions: Record<string, string>;
};
type Usage = { feature: string; PENDING: number; ACCEPTED: number; EDITED: number; REJECTED: number; decided: number; useful_rate: number | null; avg_ms: number }[];

const pct = (v: number) => `${Math.round(v * 100)}%`;
const GENDER: Record<string, string> = { F: "Female", M: "Male" };

export default function AnalyticsPage() {
  const org = useOrg();
  const { can } = useAuth();
  const [f, setF] = useState({ entity_id: "", function_id: "", level_id: "" });
  const q = useQuery({ queryKey: ["analytics", f], queryFn: () => api.get<Summary>(`/api/analytics/summary${qs(f)}`) });
  const usage = useQuery({ queryKey: ["ai-usage"], queryFn: () => api.get<Usage>("/api/ai/usage"), enabled: can("analytics.view") });
  return (
    <>
      <PageHeader title="Succession dashboards" subtitle="Computed live from persisted records within your access scope. Metric definitions are listed at the bottom." />
      <div className="mb-4 grid gap-2 sm:grid-cols-3">
        <NativeSelect value={f.entity_id} onChange={(e) => setF({ ...f, entity_id: e.target.value })} aria-label="Entity filter">
          <option value="">All entities</option>{org.entities.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
        </NativeSelect>
        <NativeSelect value={f.function_id} onChange={(e) => setF({ ...f, function_id: e.target.value })} aria-label="Function filter">
          <option value="">All functions</option>{org.functions.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
        </NativeSelect>
        <NativeSelect value={f.level_id} onChange={(e) => setF({ ...f, level_id: e.target.value })} aria-label="Level filter">
          <option value="">All levels</option>{org.levels.map((e) => <option key={e.id} value={e.id}>{e.code} · {e.name}</option>)}
        </NativeSelect>
      </div>
      <DataState q={q}>
        {(d) => (
          <div className="grid gap-4">
            <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <Stat label="Critical roles" value={d.kpis.critical_roles} />
              <Stat label="Successor coverage" value={pct(d.kpis.coverage)} />
              <Stat label="Ready Now coverage" value={pct(d.kpis.ready_now_coverage)} tone={d.kpis.ready_now_coverage < 0.5 ? "warn" : undefined} />
              <Stat label="Pipeline strength" value={pct(d.kpis.pipeline_strength)} />
              <Stat label="Bench strength" value={d.kpis.bench_strength.toFixed(2)} hint="ready now + soon per role" />
              <Stat label="High-risk roles" value={d.kpis.high_risk} tone="bad" />
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <Card>
                <CardHeader><CardTitle className="text-sm">Role risk by entity</CardTitle></CardHeader>
                <CardContent>
                  <Chart label="Role risk by entity, stacked bars" height={240} option={{
                    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
                    legend: { bottom: 0, textStyle: { color: VIZ.text } },
                    grid: { left: 150, right: 20, top: 10, bottom: 40 },
                    xAxis: { type: "value", ...baseAxis, minInterval: 1 },
                    yAxis: { type: "category", data: d.by_entity.map((e) => e.entity), ...baseAxis },
                    series: (["HIGH", "MEDIUM", "LOW"] as const).map((k) => ({
                      name: `${k.charAt(0)}${k.slice(1).toLowerCase()} risk`, type: "bar", stack: "risk", barWidth: 18,
                      itemStyle: { color: VIZ.status[k], borderColor: "#fff", borderWidth: 2 },
                      label: { show: true, color: "#fff", fontSize: 10, formatter: (p: { value: number }) => (p.value ? p.value : "") },
                      data: d.by_entity.map((e) => e[k]),
                    })),
                  }} />
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle className="text-sm">Readiness mix of named successors</CardTitle></CardHeader>
                <CardContent>
                  <Chart label="Readiness mix bar chart" height={240} option={{
                    tooltip: { trigger: "item" },
                    grid: { left: 40, right: 20, top: 20, bottom: 30 },
                    xAxis: { type: "category", data: ["Ready Now (0-1y)", "Ready Soon (1-2y)", "Ready Later (3-5y)"], ...baseAxis },
                    yAxis: { type: "value", ...baseAxis, minInterval: 1 },
                    series: [{ type: "bar", barWidth: 36, data: [
                      { value: d.readiness_mix.READY_NOW, itemStyle: { color: VIZ.seq[4], borderRadius: [4, 4, 0, 0] } },
                      { value: d.readiness_mix.READY_SOON, itemStyle: { color: VIZ.seq[3], borderRadius: [4, 4, 0, 0] } },
                      { value: d.readiness_mix.READY_LATER, itemStyle: { color: VIZ.seq[1], borderRadius: [4, 4, 0, 0] } }],
                      label: { show: true, position: "top", color: VIZ.text } }],
                  }} />
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle className="text-sm">9-box distribution — {d.nine_box.cycle ?? "no signed-off cycle"}</CardTitle></CardHeader>
                <CardContent>
                  <Chart label="Nine box heatmap" height={260} option={{
                    tooltip: { formatter: (p: { value: number[] }) => `Box ${(p.value[1]) * 3 + p.value[0] + 1} · ${d.nine_box.labels[String(p.value[1] * 3 + p.value[0] + 1)]}: ${p.value[2]} people` },
                    grid: { left: 70, right: 20, top: 10, bottom: 40 },
                    xAxis: { type: "category", data: ["Low", "Medium", "High"], name: "Performance", nameLocation: "middle", nameGap: 26, ...baseAxis },
                    yAxis: { type: "category", data: ["Low", "Medium", "High"], name: "Potential", nameLocation: "middle", nameGap: 50, ...baseAxis },
                    visualMap: { show: false, min: 0, max: Math.max(1, ...Object.values(d.nine_box.counts)), inRange: { color: [VIZ.seq[0], VIZ.seq[4]] } },
                    series: [{ type: "heatmap", data: Array.from({ length: 9 }, (_, i) => [i % 3, Math.floor(i / 3), d.nine_box.counts[String(i + 1)] ?? 0]),
                      label: { show: true, formatter: (p: { value: number[] }) => `${d.nine_box.labels[String(p.value[1] * 3 + p.value[0] + 1)]}\n${p.value[2]}`, fontSize: 10, color: "#0f172a" },
                      itemStyle: { borderColor: "#fff", borderWidth: 2 } }],
                  }} />
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle className="text-sm">Diversity — successors vs. population (share)</CardTitle></CardHeader>
                <CardContent>
                  <DiversityChart title="Gender" succ={d.diversity.successors_gender} pop={d.diversity.population_gender} rename={GENDER} />
                  <DiversityChart title="Nationality group" succ={d.diversity.successors_nationality} pop={d.diversity.population_nationality} />
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle className="text-sm">Actions & development</CardTitle></CardHeader>
                <CardContent className="grid gap-3 text-sm">
                  <div className="grid grid-cols-3 gap-2">
                    <Stat label="3Bs overdue" value={d.actions_3b.overdue} tone={d.actions_3b.overdue ? "bad" : "good"} />
                    <Stat label="IDPs" value={d.idp.plans} />
                    <Stat label="Avg IDP progress" value={`${d.idp.avg_progress}%`} />
                  </div>
                  <Chart label="3Bs decisions by type" height={170} option={{
                    tooltip: { trigger: "item" },
                    grid: { left: 70, right: 30, top: 10, bottom: 20 },
                    yAxis: { type: "category", data: ["BUILD", "BUY", "BORROW"], ...baseAxis },
                    xAxis: { type: "value", ...baseAxis, minInterval: 1 },
                    series: [{ type: "bar", barWidth: 16, itemStyle: { color: VIZ.series[0], borderRadius: [0, 4, 4, 0] },
                      label: { show: true, position: "right", color: VIZ.text }, data: ["BUILD", "BUY", "BORROW"].map((k) => d.actions_3b.by_type[k] ?? 0) }],
                  }} />
                  <div className="text-xs text-muted-foreground">IDP activity mix: experience {d.idp.mix.EXPERIENCE ?? 0} · exposure {d.idp.mix.EXPOSURE ?? 0} · education {d.idp.mix.EDUCATION ?? 0} · {d.idp.activities_done}/{d.idp.activities} done</div>
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle className="text-sm">Highest-risk roles</CardTitle></CardHeader>
                <CardContent>
                  <ul className="grid gap-2 text-sm">
                    {d.top_risk_roles.map((r) => (
                      <li key={r.id} className="flex items-start justify-between gap-2">
                        <span><Link className="text-primary" href={`/roles/${r.id}`}>{r.code} {r.title}</Link><span className="block text-xs text-muted-foreground">{r.entity} · {r.drivers.join("; ")}</span></span>
                        <StatusBadge value={r.level} />
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            </div>
            {usage.data && (
              <Card>
                <CardHeader><CardTitle className="text-sm">AI usefulness (share of suggestions accepted or edited by people)</CardTitle></CardHeader>
                <CardContent className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead><tr className="border-b text-left text-xs text-muted-foreground"><th className="p-1">Feature</th><th>Generated</th><th>Accepted</th><th>Edited</th><th>Rejected</th><th>Pending</th><th>Useful rate</th><th>Avg time</th></tr></thead>
                    <tbody>{usage.data.map((u) => (
                      <tr key={u.feature} className="border-b"><td className="p-1">{u.feature.replaceAll("_", " ")}</td><td>{u.decided + u.PENDING}</td><td>{u.ACCEPTED}</td><td>{u.EDITED}</td><td>{u.REJECTED}</td><td>{u.PENDING}</td>
                        <td>{u.useful_rate == null ? "—" : pct(u.useful_rate)}</td><td>{u.avg_ms} ms</td></tr>))}</tbody>
                  </table>
                  <p className="mt-2 text-xs text-muted-foreground">All AI output in this local POC is produced by the deterministic local provider (not an LLM).</p>
                </CardContent>
              </Card>
            )}
            <details className="rounded-lg border bg-card p-3 text-sm">
              <summary className="cursor-pointer font-medium">Metric definitions & data table</summary>
              <ul className="mt-2 list-disc pl-5">{Object.entries(d.definitions).map(([k, v]) => <li key={k}><b>{k.replaceAll("_", " ")}</b>: {v}</li>)}</ul>
              <table className="mt-3 w-full text-xs"><thead><tr className="border-b text-left"><th>Entity</th><th>Roles</th><th>Covered</th><th>Ready Now</th><th>High</th><th>Medium</th><th>Low</th></tr></thead>
                <tbody>{d.by_entity.map((e) => <tr key={e.entity} className="border-b"><td>{e.entity}</td><td>{e.roles}</td><td>{e.covered}</td><td>{e.ready_now}</td><td>{e.HIGH}</td><td>{e.MEDIUM}</td><td>{e.LOW}</td></tr>)}</tbody></table>
            </details>
          </div>
        )}
      </DataState>
    </>
  );
}

function DiversityChart({ title, succ, pop, rename = {} }: { title: string; succ: Mix; pop: Mix; rename?: Record<string, string> }) {
  const keys = [...new Set([...pop.map((m) => m.key), ...succ.map((m) => m.key)])];
  const share = (m: Mix, k: string) => Math.round((m.find((x) => x.key === k)?.share ?? 0) * 100);
  return (
    <Chart label={`${title} share of successors versus population`} height={170} option={{
      title: { text: title, textStyle: { fontSize: 12, color: VIZ.text, fontWeight: 500 } },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: (v: number) => `${v}%` },
      legend: { right: 0, top: 0, textStyle: { color: VIZ.text, fontSize: 11 } },
      grid: { left: 40, right: 10, top: 30, bottom: 30 },
      xAxis: { type: "category", data: keys.map((k) => rename[k] ?? k), ...baseAxis, axisLabel: { ...baseAxis.axisLabel, interval: 0, fontSize: 10 } },
      yAxis: { type: "value", ...baseAxis, axisLabel: { ...baseAxis.axisLabel, formatter: "{value}%" } },
      series: [
        { name: "Successors", type: "bar", barGap: "10%", itemStyle: { color: VIZ.series[0], borderRadius: [4, 4, 0, 0] }, data: keys.map((k) => share(succ, k)) },
        { name: "Population", type: "bar", itemStyle: { color: VIZ.series[1], borderRadius: [4, 4, 0, 0] }, data: keys.map((k) => share(pop, k)) },
      ],
    }} />
  );
}
