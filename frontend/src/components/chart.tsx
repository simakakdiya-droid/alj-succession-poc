"use client";

import dynamic from "next/dynamic";

// Apache ECharts (PDF §6.2) — client-only render.
const ReactECharts = dynamic(() => import("echarts-for-react"), { ssr: false, loading: () => <div className="h-full animate-pulse rounded bg-muted" /> });

/** Palette (dataviz reference instance): categorical slots in fixed order, one sequential hue,
 * reserved status colours (always paired with text labels). */
export const VIZ = {
  series: ["#257de0", "#f47230", "#00b894"],
  seq: ["#dbeafe", "#93c5fd", "#60a5fa", "#2563eb", "#1e3a8a"],
  status: { HIGH: "#dc2626", MEDIUM: "#d97706", LOW: "#15803d" } as Record<string, string>,
  text: "#334155",
  muted: "#94a3b8",
  grid: "#e2e8f0",
};

export const baseAxis = {
  axisLine: { lineStyle: { color: VIZ.grid } },
  axisTick: { show: false },
  axisLabel: { color: VIZ.text, fontSize: 11 },
  splitLine: { lineStyle: { color: VIZ.grid } },
};

export function Chart({ option, height = 260, label }: { option: Record<string, unknown>; height?: number; label: string }) {
  return (
    <div style={{ height }} role="img" aria-label={label}>
      <ReactECharts option={{ textStyle: { fontFamily: "Segoe UI, system-ui, sans-serif" }, animationDuration: 300, ...option }} style={{ height: "100%", width: "100%" }} notMerge />
    </div>
  );
}
