"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { DataState, inputCls, NativeSelect, PageHeader, Pager } from "@/components/common";
import { Card, CardContent } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, qs } from "@/lib/api";
import { useDebounced, useOrg } from "@/lib/hooks";
import type { DirectoryRow, Page } from "@/lib/types";

export default function TalentListPage() {
  const org = useOrg();
  const [q, setQ] = useState("");
  const [entity, setEntity] = useState("");
  const [level, setLevel] = useState("");
  const [page, setPage] = useState(1);
  const dq = useDebounced(q);
  const list = useQuery({
    queryKey: ["talent-list", dq, entity, level, page],
    queryFn: () => api.get<Page<DirectoryRow>>(`/api/employees${qs({ scope: "cards", q: dq, entity_id: entity, level_id: level, page, page_size: 25 })}`),
    placeholderData: keepPreviousData,
  });
  return (
    <>
      <PageHeader title="Talent cards" subtitle="People whose talent card you are allowed to open (by role, entity or team)." />
      <Card>
        <CardContent className="pt-4">
          <div className="mb-3 grid gap-2 sm:grid-cols-3">
            <input className={inputCls} placeholder="Search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
            <NativeSelect value={entity} onChange={(e) => { setEntity(e.target.value); setPage(1); }} aria-label="Entity">
              <option value="">All entities in scope</option>
              {org.entities.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
            </NativeSelect>
            <NativeSelect value={level} onChange={(e) => { setLevel(e.target.value); setPage(1); }} aria-label="Level">
              <option value="">All levels</option>
              {org.levels.map((e) => <option key={e.id} value={e.id}>{e.code} · {e.name}</option>)}
            </NativeSelect>
          </div>
          <DataState q={list} empty={(d) => d.items.length === 0}>
            {(d) => (
              <>
                <Table>
                  <TableHeader>
                    <TableRow><TableHead>Name</TableHead><TableHead>Title</TableHead><TableHead className="hidden md:table-cell">Entity</TableHead><TableHead>Level</TableHead></TableRow>
                  </TableHeader>
                  <TableBody>
                    {d.items.map((r) => (
                      <TableRow key={r.id}>
                        <TableCell><Link href={`/talent/${r.id}`} className="font-medium text-primary hover:underline">{r.full_name}</Link></TableCell>
                        <TableCell>{r.job_title}</TableCell>
                        <TableCell className="hidden md:table-cell">{r.entity.name}</TableCell>
                        <TableCell>{r.level.code}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                <Pager page={d.page} pageSize={d.page_size} total={d.total} onPage={setPage} />
              </>
            )}
          </DataState>
        </CardContent>
      </Card>
    </>
  );
}
