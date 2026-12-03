"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { Field, inputCls } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";

// LOCAL DEMO ONLY: fictional accounts seeded by database/seed/seed.py
const DEMO_DOMAIN = "sample-alj.example.com";
const DEMO = [
  ["admin", "System Administrator"],
  ["programme.owner", "Succession Programme Owner"],
  ["talent.lead", "Talent Management Lead"],
  ["hrbp.energy", "HRBP — Energy & Industry Co."],
  ["hrbp.finserv", "HRBP — Financial Services Co."],
  ["exec.group", "Executive Reviewer — Group CEO"],
  ["exec.automotive", "Executive Reviewer — Automotive"],
  ["line.manager", "Line Manager (Finance Director, Energy)"],
  ["employee", "Employee / Successor"],
  ["assessor", "Assessment Partner"],
];

function LoginForm() {
  const { login, me } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const next = params.get("next");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const target = next && next.startsWith("/") && !next.startsWith("//") && next !== "/login" ? next : "/home";
  useEffect(() => {
    if (me) router.replace(target);
  }, [me, router, target]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    setBusy(true);
    try {
      await login(email.trim(), password);
      router.replace(target);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen place-items-center bg-slate-900 p-4">
      <div className="grid w-full max-w-4xl gap-4 md:grid-cols-[1fr_1.1fr]">
        <Card>
          <CardHeader>
            <div className="mb-2 grid size-10 place-items-center rounded-md bg-sky-600 text-sm font-bold text-white">ALJ</div>
            <CardTitle className="text-xl">Succession Management</CardTitle>
            <p className="text-sm text-muted-foreground">AI-enabled POC · local environment · fictional data only</p>
          </CardHeader>
          <CardContent>
            <form onSubmit={submit} className="flex flex-col gap-3" noValidate>
              <Field label="Email">
                <input className={inputCls} type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} name="email" />
              </Field>
              <Field label="Password">
                <input className={inputCls} type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} name="password" />
              </Field>
              {error && (
                <div role="alert" className="rounded-md border border-destructive/30 bg-destructive/5 p-2 text-sm text-destructive">
                  {error}
                </div>
              )}
              <Button type="submit" disabled={busy}>
                {busy ? "Signing in…" : "Sign in"}
              </Button>
              <p className="text-xs text-muted-foreground">Production will use ALJ single sign-on (Amazon Cognito). This POC uses local test logins.</p>
            </form>
          </CardContent>
        </Card>
        <Card className="bg-slate-50">
          <CardHeader>
            <CardTitle className="text-sm">Local demo accounts (fictional, local-only)</CardTitle>
            <p className="text-xs text-muted-foreground">Click to fill. Password for all demo accounts: see README (local only).</p>
          </CardHeader>
          <CardContent className="grid gap-1">
            {DEMO.map(([u, label]) => (
              <button
                key={u}
                type="button"
                className="rounded-md border bg-background px-3 py-1.5 text-left text-sm hover:bg-muted"
                onClick={() => setEmail(`${u}@${DEMO_DOMAIN}`)}
              >
                <div className="font-medium">{label}</div>
                <div className="text-xs text-muted-foreground">
                  {u}@{DEMO_DOMAIN}
                </div>
              </button>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
