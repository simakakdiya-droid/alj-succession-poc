"use client";

import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useState } from "react";

import { inputCls } from "@/components/common";
import { api, qs } from "@/lib/api";
import { useDebounced } from "@/lib/hooks";
import type { DirectoryRow, Page } from "@/lib/types";

/** Searchable person picker backed by the directory API (basic fields only). */
export function EmployeePicker({
  value,
  onChange,
  scope = "directory",
}: {
  value: { id: number; full_name: string } | null;
  onChange: (v: { id: number; full_name: string } | null) => void;
  scope?: "directory" | "cards";
}) {
  const [q, setQ] = useState("");
  const dq = useDebounced(q);
  const res = useQuery({
    queryKey: ["picker", scope, dq],
    queryFn: () => api.get<Page<DirectoryRow>>(`/api/employees${qs({ q: dq, scope, page_size: 8 })}`),
    enabled: dq.length >= 2,
  });
  if (value)
    return (
      <div className="flex h-8 items-center justify-between rounded-lg border bg-muted/40 px-2.5 text-sm">
        {value.full_name}
        <button type="button" onClick={() => onChange(null)} aria-label="Clear selection"><X className="size-4" /></button>
      </div>
    );
  return (
    <div className="relative">
      <input className={inputCls} placeholder="Type 2+ letters to search people" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search people" />
      {dq.length >= 2 && res.data && (
        <ul className="absolute z-50 mt-1 max-h-60 w-full overflow-auto rounded-md border bg-popover text-sm shadow">
          {res.data.items.length === 0 && <li className="p-2 text-muted-foreground">No matches you can see</li>}
          {res.data.items.map((e) => (
            <li key={e.id}>
              <button type="button" className="w-full px-2 py-1.5 text-left hover:bg-muted" onClick={() => { onChange({ id: e.id, full_name: e.full_name }); setQ(""); }}>
                <div className="font-medium">{e.full_name}</div>
                <div className="text-xs text-muted-foreground">{e.job_title} · {e.entity.name} · {e.level.code}</div>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
