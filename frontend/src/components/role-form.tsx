"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Field, inputCls, NativeSelect } from "@/components/common";
import { EmployeePicker } from "@/components/employee-picker";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import { useOrg } from "@/lib/hooks";
import type { RoleRow } from "@/lib/module-types";

const CRITERIA = [
  ["strategic_importance", "Strategic importance"],
  ["business_impact", "Business impact"],
  ["vacancy_risk", "Vacancy risk"],
  ["continuity_need", "Continuity need"],
] as const;

export function RoleForm({ role, onClose }: { role?: RoleRow; onClose: () => void }) {
  const org = useOrg();
  const qc = useQueryClient();
  const router = useRouter();
  const [f, setF] = useState({
    title: role?.title ?? "",
    entity_id: role ? String(role.entity.id) : "",
    function_id: role ? String(role.function.id) : "",
    level_id: role ? String(role.level.id) : "",
    incumbent: role?.incumbent ? { id: role.incumbent.id, full_name: role.incumbent.full_name } : null as { id: number; full_name: string } | null,
    description: role?.description ?? "",
    requirements: role?.requirements ?? "",
    skills: role?.required_skills ?? [],
    scores: role?.scores ?? { strategic_importance: 3, business_impact: 3, vacancy_risk: 3, continuity_need: 3 },
  });
  const [err, setErr] = useState<string | null>(null);
  const crit = (Object.values(f.scores).reduce((a, b) => a + b, 0) / 4).toFixed(2);
  const m = useMutation({
    mutationFn: () => {
      const body = {
        title: f.title, entity_id: Number(f.entity_id), function_id: Number(f.function_id), level_id: Number(f.level_id),
        incumbent_employee_id: f.incumbent?.id ?? null, description: f.description || null, requirements: f.requirements || null,
        required_skills: f.skills.filter((s) => s.skill.trim()), ...f.scores,
      };
      return role ? api.put<RoleRow>(`/api/roles/${role.id}`, body) : api.post<RoleRow>("/api/roles", body);
    },
    onSuccess: (r) => {
      toast.success(role ? "Role updated" : "Role saved as draft");
      qc.invalidateQueries({ queryKey: ["roles"] });
      qc.invalidateQueries({ queryKey: ["role", r.id] });
      onClose();
      if (!role) router.push(`/roles/${r.id}`);
    },
    onError: (e) => setErr(errorMessage(e)),
  });
  function submit() {
    if (!f.title.trim() || !f.entity_id || !f.function_id || !f.level_id) {
      setErr("Title, entity, function and level are required.");
      return;
    }
    setErr(null);
    m.mutate();
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader><DialogTitle>{role ? `Edit ${role.code}` : "Propose a critical role"}</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="sm:col-span-2"><Field label="Role title"><input className={inputCls} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field></div>
          <Field label="Entity">
            <NativeSelect value={f.entity_id} onChange={(e) => setF({ ...f, entity_id: e.target.value })}>
              <option value="">Select…</option>
              {org.entities.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
            </NativeSelect>
          </Field>
          <Field label="Function">
            <NativeSelect value={f.function_id} onChange={(e) => setF({ ...f, function_id: e.target.value })}>
              <option value="">Select…</option>
              {org.functions.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
            </NativeSelect>
          </Field>
          <Field label="Level">
            <NativeSelect value={f.level_id} onChange={(e) => setF({ ...f, level_id: e.target.value })}>
              <option value="">Select…</option>
              {org.levels.map((e) => <option key={e.id} value={e.id}>{e.code} · {e.name}</option>)}
            </NativeSelect>
          </Field>
          <Field label="Current role holder">
            <EmployeePicker value={f.incumbent} onChange={(v) => setF({ ...f, incumbent: v })} />
          </Field>
          <div className="rounded-lg border p-3 sm:col-span-2">
            <div className="mb-2 flex items-center justify-between text-sm font-medium">
              Criticality scoring (1 = low, 5 = high) <span className="text-muted-foreground">Score {crit} / 5</span>
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              {CRITERIA.map(([k, label]) => (
                <label key={k} className="flex items-center justify-between gap-2 text-sm">
                  {label}
                  <input type="range" min={1} max={5} value={f.scores[k]} aria-label={label}
                    onChange={(e) => setF({ ...f, scores: { ...f.scores, [k]: Number(e.target.value) } })} />
                  <span className="w-4 text-right font-semibold">{f.scores[k]}</span>
                </label>
              ))}
            </div>
          </div>
          <div className="sm:col-span-2"><Field label="Description"><Textarea rows={2} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field></div>
          <div className="sm:col-span-2"><Field label="Role requirements"><Textarea rows={2} value={f.requirements} onChange={(e) => setF({ ...f, requirements: e.target.value })} /></Field></div>
          <div className="sm:col-span-2">
            <div className="mb-1 text-sm font-medium">Required skills / competencies</div>
            {f.skills.map((s, i) => (
              <div key={i} className="mb-1 flex gap-2">
                <input className={inputCls} value={s.skill} placeholder="Skill" onChange={(e) => setF({ ...f, skills: f.skills.map((x, j) => (j === i ? { ...x, skill: e.target.value } : x)) })} />
                <NativeSelect value={s.level} onChange={(e) => setF({ ...f, skills: f.skills.map((x, j) => (j === i ? { ...x, level: Number(e.target.value) } : x)) })}>
                  {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>Level {n}</option>)}
                </NativeSelect>
                <Button variant="ghost" size="icon" onClick={() => setF({ ...f, skills: f.skills.filter((_, j) => j !== i) })} aria-label="Remove skill"><Trash2 className="size-4" /></Button>
              </div>
            ))}
            <Button variant="outline" size="sm" onClick={() => setF({ ...f, skills: [...f.skills, { skill: "", level: 4 }] })}><Plus className="size-4" /> Add skill</Button>
          </div>
        </div>
        {err && <p role="alert" className="text-sm text-destructive">{err}</p>}
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button onClick={submit} disabled={m.isPending}>{m.isPending ? "Saving…" : "Save"}</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
