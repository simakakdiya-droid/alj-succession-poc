"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { DataState, Field, inputCls, NativeSelect, PageHeader, Pager } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, ApiError, errorMessage, qs } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useDebounced, useOrg } from "@/lib/hooks";
import type { DirectoryRow, Page } from "@/lib/types";

export default function EmployeesPage() {
  const { can } = useAuth();
  const org = useOrg();
  const [q, setQ] = useState("");
  const [entity, setEntity] = useState("");
  const [fn, setFn] = useState("");
  const [level, setLevel] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const dq = useDebounced(q);
  const list = useQuery({
    queryKey: ["employees", dq, entity, fn, level, page],
    queryFn: () =>
      api.get<Page<DirectoryRow>>(`/api/employees${qs({ q: dq, entity_id: entity, function_id: fn, level_id: level, page, page_size: 25 })}`),
    placeholderData: keepPreviousData,
  });

  return (
    <>
      <PageHeader
        title="Employees"
        subtitle="Directory of people (basic fields). Talent card details depend on your access."
        actions={
          can("import.run") && (
            <Button size="sm" onClick={() => setCreating(true)}>
              <Plus className="size-4" /> Add employee
            </Button>
          )
        }
      />
      <Card>
        <CardContent className="pt-4">
          <div className="mb-3 grid gap-2 sm:grid-cols-4">
            <input className={inputCls} placeholder="Search name, title or number" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search" />
            <NativeSelect value={entity} onChange={(e) => { setEntity(e.target.value); setPage(1); }} aria-label="Entity">
              <option value="">All entities</option>
              {org.entities.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
            </NativeSelect>
            <NativeSelect value={fn} onChange={(e) => { setFn(e.target.value); setPage(1); }} aria-label="Function">
              <option value="">All functions</option>
              {org.functions.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
            </NativeSelect>
            <NativeSelect value={level} onChange={(e) => { setLevel(e.target.value); setPage(1); }} aria-label="Level">
              <option value="">All levels</option>
              {org.levels.map((e) => <option key={e.id} value={e.id}>{e.code} · {e.name}</option>)}
            </NativeSelect>
          </div>
          <DataState q={list} empty={(d) => d.items.length === 0}>
            {(d) => (
              <>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Name</TableHead>
                        <TableHead>Title</TableHead>
                        <TableHead className="hidden md:table-cell">Entity</TableHead>
                        <TableHead className="hidden md:table-cell">Function</TableHead>
                        <TableHead>Level</TableHead>
                        <TableHead className="hidden lg:table-cell">Location</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {d.items.map((r) => (
                        <TableRow key={r.id}>
                          <TableCell className="font-medium">
                            {r.can_view_card ? <Link className="text-primary hover:underline" href={`/talent/${r.id}`}>{r.full_name}</Link> : r.full_name}
                            <div className="text-xs text-muted-foreground">{r.employee_no}</div>
                          </TableCell>
                          <TableCell>{r.job_title}</TableCell>
                          <TableCell className="hidden md:table-cell">{r.entity.name}</TableCell>
                          <TableCell className="hidden md:table-cell">{r.function.name}</TableCell>
                          <TableCell>{r.level.code}</TableCell>
                          <TableCell className="hidden lg:table-cell">{r.location}</TableCell>
                        </TableRow>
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
      {creating && <EmployeeDialog onClose={() => setCreating(false)} />}
    </>
  );
}

function EmployeeDialog({ onClose }: { onClose: () => void }) {
  const org = useOrg();
  const qc = useQueryClient();
  const [f, setF] = useState<Record<string, string>>({ retention_risk: "LOW", grade: "G11" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  const m = useMutation({
    mutationFn: () =>
      api.post("/api/employees", {
        ...f,
        entity_id: Number(f.entity_id),
        function_id: Number(f.function_id),
        level_id: Number(f.level_id),
        manager_id: null,
        gender: f.gender || null,
        date_of_birth: f.date_of_birth || null,
      }),
    onSuccess: () => {
      toast.success("Employee saved");
      qc.invalidateQueries({ queryKey: ["employees"] });
      onClose();
    },
    onError: (e) => {
      if (e instanceof ApiError && e.code === "validation_error" && Array.isArray(e.details)) {
        setErrors(Object.fromEntries((e.details as { field: string; message: string }[]).map((d) => [d.field, d.message])));
      }
      toast.error(errorMessage(e));
    },
  });
  function submit(e: React.FormEvent) {
    e.preventDefault();
    const req = ["employee_no", "first_name", "last_name", "email", "job_title", "entity_id", "function_id", "level_id", "location", "hire_date"];
    const missing = Object.fromEntries(req.filter((k) => !f[k]).map((k) => [k, "Required"]));
    setErrors(missing);
    if (Object.keys(missing).length) return;
    m.mutate();
  }
  const text = (k: string, label: string, type = "text") => (
    <Field label={label} error={errors[k]}>
      <input className={inputCls} type={type} value={f[k] ?? ""} onChange={set(k)} name={k} />
    </Field>
  );
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Add employee</DialogTitle>
        </DialogHeader>
        <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2" noValidate>
          {text("employee_no", "Employee number")}
          {text("email", "Email", "email")}
          {text("first_name", "First name")}
          {text("last_name", "Last name")}
          {text("job_title", "Job title")}
          {text("grade", "Grade")}
          <Field label="Entity" error={errors.entity_id}>
            <NativeSelect value={f.entity_id ?? ""} onChange={set("entity_id")} name="entity_id">
              <option value="">Select…</option>
              {org.entities.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
            </NativeSelect>
          </Field>
          <Field label="Function" error={errors.function_id}>
            <NativeSelect value={f.function_id ?? ""} onChange={set("function_id")} name="function_id">
              <option value="">Select…</option>
              {org.functions.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
            </NativeSelect>
          </Field>
          <Field label="Level" error={errors.level_id}>
            <NativeSelect value={f.level_id ?? ""} onChange={set("level_id")} name="level_id">
              <option value="">Select…</option>
              {org.levels.map((e) => <option key={e.id} value={e.id}>{e.code} · {e.name}</option>)}
            </NativeSelect>
          </Field>
          {text("location", "Location")}
          {text("hire_date", "Hire date", "date")}
          {text("date_of_birth", "Date of birth", "date")}
          <Field label="Gender">
            <NativeSelect value={f.gender ?? ""} onChange={set("gender")}>
              <option value="">Not recorded</option>
              <option value="F">F</option>
              <option value="M">M</option>
            </NativeSelect>
          </Field>
          <Field label="Retention risk">
            <NativeSelect value={f.retention_risk} onChange={set("retention_risk")}>
              <option>LOW</option>
              <option>MEDIUM</option>
              <option>HIGH</option>
            </NativeSelect>
          </Field>
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button type="button" variant="outline" onClick={onClose}>Cancel</Button>
            <Button type="submit" disabled={m.isPending}>{m.isPending ? "Saving…" : "Save"}</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
