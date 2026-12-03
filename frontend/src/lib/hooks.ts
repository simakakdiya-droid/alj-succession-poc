"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { api } from "./api";
import type { Ref } from "./types";

type Ent = Ref & { code: string; data_owner_user_id: number | null };

export function useOrg() {
  const entities = useQuery({ queryKey: ["org", "entities"], queryFn: () => api.get<Ent[]>("/api/org/entities"), staleTime: 300_000 });
  const functions = useQuery({ queryKey: ["org", "functions"], queryFn: () => api.get<(Ref & { code: string })[]>("/api/org/functions"), staleTime: 300_000 });
  const levels = useQuery({ queryKey: ["org", "levels"], queryFn: () => api.get<(Ref & { code: string; rank: number })[]>("/api/org/levels"), staleTime: 300_000 });
  return { entities: entities.data ?? [], functions: functions.data ?? [], levels: levels.data ?? [], isLoading: entities.isLoading };
}

export function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}
