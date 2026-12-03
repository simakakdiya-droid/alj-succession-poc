"use client";

import {
  BarChart3, Bot, ClipboardCheck, FileSearch, FileText, GitBranch, Grid3x3, Home, LogOut, Menu, ScrollText, Settings,
  ShieldCheck, Target, Upload, UserCircle, Users, UsersRound, Workflow,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { cn } from "cn";

import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import { ROLE_LABELS } from "@/lib/types";

type NavItem = { href: string; label: string; icon: React.ElementType; perms?: string[] };
type NavGroup = { title: string; items: NavItem[] };

/** Navigation is filtered by permissions for convenience only — the API enforces access. */
export const NAV: NavGroup[] = [
  {
    title: "Overview",
    items: [
      { href: "/home", label: "Home", icon: Home },
      { href: "/me", label: "My profile & IDP", icon: UserCircle, perms: ["card.own"] },
      { href: "/analytics", label: "Dashboards", icon: BarChart3, perms: ["analytics.view"] },
      { href: "/assistant", label: "Ask AI", icon: Bot, perms: ["ai.assistant"] },
    ],
  },
  {
    title: "Succession",
    items: [
      { href: "/roles", label: "Critical roles", icon: Target, perms: ["role.view"] },
      { href: "/succession", label: "Succession & risk", icon: GitBranch, perms: ["chart.view", "slate.view"] },
      { href: "/talent", label: "Talent cards", icon: UsersRound, perms: ["card.view"] },
      { href: "/assessments", label: "Assessments", icon: FileSearch, perms: ["assessment.upload", "assessment.view"] },
      { href: "/reviews", label: "Talent review & 9-box", icon: Grid3x3, perms: ["review.view"] },
    ],
  },
  {
    title: "Actions",
    items: [
      { href: "/actions", label: "3Bs decisions", icon: Workflow, perms: ["b3.view"] },
      { href: "/idps", label: "Development plans", icon: ClipboardCheck, perms: ["idp.view"] },
      { href: "/governance", label: "Governance", icon: ShieldCheck, perms: ["governance.view"] },
    ],
  },
  {
    title: "Administration",
    items: [
      { href: "/employees", label: "Employees", icon: Users, perms: ["directory.view"] },
      { href: "/admin/import", label: "HR data import", icon: Upload, perms: ["import.run"] },
      { href: "/admin/users", label: "Users", icon: UserCircle, perms: ["users.view"] },
      { href: "/admin/roles", label: "Roles & permissions", icon: FileText, perms: ["users.view"] },
      { href: "/admin/settings", label: "Settings", icon: Settings, perms: ["settings.view"] },
      { href: "/audit", label: "Audit log", icon: ScrollText, perms: ["audit.view"] },
    ],
  },
];

/** All navigation routes are implemented. */
export const READY_ROUTES = new Set<string>(NAV.flatMap((g) => g.items.map((i) => i.href)));

function Nav({ onNavigate }: { onNavigate?: () => void }) {
  const { can } = useAuth();
  const pathname = usePathname();
  return (
    <nav className="flex flex-col gap-4 text-sm" aria-label="Main">
      {NAV.map((g) => {
        const items = g.items.filter((i) => READY_ROUTES.has(i.href) && (!i.perms || can(...i.perms)));
        if (!items.length) return null;
        return (
          <div key={g.title}>
            <div className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">{g.title}</div>
            {items.map((i) => {
              const active = pathname === i.href || pathname.startsWith(i.href + "/");
              return (
                <Link
                  key={i.href}
                  href={i.href}
                  onClick={onNavigate}
                  className={cn(
                    "flex items-center gap-2 rounded-md px-3 py-1.5 text-slate-200 hover:bg-white/10",
                    active && "bg-white/15 font-medium text-white",
                  )}
                >
                  <i.icon className="size-4" /> {i.label}
                </Link>
              );
            })}
          </div>
        );
      })}
    </nav>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { me, logout } = useAuth();
  const [open, setOpen] = useState(false);
  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-60 shrink-0 flex-col bg-slate-900 p-3 lg:flex">
        <Brand />
        <div className="mt-4 flex-1 overflow-y-auto">
          <Nav />
        </div>
      </aside>
      {open && (
        <div className="fixed inset-0 z-40 bg-black/40 lg:hidden" onClick={() => setOpen(false)}>
          <aside className="h-full w-64 overflow-y-auto bg-slate-900 p-3" onClick={(e) => e.stopPropagation()}>
            <Brand />
            <div className="mt-4">
              <Nav onNavigate={() => setOpen(false)} />
            </div>
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b bg-background/95 px-4 backdrop-blur">
          <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu">
            <Menu className="size-5" />
          </Button>
          <span className="hidden rounded border border-amber-300 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 sm:inline">
            Local POC · fictional data
          </span>
          <div className="ml-auto flex items-center gap-3 text-sm">
            <div className="hidden text-right sm:block">
              <div className="font-medium leading-tight" data-testid="current-user">{me?.full_name}</div>
              <div className="text-xs text-muted-foreground">{me?.roles.map((r) => ROLE_LABELS[r] ?? r).join(" · ")}</div>
            </div>
            <Button variant="outline" size="sm" onClick={() => logout()}>
              <LogOut className="size-4" /> Sign out
            </Button>
          </div>
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}

function Brand() {
  return (
    <Link href="/home" className="flex items-center gap-2 px-2 py-1 text-white">
      <div className="grid size-8 place-items-center rounded-md bg-sky-600 text-xs font-bold">ALJ</div>
      <div className="leading-tight">
        <div className="text-sm font-semibold">Succession</div>
        <div className="text-[11px] text-slate-400">AI POC</div>
      </div>
    </Link>
  );
}
