"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import Link from "next/link";

import { DataState, PageHeader } from "@/components/common";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ROLE_LABELS } from "@/lib/types";

type Home = {
  tiles: { key: string; label: string; value: number | string; sub?: string; link?: string; tone?: string }[];
  tasks: { label: string; link: string | null }[];
  unread_notifications: number;
};

export default function HomePage() {
  const { me } = useAuth();
  const q = useQuery({ queryKey: ["home"], queryFn: () => api.get<Home>("/api/me/home") });
  return (
    <>
      <PageHeader
        title={`Welcome, ${me?.full_name.split(" ")[0]}`}
        subtitle={`${me?.roles.map((r) => ROLE_LABELS[r]).join(" · ")} — you only see data your role and entity allow.`}
      />
      <DataState q={q}>
        {(d) => (
          <div className="grid gap-5">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {d.tiles.map((t) => (
                <Link key={t.key} href={t.link ?? "#"} className="rounded-xl border bg-card p-4 transition hover:shadow-sm">
                  <div className="text-xs uppercase tracking-wide text-muted-foreground">{t.label}</div>
                  <div className={`mt-1 text-2xl font-semibold ${t.tone === "bad" ? "text-red-700" : ""}`}>{t.value}</div>
                  {t.sub && <div className="mt-1 truncate text-xs text-muted-foreground">{t.sub}</div>}
                </Link>
              ))}
              {d.tiles.length === 0 && <p className="text-sm text-muted-foreground">No summary tiles for your role.</p>}
            </div>
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Your tasks</CardTitle>
              </CardHeader>
              <CardContent>
                {d.tasks.length === 0 ? (
                  <div className="flex items-center gap-2 text-sm text-muted-foreground">
                    <CheckCircle2 className="size-4 text-emerald-600" /> Nothing needs your attention right now.
                  </div>
                ) : (
                  <ul className="divide-y">
                    {d.tasks.map((t, i) => (
                      <li key={i} className="flex items-center justify-between py-2 text-sm">
                        <span>{t.label}</span>
                        {t.link && (
                          <Link href={t.link} className="flex items-center gap-1 text-primary">
                            Open <ArrowRight className="size-3" />
                          </Link>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          </div>
        )}
      </DataState>
    </>
  );
}
