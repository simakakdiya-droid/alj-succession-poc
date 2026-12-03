"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";

import { DataState, PageHeader } from "@/components/common";
import { IDPView } from "@/components/idp-view";
import { api } from "@/lib/api";
import type { IDP } from "@/lib/module-types";

export default function IDPDetailPage() {
  const { id } = useParams<{ id: string }>();
  const key = ["idp", Number(id)];
  const q = useQuery({ queryKey: key, queryFn: () => api.get<IDP>(`/api/idps/${id}`) });
  return (
    <DataState q={q}>
      {(i) => (
        <>
          <PageHeader title="Development plan" subtitle={<>For <Link className="text-primary" href={`/talent/${i.employee.id}`}>{i.employee.full_name}</Link> · {i.employee.job_title}</>} />
          {i.objective && <p className="mb-3 text-sm">{i.objective}</p>}
          <IDPView idp={i} queryKey={key} />
        </>
      )}
    </DataState>
  );
}
