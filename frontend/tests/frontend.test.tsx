/**
 * Frontend unit/component tests (Vitest + Testing Library, jsdom).
 * Backend calls are stubbed at the fetch level; real integration is covered by
 * tests/backend (pytest) and the browser end-to-end run.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AISuggestionPanel } from "@/components/ai-panel";
import { DataState, StatusBadge } from "@/components/common";
import { api, ApiError, errorMessage, setUnauthorizedHandler } from "@/lib/api";
import type { AISuggestion } from "@/lib/types";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/home",
  useSearchParams: () => new URLSearchParams(),
  useParams: () => ({}),
}));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

function mockFetch(status: number, body: unknown) {
  const fn = vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
  vi.stubGlobal("fetch", fn);
  return fn;
}

function wrap(ui: React.ReactNode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>);
}

// ---------------------------------------------------------------- API client
describe("api client", () => {
  it("sends the CSRF header and same-origin credentials on writes", async () => {
    const f = mockFetch(200, { ok: true });
    await api.post("/api/x", { a: 1 });
    const [, init] = f.mock.calls[0];
    expect(init.headers["X-Requested-With"]).toBe("fetch");
    expect(init.credentials).toBe("same-origin");
    expect(init.body).toBe(JSON.stringify({ a: 1 }));
  });

  it("maps backend error envelopes to ApiError and readable validation messages", async () => {
    mockFetch(422, { error: { code: "validation_error", message: "Invalid input", details: [{ field: "email", message: "bad email" }] } });
    const err = await api.post("/api/employees", {}).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(422);
    expect(errorMessage(err)).toBe("email: bad email");
  });

  it("calls the unauthorized handler on 401 (session expiry)", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    mockFetch(401, { error: { code: "unauthorized", message: "Session expired" } });
    await api.get("/api/roles").catch(() => undefined);
    expect(handler).toHaveBeenCalled();
  });

  it("reports network failures clearly", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
    const err = await api.get("/api/health").catch((e) => e);
    expect(err.code).toBe("network_error");
  });
});

// ---------------------------------------------------------------- shared UI states
describe("DataState and badges", () => {
  it("renders loading, error (with retry) and empty states", () => {
    const refetch = vi.fn();
    const { rerender } = render(<DataState q={{ isLoading: true, error: null, data: undefined, refetch }}>{() => <p>data</p>}</DataState>);
    expect(screen.getByRole("status")).toHaveTextContent("Loading");
    rerender(<DataState q={{ isLoading: false, error: new ApiError(403, "forbidden", "No access"), data: undefined, refetch }}>{() => <p>data</p>}</DataState>);
    expect(screen.getByRole("alert")).toHaveTextContent("No access");
    fireEvent.click(screen.getByText("Retry"));
    expect(refetch).toHaveBeenCalled();
    rerender(<DataState q={{ isLoading: false, error: null, data: [] as number[], refetch }} empty={(d) => d.length === 0}>{() => <p>data</p>}</DataState>);
    expect(screen.getByText("Nothing to show yet")).toBeInTheDocument();
  });

  it("status badge always shows a text label (not colour alone)", () => {
    render(<StatusBadge value="READY_NOW" />);
    expect(screen.getByText("Ready now")).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------- AI suggestion panel
const suggestion: AISuggestion = {
  id: 7, feature: "talent_summary", subject_type: "employee", subject_id: 1, provider: "local-deterministic", model: "rules:talent_summary:v1",
  status: "PENDING",
  output: {
    narrative: "Summary text", structured: {}, evidence: [{ type: "employee", id: 1, label: "Talent card – A Person", link: "/talent/1" }],
    inferences: ["Trend improving"], missing: ["No assessment"], provider_label: "Local demo AI — rule-based, not an LLM",
    human_check: "AI suggests; a named person decides.",
  },
  final_output: null, decision_comment: null, duration_ms: 3, created_at: "2026-11-30T00:00:00Z", decided_at: null,
};

describe("AISuggestionPanel", () => {
  it("shows provider label, evidence links, inferences and missing data", () => {
    wrap(<AISuggestionPanel suggestion={suggestion} />);
    expect(screen.getByText(/not an LLM/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Talent card – A Person" })).toHaveAttribute("href", "/talent/1");
    expect(screen.getByText("Trend improving")).toBeInTheDocument();
    expect(screen.getByText("No assessment")).toBeInTheDocument();
  });

  it("Accept posts an ACCEPT decision to the backend", async () => {
    const f = mockFetch(200, { ...suggestion, status: "ACCEPTED" });
    const onDecided = vi.fn();
    wrap(<AISuggestionPanel suggestion={suggestion} onDecided={onDecided} />);
    fireEvent.click(screen.getByRole("button", { name: /accept/i }));
    await waitFor(() => expect(onDecided).toHaveBeenCalled());
    const [url, init] = f.mock.calls[0];
    expect(url).toBe("/api/ai/suggestions/7/decision");
    expect(JSON.parse(init.body).decision).toBe("ACCEPT");
  });

  it("Reject requires a reason before it can be confirmed", () => {
    mockFetch(200, {});
    wrap(<AISuggestionPanel suggestion={suggestion} />);
    fireEvent.click(screen.getByRole("button", { name: /reject/i }));
    const confirm = screen.getByRole("button", { name: /confirm reject/i });
    expect(confirm).toBeDisabled();
    fireEvent.change(screen.getByPlaceholderText(/reason for rejecting/i), { target: { value: "Not accurate" } });
    expect(confirm).toBeEnabled();
  });

  it("hides decision buttons when the user may only view", () => {
    wrap(<AISuggestionPanel suggestion={suggestion} canDecide={false} />);
    expect(screen.queryByRole("button", { name: /accept/i })).not.toBeInTheDocument();
    expect(screen.getByText(/another role must decide/)).toBeInTheDocument();
  });
});

// ---------------------------------------------------------------- permission-based navigation
vi.mock("@/lib/auth", () => ({
  useAuth: () => ({
    me: { full_name: "Test HRBP", roles: ["HRBP"], permissions: ["role.view", "card.view", "slate.view", "chart.view", "analytics.view", "directory.view", "import.run"] },
    can: (...p: string[]) => p.some((x) => ["role.view", "card.view", "slate.view", "chart.view", "analytics.view", "directory.view", "import.run"].includes(x)),
    logout: vi.fn(),
  }),
}));

describe("AppShell navigation", () => {
  it("shows only items the user's permissions allow (convenience only — API enforces)", async () => {
    const { AppShell } = await import("@/components/app-shell");
    render(<AppShell><p>content</p></AppShell>);
    expect(screen.getAllByRole("link", { name: /critical roles/i }).length).toBeGreaterThan(0);
    expect(screen.getAllByRole("link", { name: /dashboards/i }).length).toBeGreaterThan(0);
    expect(screen.queryByRole("link", { name: /audit log/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /^users$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /settings/i })).not.toBeInTheDocument();
  });
});
