"use client";

import "@xyflow/react/dist/style.css";

import { useQuery } from "@tanstack/react-query";
import { Background, Controls, MarkerType, ReactFlow, type Edge, type Node } from "@xyflow/react";
import { useRouter } from "next/navigation";
import { useMemo } from "react";

import { DataState } from "@/components/common";
import { api } from "@/lib/api";
import type { SlateView } from "@/lib/module-types";

const COLORS: Record<string, string> = { READY_NOW: "#059669", READY_SOON: "#0284c7", READY_LATER: "#64748b" };
const LABEL: Record<string, string> = { READY_NOW: "Ready Now", READY_SOON: "Ready Soon", READY_LATER: "Ready Later" };
const RISK: Record<string, string> = { HIGH: "#dc2626", MEDIUM: "#d97706", LOW: "#059669" };

function box(title: string, sub: string, color: string, extra?: string) {
  return (
    <div className="text-left">
      <div className="text-[11px] font-semibold" style={{ color }}>{sub}</div>
      <div className="text-xs font-medium leading-tight">{title}</div>
      {extra && <div className="mt-0.5 text-[10px] text-slate-500">{extra}</div>}
    </div>
  );
}

/** Visual succession chart for one role: holder on top, successors by readiness band. */
export function SuccessionChart({ roleId }: { roleId: number }) {
  const q = useQuery({ queryKey: ["slate", roleId], queryFn: () => api.get<SlateView>(`/api/succession/roles/${roleId}`) });
  const router = useRouter();
  const graph = useMemo(() => {
    if (!q.data) return { nodes: [] as Node[], edges: [] as Edge[] };
    const d = q.data;
    const risk = d.role.risk_level ?? d.risk.level;
    const nodes: Node[] = [{
      id: "role", position: { x: 260, y: 0 }, draggable: false,
      data: { label: box(d.role.title, `${d.role.code} · ${risk} risk`, RISK[risk] ?? "#334155", d.role.incumbent ? `Holder: ${d.role.incumbent.full_name}` : "Vacant") },
      style: { width: 240, border: `2px solid ${RISK[risk] ?? "#334155"}`, borderRadius: 10, background: "#fff" },
    }];
    const edges: Edge[] = [];
    const bands = ["READY_NOW", "READY_SOON", "READY_LATER"];
    bands.forEach((b, col) => {
      const list = d.entries.filter((e) => e.readiness === b);
      nodes.push({ id: `band-${b}`, position: { x: col * 260, y: 110 }, draggable: false, selectable: false,
        data: { label: <div className="text-xs font-semibold" style={{ color: COLORS[b] }}>{LABEL[b]} · {list.length}</div> },
        style: { width: 230, border: "none", background: "transparent", boxShadow: "none" } });
      list.forEach((e, i) => {
        const id = `e-${e.id}`;
        nodes.push({
          id, position: { x: col * 260, y: 150 + i * 80 }, draggable: false,
          data: { label: box(e.employee.full_name, e.is_emergency_backup ? "★ Emergency backup" : LABEL[b], COLORS[b],
            `${e.employee.job_title} · ${e.employee.entity}${e.status === "PROPOSED" ? " · pending" : ""}${e.other_slates >= 2 ? ` · on ${e.other_slates} other slates` : ""}`), empId: e.employee.id, card: e.employee.can_view_card },
          style: { width: 230, border: `1.5px ${e.status === "PROPOSED" ? "dashed" : "solid"} ${COLORS[b]}`, borderRadius: 10, background: e.is_emergency_backup ? "#fffbeb" : "#fff" },
        });
        edges.push({ id: `r-${id}`, source: "role", target: id, markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: COLORS[b] }, animated: b === "READY_NOW" });
      });
    });
    if (d.entries.length === 0)
      nodes.push({ id: "none", position: { x: 260, y: 160 }, data: { label: <div className="text-xs font-semibold text-red-700">No successor named — gap</div> },
        style: { width: 240, border: "2px dashed #dc2626", borderRadius: 10 } });
    return { nodes, edges };
  }, [q.data]);
  return (
    <DataState q={q}>
      {() => (
        <div className="h-[460px] rounded-xl border bg-card" data-testid="succession-chart">
          <ReactFlow nodes={graph.nodes} edges={graph.edges} fitView nodesConnectable={false} proOptions={{ hideAttribution: true }}
            onNodeClick={(_, n) => { const d = n.data as { empId?: number; card?: boolean }; if (d.empId && d.card) router.push(`/talent/${d.empId}`); }}>
            <Background />
            <Controls showInteractive={false} />
          </ReactFlow>
        </div>
      )}
    </DataState>
  );
}

