"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { DataState, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Setting = { key: string; value: Record<string, unknown>; description: string; updated_at: string | null };

export default function SettingsPage() {
  const q = useQuery({ queryKey: ["admin-settings"], queryFn: () => api.get<Setting[]>("/api/admin/settings") });
  return (
    <>
      <PageHeader
        title="Settings"
        subtitle="Rating scales, readiness bands, 9-box labels, risk rules and visibility. Defaults implement the documented assumptions and can be changed here (changes are audited)."
      />
      <DataState q={q}>{(rows) => <div className="grid gap-4 lg:grid-cols-2">{rows.map((s) => <SettingCard key={s.key} s={s} />)}</div>}</DataState>
    </>
  );
}

function SettingCard({ s }: { s: Setting }) {
  const { can } = useAuth();
  const qc = useQueryClient();
  const [text, setText] = useState(JSON.stringify(s.value, null, 2));
  const [err, setErr] = useState<string | null>(null);
  const m = useMutation({
    mutationFn: (value: Record<string, unknown>) => api.put(`/api/admin/settings/${s.key}`, { value }),
    onSuccess: () => {
      toast.success(`Saved ${s.key}`);
      qc.invalidateQueries({ queryKey: ["admin-settings"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  function save() {
    try {
      const v = JSON.parse(text);
      if (typeof v !== "object" || Array.isArray(v) || v === null) throw new Error("Must be a JSON object");
      setErr(null);
      m.mutate(v);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Invalid JSON");
    }
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle className="font-mono text-sm">{s.key}</CardTitle>
        <p className="text-xs text-muted-foreground">{s.description}</p>
      </CardHeader>
      <CardContent className="grid gap-2">
        <Textarea className="font-mono text-xs" rows={8} value={text} onChange={(e) => setText(e.target.value)} readOnly={!can("settings.manage")} aria-label={s.key} />
        {err && <p className="text-xs text-destructive">{err}</p>}
        {can("settings.manage") && (
          <div className="flex justify-end">
            <Button size="sm" onClick={save} disabled={m.isPending}>Save</Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
