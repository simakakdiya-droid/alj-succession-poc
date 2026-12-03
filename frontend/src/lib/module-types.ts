export type RiskDriver = { code: string; label: string; points: number };
export type RiskStats = { successors: number; ready_now: number; ready_soon: number; ready_later: number; has_backup: boolean; overused_successor_ids: number[] };
export type ComputedRisk = { level: string; points: number; drivers: RiskDriver[]; flags: string[]; stats: RiskStats };

export type RoleRow = {
  id: number;
  code: string;
  title: string;
  status: string;
  entity: { id: number; name: string };
  function: { id: number; name: string };
  level: { id: number; code: string; name: string };
  incumbent: { id: number; full_name: string; job_title: string } | null;
  description: string | null;
  requirements: string | null;
  required_skills: { skill: string; level: number }[];
  scores: { strategic_importance: number; business_impact: number; vacancy_risk: number; continuity_need: number };
  criticality_score: number;
  risk_level: string | null;
  computed_risk?: ComputedRisk;
  updated_at: string;
};

export type RoleDetail = RoleRow & {
  history: { action: string; from: string | null; to: string; comment: string | null; by: string; at: string }[];
  can: { edit: boolean; submit: boolean; approve: boolean; confirm_risk: boolean; retire: boolean; ai_risk: boolean; view_succession: boolean };
};

export type SlateEntry = {
  id: number;
  employee: { id: number; full_name: string; job_title: string; entity: string; level: string; retention_risk: string; can_view_card: boolean };
  readiness: string;
  is_emergency_backup: boolean;
  rank: number;
  rationale: string | null;
  status: string;
  other_slates: number;
  evidence: { id: number; type: string; ref_id: number | null; description: string }[];
};

export type SlateView = {
  role: { id: number; code: string; title: string; status: string; entity: string; level: string; risk_level: string | null; incumbent: { id: number; full_name: string } | null };
  slate: { id: number; status: string; review_comment: string | null; approved_at: string | null } | null;
  entries: SlateEntry[];
  risk: ComputedRisk;
  history: { action: string; from: string | null; to: string; comment: string | null; by: string; at: string }[];
  can: { edit: boolean; propose: boolean; approve: boolean; submit: boolean; review: boolean };
};

export type Action3B = {
  id: number;
  role: { id: number; code: string; title: string; entity: string; level: string };
  decision_type: string;
  gap_description: string;
  rationale: string;
  owner: { id: number; full_name: string };
  due_date: string;
  status: string;
  overdue: boolean;
  requires_po_signoff: boolean;
  idp_id: number | null;
  can: { approve: boolean; edit: boolean };
};

export type IDPActivity = {
  id: number; category: string; activity_type: string; title: string; description: string | null; gap_ref: string | null;
  owner_name: string | null; milestone: string | null; target_date: string; status: string; progress_pct: number;
  progress_note: string | null; overdue: boolean;
};

export type IDP = {
  id: number;
  employee: { id: number; full_name: string; job_title: string; entity: string };
  target_role_id: number | null;
  title: string;
  objective: string | null;
  gaps: { skill: string; current: number | null; required: number | null }[];
  status: string;
  manager_agreed: boolean;
  employee_agreed: boolean;
  start_date: string;
  target_date: string;
  progress: number;
  mix: Record<string, number>;
  overdue_activities: number;
  activities: IDPActivity[];
  can?: { edit: boolean; own: boolean; agree_manager?: boolean; agree_employee?: boolean };
};