export type OverviewRole = {
  id: number; code: string; title: string; entity: { id: number; name: string }; function: string; level: string;
  risk_level: string | null; computed_risk: string; flags: string[];
  stats: { successors: number; ready_now: number; ready_soon: number; ready_later: number; has_backup: boolean };
  slate_status: string | null; incumbent: { id: number; full_name: string; retention_risk: string } | null;
  successors: { id: number; full_name: string; readiness: string; is_emergency_backup: boolean; status: string; other_slates: number }[];
};

/** Org-unit view: entity → critical roles → successors (coverage, readiness, backup, gaps). */
export function OrgUnitChart({ roles }: { roles: OverviewRole[] }) {
  const router = useRouter();
  const { nodes, edges } = useMemo(() => {
    const nodes: Node[] = [];
    const edges: Edge[] = [];
    const entities = [...new Map(roles.map((r) => [r.entity.id, r.entity])).values()];
    let x = 0;
    entities.forEach((ent) => {
      const rs = roles.filter((r) => r.entity.id === ent.id);
      const width = Math.max(1, rs.length) * 210;
      nodes.push({ id: `ent-${ent.id}`, position: { x: x + width / 2 - 100, y: 0 }, data: { label: <b className="text-xs">{ent.name}</b> },
        style: { width: 200, background: "#0f172a", color: "#fff", borderRadius: 8 } });
      rs.forEach((r, i) => {
        const risk = r.risk_level ?? r.computed_risk;
        const id = `role-${r.id}`;
        nodes.push({ id, position: { x: x + i * 210, y: 90 }, data: { label: box(r.title, `${r.code} · ${risk}`, RISK[risk], `${r.stats.successors} successors · backup ${r.stats.has_backup ? "✓" : "✗"}`), roleId: r.id },
          style: { width: 195, border: `2px solid ${RISK[risk]}`, borderRadius: 10, cursor: "pointer" } });
        edges.push({ id: `e-${id}`, source: `ent-${ent.id}`, target: id });
        r.successors.slice(0, 4).forEach((s, j) => {
          const sid = `${id}-s-${s.id}`;
          nodes.push({ id: sid, position: { x: x + i * 210 + 10, y: 190 + j * 52 },
            data: { label: <div className="text-[10px] leading-tight"><b style={{ color: COLORS[s.readiness] }}>{LABEL[s.readiness]}{s.is_emergency_backup ? " ★" : ""}</b><br />{s.full_name}</div> },
            style: { width: 175, padding: 4, border: `1px solid ${COLORS[s.readiness]}`, borderRadius: 8 } });
          edges.push({ id: `e-${sid}`, source: id, target: sid, style: { stroke: COLORS[s.readiness] } });
        });
        if (r.successors.length === 0)
          nodes.push({ id: `${id}-gap`, position: { x: x + i * 210 + 10, y: 190 }, data: { label: <span className="text-[10px] font-semibold text-red-700">No successor</span> },
            style: { width: 175, padding: 4, border: "1px dashed #dc2626", borderRadius: 8 } });
      });
      x += width + 60;
    });
    return { nodes, edges };
  }, [roles]);
  return (
    <div className="h-[560px] rounded-xl border bg-card" data-testid="org-chart">
      <ReactFlow nodes={nodes} edges={edges} fitView nodesConnectable={false} nodesDraggable={false} proOptions={{ hideAttribution: true }}
        onNodeClick={(_, n) => { const d = n.data as { roleId?: number }; if (d.roleId) router.push(`/roles/${d.roleId}`); }}>
        <Background />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
