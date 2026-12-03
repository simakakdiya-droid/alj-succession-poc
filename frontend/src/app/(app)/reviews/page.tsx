"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { DataState, Field, inputCls, PageHeader, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useOrg } from "@/lib/hooks";

type Cycle = { id: number; name: string; year: number; status: string; start_date: string; end_date: string; calibration_date: string | null; placements: Record<string, number>; locked: boolean };

export default function ReviewsPage() {
  const { can } = useAuth();
  const q = useQuery({ queryKey: ["cycles"], queryFn: () => api.get<Cycle[]>("/api/reviews") });
  const [creating, setCreating] = useState(false);
  return (
    <>
      <PageHeader title="Talent review cycles" subtitle="Set up the cycle, collect manager proposals, calibrate across entities, sign off and lock."
        actions={can("review.manage") && <Button size="sm" onClick={() => setCreating(true)}><Plus className="size-4" /> New cycle</Button>} />
      <DataState q={q} empty={(d) => d.length === 0}>
        {(rows) => (
          <div className="grid gap-3 md:grid-cols-2">
            {rows.map((c) => (
              <Link key={c.id} href={`/reviews/${c.id}`}>
                <Card className="transition hover:shadow-sm">
                  <CardContent className="pt-4">
                    <div className="flex items-center justify-between"><div className="font-semibold">{c.name}</div><StatusBadge value={c.status} /></div>
                    <div className="mt-1 text-sm text-muted-foreground">{c.start_date} → {c.end_date}{c.calibration_date && ` · calibration ${c.calibration_date}`}</div>
                    <div className="mt-2 text-sm">{Object.entries(c.placements).map(([k, v]) => `${v} ${k.toLowerCase()}`).join(" · ") || "No placements yet"}</div>
                  </CardContent>
                </Card>
              </Link>
            ))}
          </div>
        )}
      </DataState>
      {creating && <NewCycle onClose={() => setCreating(false)} />}
    </>
  );
}

function NewCycle({ onClose }: { onClose: () => void }) {
  const org = useOrg();
  const qc = useQueryClient();
  const [f, setF] = useState({ name: "", year: new Date().getFullYear() + 1, start_date: "", end_date: "", calibration_date: "", ents: [] as number[] });
  const m = useMutation({
    mutationFn: () => api.post("/api/reviews", { name: f.name, year: Number(f.year), start_date: f.start_date, end_date: f.end_date,
      calibration_date: f.calibration_date || null, scope_entity_ids: f.ents }),
    onSuccess: () => { toast.success("Cycle created (draft)"); qc.invalidateQueries({ queryKey: ["cycles"] }); onClose(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>New review cycle</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <Field label="Name"><input className={inputCls} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
          <Field label="Year"><input className={inputCls} type="number" value={f.year} onChange={(e) => setF({ ...f, year: Number(e.target.value) })} /></Field>
          <div className="grid grid-cols-3 gap-2">
            <Field label="Start"><input type="date" className={inputCls} value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} /></Field>
            <Field label="End"><input type="date" className={inputCls} value={f.end_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} /></Field>
            <Field label="Calibration"><input type="date" className={inputCls} value={f.calibration_date} onChange={(e) => setF({ ...f, calibration_date: e.target.value })} /></Field>
          </div>
          <fieldset className="text-sm"><legend className="font-medium">Scope (entities)</legend>
            {org.entities.map((e) => (
              <label key={e.id} className="mr-3 inline-flex items-center gap-1">
                <input type="checkbox" checked={f.ents.includes(e.id)} onChange={() => setF({ ...f, ents: f.ents.includes(e.id) ? f.ents.filter((x) => x !== e.id) : [...f.ents, e.id] })} /> {e.name}
              </label>
            ))}
          </fieldset>
          <div className="flex justify-end gap-2"><Button variant="outline" onClick={onClose}>Cancel</Button><Button disabled={!f.name || !f.start_date || !f.end_date || !f.ents.length} onClick={() => m.mutate()}>Create</Button></div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
