"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo } from "react";

import { api, ApiError, setUnauthorizedHandler } from "./api";
import type { Me } from "./types";

type AuthCtx = {
  me: Me | null;
  loading: boolean;
  can: (...perms: string[]) => boolean;
  hasRole: (...roles: string[]) => boolean;
  login: (email: string, password: string) => Promise<Me>;
  logout: () => Promise<void>;
};

const Ctx = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const qc = useQueryClient();
  const router = useRouter();
  const pathname = usePathname();
  const meQuery = useQuery<Me | null>({
    queryKey: ["me"],
    queryFn: async () => {
      try {
        return await api.get<Me>("/api/auth/me");
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null;
        throw e;
      }
    },
    staleTime: 60_000,
    retry: false,
  });

  useEffect(() => {
    setUnauthorizedHandler(() => {
      qc.setQueryData(["me"], null);
      if (!window.location.pathname.startsWith("/login")) router.replace(`/login?next=${encodeURIComponent(window.location.pathname)}`);
    });
  }, [qc, router]);

  const me = meQuery.data ?? null;
  const can = useCallback((...perms: string[]) => !!me && perms.some((p) => me.permissions.includes(p)), [me]);
  const hasRole = useCallback((...roles: string[]) => !!me && roles.some((r) => me.roles.includes(r)), [me]);

  const login = useCallback(
    async (email: string, password: string) => {
      const r = await api.post<{ user: Me }>("/api/auth/login", { email, password });
      qc.clear();
      qc.setQueryData(["me"], r.user);
      return r.user;
    },
    [qc],
  );

  const logout = useCallback(async () => {
    try {
      await api.post("/api/auth/logout");
    } finally {
      qc.clear();
      qc.setQueryData(["me"], null);
      router.replace("/login");
    }
  }, [qc, router]);

  const value = useMemo(
    () => ({ me, loading: meQuery.isLoading, can, hasRole, login, logout }),
    [me, meQuery.isLoading, can, hasRole, login, logout],
  );

  useEffect(() => {
    if (!meQuery.isLoading && !me && pathname !== "/login") router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [meQuery.isLoading, me, pathname, router]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthCtx {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth outside AuthProvider");
  return v;
}
