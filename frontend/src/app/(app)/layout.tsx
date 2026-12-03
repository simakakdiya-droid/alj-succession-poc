"use client";

import { AppShell } from "@/components/app-shell";
import { Loading } from "@/components/common";
import { useAuth } from "@/lib/auth";

export default function AuthenticatedLayout({ children }: { children: React.ReactNode }) {
  const { me, loading } = useAuth();
  if (loading || !me) return <Loading label="Checking session…" />;
  return <AppShell>{children}</AppShell>;
}
