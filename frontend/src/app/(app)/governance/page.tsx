"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Bot } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { AISuggestionPanel } from "@/components/ai-panel";
import { DataState, PageHeader, Stat, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api";
import type { AISuggestion } from "@/lib/types";

type Gov = {
  cycle: { id: number; name: string; status: string; end_date: string; owner: string | null } | null;
  placements: Record<string, number>;
  roles: { approved: number; proposed: number; draft_or_returned: number };
  slates: Record<string, number>;
  actions: { open: number; overdue: number };
  overdue_actions: { id: number; role: string; title: string; type: string; owner: string; due_date: string }[];
  overdue_idp_activities: { id: number; idp_id: number; employee: string; title: string; target_date: string }[];
  data_owners: { entity: string; data_owner: string | null }[];
  checks: { high_risk_without_action: { id: number; code: string; title: string; entity: string }[]; ready_soon_without_idp: { employee_id: number; full_name: string; role: string }[];
    slates_not_approved: { id: number; code: string; title: string; status: string }[] };
  can: { manage: boolean; ai: boolean };
};

export default function GovernancePage() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["governance"], queryFn: () => api.get<Gov>("/api/governance") });
  const outbox = useQuery({ queryKey: ["outbox"], queryFn: () => api.get<{ id: number; to: string; subject: string; status: string; created_at: string }[]>("/api/governance/outbox"), enabled: !!q.data?.can.manage });
  const [summary, setSummary] = useState<AISuggestion | null>(null);
  const scan = useMutation({
    mutationFn: () => api.post<{ notifications_created: number }>("/api/governance/scan"),
    onSuccess: (r) => { toast.success(`${r.notifications_created} reminder(s) created`); qc.invalidateQueries({ queryKey: ["outbox"] }); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const gen = useMutation({ mutationFn: () => api.post<AISuggestion>("/api/governance/ai/cycle-summary"), onSuccess: setSummary, onError: (e) => toast.error(errorMessage(e)) });
  return (
    <DataState q={q}>
      {(g) => (
        <>
          <PageHeader title="Governance tracker" subtitle="Review cycle status, data owners, overdue actions and the POC 'done-when' checks."
            actions={<>
              {g.can.manage && <Button size="sm" variant="outline" onClick={() => scan.mutate()}><Bell className="size-4" /> Run reminder scan</Button>}
              <Button size="sm" variant="outline" onClick={() => gen.mutate()}><Bot className="size-4" /> Progress summary</Button>
            </>} />
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Current cycle" value={g.cycle?.name ?? "—"} hint={g.cycle ? `${g.cycle.status} · ends ${g.cycle.end_date} · owner ${g.cycle.owner}` : undefined} />
            <Stat label="Critical roles" value={g.roles.approved} hint={`${g.roles.proposed} awaiting approval`} />
            <Stat label="Open 3Bs actions" value={g.actions.open} hint={`${g.actions.overdue} overdue`} tone={g.actions.overdue ? "bad" : undefined} />
            <Stat label="Overdue IDP activities" value={g.overdue_idp_activities.length} tone={g.overdue_idp_activities.length ? "warn" : undefined} />
          </div>
          {summary && <div className="mt-4"><AISuggestionPanel suggestion={summary} onDecided={setSummary} /></div>}
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-sm">Done-when: every high-risk role has an owned action ({g.checks.high_risk_without_action.length} gaps)</CardTitle></CardHeader>
              <CardContent className="text-sm">{g.checks.high_risk_without_action.length === 0 ? "✓ All high-risk roles have an action" :
                <ul>{g.checks.high_risk_without_action.map((r) => <li key={r.id}><Link className="text-primary" href={`/roles/${r.id}`}>{r.code} {r.title}</Link> · {r.entity}</li>)}</ul>}</CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-sm">Done-when: every Ready Soon successor has an IDP ({g.checks.ready_soon_without_idp.length} gaps)</CardTitle></CardHeader>
              <CardContent className="text-sm">{g.checks.ready_soon_without_idp.length === 0 ? "✓ All covered" :
                <ul>{g.checks.ready_soon_without_idp.map((r) => <li key={`${r.employee_id}-${r.role}`}><Link className="text-primary" href={`/talent/${r.employee_id}`}>{r.full_name}</Link> → {r.role}</li>)}</ul>}</CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-sm">Overdue 3Bs actions</CardTitle></CardHeader>
              <CardContent className="text-sm">{g.overdue_actions.length === 0 ? "None" : <ul>{g.overdue_actions.map((a) => <li key={a.id}>{a.type} · {a.role} {a.title} · {a.owner} · due {a.due_date}</li>)}</ul>}</CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-sm">Overdue IDP activities</CardTitle></CardHeader>
              <CardContent className="max-h-60 overflow-auto text-sm">{g.overdue_idp_activities.length === 0 ? "None" : <ul>{g.overdue_idp_activities.map((a) => <li key={a.id}><Link className="text-primary" href={`/idps/${a.idp_id}`}>{a.employee}</Link>: {a.title} · due {a.target_date}</li>)}</ul>}</CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-sm">Slates not yet approved ({g.checks.slates_not_approved.length})</CardTitle></CardHeader>
              <CardContent className="max-h-60 overflow-auto text-sm"><ul>{g.checks.slates_not_approved.map((r) => <li key={r.id} className="flex justify-between"><Link className="text-primary" href={`/roles/${r.id}`}>{r.code} {r.title}</Link><StatusBadge value={r.status} /></li>)}</ul></CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-sm">Data owners & cycle</CardTitle></CardHeader>
              <CardContent className="text-sm">
                <ul>{g.data_owners.map((o) => <li key={o.entity}>{o.entity}: <b>{o.data_owner ?? "Not assigned"}</b></li>)}</ul>
                <div className="mt-2 text-xs text-muted-foreground">Placements this cycle: {Object.entries(g.placements).map(([k, v]) => `${k.toLowerCase()} ${v}`).join(" · ")}. Slates: {Object.entries(g.slates).map(([k, v]) => `${k.toLowerCase()} ${v}`).join(" · ")}</div>
              </CardContent>
            </Card>
          </div>
          {outbox.data && (
            <Card className="mt-4">
              <CardHeader><CardTitle className="text-sm">Email outbox (local stand-in for Amazon SES — emails are recorded, not sent)</CardTitle></CardHeader>
              <CardContent className="max-h-72 overflow-auto text-xs">
                {outbox.data.length === 0 ? "Empty" : <ul>{outbox.data.map((m) => <li key={m.id}>{new Date(m.created_at).toLocaleString()} · {m.to} · {m.subject} · {m.status}</li>)}</ul>}
              </CardContent>
            </Card>
          )}
        </>
      )}
    </DataState>
  );
}
