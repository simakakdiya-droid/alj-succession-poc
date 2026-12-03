export type Me = {
  id: number;
  email: string;
  full_name: string;
  employee_id: number | null;
  roles: string[];
  entity_ids: number[];
  permissions: string[];
};

export type Ref = { id: number; name: string; code?: string };

export type DirectoryRow = {
  id: number;
  employee_no: string;
  full_name: string;
  job_title: string;
  grade: string;
  entity: Ref;
  function: Ref;
  level: Ref & { code: string };
  location: string;
  manager_id: number | null;
  is_active: boolean;
  can_view_card: boolean;
};

export type Page<T> = { total: number; page: number; page_size: number; items: T[] };

export type Evidence = { type: string; id: number | string; label: string; link?: string | null };

export type AISuggestion = {
  id: number;
  feature: string;
  subject_type: string;
  subject_id: number | null;
  provider: string;
  model: string;
  status: "PENDING" | "ACCEPTED" | "EDITED" | "REJECTED";
  output: {
    narrative: string;
    structured: Record<string, unknown>;
    evidence: Evidence[];
    inferences: string[];
    missing: string[];
    provider_label: string;
    human_check: string;
  };
  final_output: Record<string, unknown> | null;
  decision_comment: string | null;
  duration_ms: number;
  created_at: string;
  decided_at: string | null;
};

export const ROLE_LABELS: Record<string, string> = {
  ADMIN: "System Administrator",
  PROG_OWNER: "Succession Programme Owner",
  TALENT_LEAD: "Talent Management Lead",
  HRBP: "HR Business Partner",
  EXEC: "Executive Reviewer",
  LINE_MGR: "Line Manager / Role Holder",
  EMPLOYEE: "Employee",
  ASSESSOR: "Assessment Partner",
};

export const READINESS_LABEL: Record<string, string> = {
  READY_NOW: "Ready Now (0–1 yr)",
  READY_SOON: "Ready Soon (1–2 yrs)",
  READY_LATER: "Ready Later (3–5 yrs)",
};
