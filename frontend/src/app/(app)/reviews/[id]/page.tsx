"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Lock } from "lucide-react";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { AISuggestionPanel } from "@/components/ai-panel";
import { DataState, inputCls, NativeSelect, PageHeader, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage, qs } from "@/lib/api";
import { useOrg } from "@/lib/hooks";
import type { AISuggestion } from "@/lib/types";

type Placement = { id: number; employee: { id: number; full_name: string; job_title: string; entity: { id: number; name: string }; level: string };
  performance: number; potential: number; box: number; status: string; rationale: string | null; latest_rating: number | null; rating_band: number | null; changes: number; can_edit: boolean };
type Unplaced = { id: number; full_name: string; job_title: string; entity: { id: number; name: string }; level: string; latest_rating: number | null; potential: string | null };
type Grid = { id: number; name: string; status: string; locked: boolean; labels: Record<string, string>; placements: Placement[]; unplaced: Unplaced[];
  packs: { id: number; title: string; status: string; content: { narrative?: string }; created_at: string }[];
  can: { manage: boolean; signoff: boolean; edit: boolean; propose: boolean; ai: boolean } };

const NEXT: Record<string, { to: string; label: string; perm: "manage" | "signoff" }[]> = {
  DRAFT: [{ to: "OPEN", label: "Open cycle", perm: "manage" }],
  OPEN: [{ to: "CALIBRATION", label: "Start calibration", perm: "manage" }],
  CALIBRATION: [{ to: "SIGNED_OFF", label: "Sign off & lock", perm: "signoff" }, { to: "OPEN", label: "Back to open", perm: "manage" }],
  SIGNED_OFF: [{ to: "CLOSED", label: "Close cycle", perm: "manage" }],
};
const TONE: Record<number, string> = { 1: "bg-red-50", 2: "bg-amber-50", 3: "bg-amber-50", 4: "bg-amber-50", 5: "bg-slate-50", 6: "bg-emerald-50", 7: "bg-slate-50", 8: "bg-emerald-50", 9: "bg-emerald-100" };

export default function NineBoxPage() {
  const { id } = useParams<{ id: string }>();
  const cid = Number(id);
  const org = useOrg();
  const qc = useQueryClient();
  const [entity, setEntity] = useState("");
  const q = useQuery({ queryKey: ["grid", cid, entity], queryFn: () => api.get<Grid>(`/api/reviews/${cid}${qs({ entity_id: entity })}`) });
  const [pending, setPending] = useState<{ employee_id: number; name: string; performance: number; potential: number; from?: [number, number] } | null>(null);
  const [selected, setSelected] = useState<Placement | null>(null);
  const [flags, setFlags] = useState<AISuggestion | null>(null);
  const [pack, setPack] = useState<AISuggestion | null>(null);
  const refresh = () => qc.invalidateQueries({ queryKey: ["grid", cid] });
  const place = useMutation({
    mutationFn: (b: { employee_id: number; performance: number; potential: number; reason?: string; rationale?: string }) => api.post(`/api/reviews/${cid}/placements`, b),
    onSuccess: () => { toast.success("Placement saved"); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const status = useMutation({
    mutationFn: (to: string) => api.post(`/api/reviews/${cid}/status`, { to }),
    onSuccess: () => { toast.success("Cycle status updated"); refresh(); qc.invalidateQueries({ queryKey: ["cycles"] }); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const aiFlags = useMutation({ mutationFn: () => api.post<AISuggestion>(`/api/reviews/${cid}/ai/calibration-flags`), onSuccess: setFlags, onError: (e) => toast.error(errorMessage(e)) });
  const aiPack = useMutation({ mutationFn: () => api.post<AISuggestion>(`/api/reviews/${cid}/ai/review-pack`), onSuccess: setPack, onError: (e) => toast.error(errorMessage(e)) });

  function onDrop(ev: React.DragEvent, performance: number, potential: number, grid: Grid) {
    ev.preventDefault();
    const raw = ev.dataTransfer.getData("text/plain");
    if (!raw) return;
    const d = JSON.parse(raw) as { employee_id: number; name: string; from?: [number, number] };
    if (d.from && d.from[0] === performance && d.from[1] === potential) return;
    if (grid.status === "CALIBRATION") setPending({ ...d, performance, potential });  // reason required
    else place.mutate({ employee_id: d.employee_id, performance, potential });
  }

  const flagged = useMemo(() => new Set(((flags?.output.structured.flags as { employee_id: number | null }[]) ?? []).map((f) => f.employee_id)), [flags]);

  return (
    <DataState q={q}>
      {(g) => (
        <>
          <PageHeader
            title={g.name}
            subtitle={<span className="flex items-center gap-2"><StatusBadge value={g.status} />{g.locked && <span className="flex items-center gap-1 text-xs"><Lock className="size-3" /> Results locked</span>}
              {g.status === "CALIBRATION" && <span className="text-xs">Drag to move. Every change needs a reason.</span>}</span>}
            actions={
              <>
                {(NEXT[g.status] ?? []).filter((n) => g.can[n.perm]).map((n) => <Button key={n.to} size="sm" variant={n.to === "SIGNED_OFF" ? "default" : "outline"} onClick={() => status.mutate(n.to)}>{n.label}</Button>)}
                {g.can.ai && <Button size="sm" variant="outline" onClick={() => aiFlags.mutate()}><Bot className="size-4" /> Calibration check</Button>}
                {g.can.manage && <Button size="sm" variant="outline" onClick={() => aiPack.mutate()}><Bot className="size-4" /> Build review pack</Button>}
              </>
            }
          />
          <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
            <NativeSelect value={entity} onChange={(e) => setEntity(e.target.value)} aria-label="Entity">
              <option value="">All entities (cross-entity calibration)</option>
              {org.entities.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
            </NativeSelect>
            <span className="text-muted-foreground">{g.placements.length} placed · {g.unplaced.length} to place</span>
          </div>
          <div className="grid gap-4 xl:grid-cols-[1fr_280px]">
            <div className="flex gap-2">
              <div className="flex w-6 items-center justify-center"><span className="-rotate-90 whitespace-nowrap text-xs font-semibold text-muted-foreground">Potential →</span></div>
              <div className="flex-1">
                <div className="grid grid-cols-3 gap-2" data-testid="nine-box">
                  {[3, 2, 1].map((pot) => [1, 2, 3].map((perf) => {
                    const b = (pot - 1) * 3 + perf;
                    const items = g.placements.filter((p) => p.performance === perf && p.potential === pot);
                    return (
                      <div key={b} onDragOver={(e) => !g.locked && e.preventDefault()} onDrop={(e) => onDrop(e, perf, pot, g)}
                        className={`min-h-36 rounded-lg border p-2 ${TONE[b]}`} aria-label={`Box ${b} ${g.labels[String(b)]}`}>
                        <div className="mb-1 flex justify-between text-[11px] font-semibold text-muted-foreground"><span>{b} · {g.labels[String(b)]}</span><span>{items.length}</span></div>
                        <div className="flex flex-wrap gap-1">
                          {items.map((p) => (
                            <button key={p.id} draggable={p.can_edit}
                              onDragStart={(e) => e.dataTransfer.setData("text/plain", JSON.stringify({ employee_id: p.employee.id, name: p.employee.full_name, from: [p.performance, p.potential] }))}
                              onClick={() => setSelected(p)}
                              className={`rounded border bg-white px-1.5 py-0.5 text-left text-[11px] leading-tight shadow-sm ${p.can_edit ? "cursor-grab" : ""} ${flagged.has(p.employee.id) ? "border-red-400 ring-1 ring-red-300" : ""} ${p.status === "PROPOSED" ? "border-dashed" : ""}`}
                              title={`${p.employee.job_title} · ${p.employee.entity.name} · latest rating ${p.latest_rating ?? "n/a"}`}>
                              {p.employee.full_name}{p.changes > 0 && <span className="text-violet-700"> ↻{p.changes}</span>}
                              <div className="text-[9px] text-muted-foreground">{p.employee.entity.name.split(" ")[0]} · {p.employee.level}</div>
                            </button>
                          ))}
                        </div>
                      </div>
                    );
                  }))}
                </div>
                <div className="mt-1 text-center text-xs font-semibold text-muted-foreground">Performance →</div>
              </div>
            </div>
            <Card className="max-h-[640px] overflow-y-auto">
              <CardHeader><CardTitle className="text-sm">To place ({g.unplaced.length})</CardTitle></CardHeader>
              <CardContent className="grid gap-1">
                {g.locked && <p className="text-xs text-muted-foreground">Cycle locked.</p>}
                {!g.locked && g.unplaced.map((u) => (
                  <div key={u.id} draggable={g.can.edit || g.can.propose}
                    onDragStart={(e) => e.dataTransfer.setData("text/plain", JSON.stringify({ employee_id: u.id, name: u.full_name }))}
                    className="cursor-grab rounded border bg-background p-1.5 text-xs">
                    <b>{u.full_name}</b><div className="text-muted-foreground">{u.job_title} · {u.entity.name} · rating {u.latest_rating ?? "n/a"} · pot. {u.potential ?? "n/a"}</div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
          <div className="mt-4 grid gap-4">
            {flags && <AISuggestionPanel suggestion={flags} onDecided={setFlags} />}
            {pack && <AISuggestionPanel suggestion={pack} canDecide={g.can.manage} onDecided={(s) => { setPack(s); refresh(); }} />}
            {g.packs.length > 0 && (
              <Card><CardHeader><CardTitle className="text-sm">Finalised review packs</CardTitle></CardHeader>
                <CardContent>{g.packs.map((p) => <details key={p.id} className="mb-2 text-sm"><summary className="cursor-pointer font-medium">{p.title} · {new Date(p.created_at).toLocaleString()}</summary><pre className="whitespace-pre-wrap text-xs">{p.content.narrative}</pre></details>)}</CardContent></Card>
            )}
          </div>
          {pending && <ReasonDialog p={pending} onClose={() => setPending(null)} onSave={(reason) => { place.mutate({ employee_id: pending.employee_id, performance: pending.performance, potential: pending.potential, reason }); setPending(null); }} />}
          {selected && <PlacementDialog p={selected} onClose={() => setSelected(null)} />}
        </>
      )}
    </DataState>
  );
}

function ReasonDialog({ p, onClose, onSave }: { p: { name: string; performance: number; potential: number }; onClose: () => void; onSave: (r: string) => void }) {
  const [r, setR] = useState("");
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>Calibration change — {p.name}</DialogTitle></DialogHeader>
        <p className="text-sm">Move to performance {p.performance}, potential {p.potential}. Record the reason agreed in the session.</p>
        <Textarea value={r} onChange={(e) => setR(e.target.value)} placeholder="Reason (required)" />
        <div className="flex justify-end gap-2"><Button variant="outline" onClick={onClose}>Cancel</Button><Button disabled={!r.trim()} onClick={() => onSave(r)}>Save change</Button></div>
      </DialogContent>
    </Dialog>
  );
}

function PlacementDialog({ p, onClose }: { p: Placement; onClose: () => void }) {
  const h = useQuery({ queryKey: ["placement-history", p.id], queryFn: () => api.get<{ from: number[]; to: number[]; reason: string; by: string; at: string }[]>(`/api/reviews/placements/${p.id}/history`) });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>{p.employee.full_name}</DialogTitle></DialogHeader>
        <div className="text-sm">{p.employee.job_title} · {p.employee.entity.name} · box {p.box} · {p.status.toLowerCase()}</div>
        <div className="text-sm">Latest performance rating: {p.latest_rating ?? "n/a"} (maps to band {p.rating_band ?? "n/a"})</div>
        {p.rationale && <div className="text-sm text-muted-foreground">{p.rationale}</div>}
        <div className="text-sm font-medium">Change history</div>
        <DataState q={h} empty={(d) => d.length === 0}>
          {(rows) => <ul className="text-xs">{rows.map((x, i) => <li key={i}>{new Date(x.at).toLocaleString()} · {x.by}: [{x.from.join(",")}] → [{x.to.join(",")}] — {x.reason}</li>)}</ul>}
        </DataState>
        <input className={`${inputCls} hidden`} readOnly />
      </DialogContent>
    </Dialog>
  );
}
