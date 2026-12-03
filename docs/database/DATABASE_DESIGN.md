# Database Design

- **Engine:** PostgreSQL 18.3 (local, port 5433).
- **Databases:** `alj_succession_poc` (demo) and `alj_succession_poc_test` (automated tests), both owned by the non-superuser role `alj_poc`.
- **Migrations:** Alembic, in `database/migrations/versions/`:
  - `c30d9fa1dc83` initial schema, plus the `pg_trgm` extension and the append-only audit trigger.
  - `c068732d9505` widens `email_outbox.status` and adds the entity data-owner FK.
- **Seed:** `database/seed/seed.py` (deterministic, fictional).

**Conventions:**
- Integer surrogate keys.
- `created_at` / `updated_at` / `created_by_id` / `updated_by_id` on business tables (the `Audited` mixin).
- String enums guarded by `CHECK` constraints.
- FK columns indexed.
- JSONB only for flexible, non-relational payloads (settings, skills required by a role, IDP gaps, AI output and evidence, import rows).

## Tables (37)

| Area | Table | Purpose / key constraints |
|---|---|---|
| Organisation | `entities` | ALJ entities (fictional). `data_owner_user_id` → users (governance owner) |
| | `functions`, `job_levels` | Functions; leadership levels L1-L5 with `rank` |
| | `employees` | Master data: role, grade, entity, function, level, `manager_id` (reporting line), location, hire date, DOB, gender, nationality group, retention risk, mobility, aspirations. Unique `employee_no` and `email`. GIN trigram index on `full_name` |
| | `employee_skills` | (employee, skill) unique, proficiency 1-5 |
| | `experiences` | Internal and external experience history |
| | `performance_records` | (employee, year) unique, rating 1-5 |
| | `potential_records` | (employee, year) unique, LOW/MEDIUM/HIGH |
| Identity & access | `users` | Local login. bcrypt hash, `token_version` (revocation), lockout fields, optional link to employee (unique) |
| | `roles`, `user_roles` | Eight roles; M:N assignment |
| | `user_entities` | Entity tags (scope for HRBP / Executive Reviewer) |
| | `role_permissions` | (role, permission) → scope. CHECK scope in GLOBAL/ENTITY/TEAM/TEAM_SELF/OWN/ASSIGNED |
| | `assessor_assignments` | Assessment Partner → assigned employees |
| | `app_settings` | Key → JSONB (readiness bands, scales, 9-box labels, risk rules, top roles, principles, visibility, evidence rules) |
| Critical roles | `critical_roles` | Register. Four criteria 1-5 (CHECK), `criticality_score`, confirmed `risk_level`, status DRAFT/PROPOSED/APPROVED/RETURNED/RETIRED, `required_skills` JSONB |
| Succession | `succession_slates` | One per role (unique). Status DRAFT/SUBMITTED/REVIEWED/APPROVED/RETURNED; reviewer and approver stamps |
| | `slate_entries` | (slate, employee) unique. Readiness READY_NOW/SOON/LATER. **Partial unique index: one active emergency backup per slate**. Status PROPOSED/ACTIVE/REMOVED |
| | `readiness_evidence` | Typed evidence per entry (PERFORMANCE / POTENTIAL / ASSESSMENT / EXPERIENCE / NOTE / FILE / NINE_BOX) |
| Assessments & values | `files` | Stored file metadata (storage key, SHA-256, size, type) |
| | `assessments` | Type, provider, date, file, score, strengths and gaps (JSONB), role fit, `extract_status` NONE/PENDING_REVIEW/CONFIRMED |
| | `values_notes` | Human-recorded values / leadership principles. **No score column by design** |
| | `talent_summaries` | HR-approved one-page summary + `source_hash` for staleness |
| Talent review | `review_cycles` | Status DRAFT/OPEN/CALIBRATION/SIGNED_OFF/CLOSED, scope entities, dates, owner, sign-off stamp |
| | `cycle_participants` | Reviewers and facilitator |
| | `nine_box_placements` | (cycle, employee) unique. Performance and potential 1-3; status PROPOSED/CALIBRATED/FINAL |
| | `calibration_changes` | Immutable history: from → to, reason, who, when |
| | `review_packs` | Finalised (human-edited) review packs |
| Actions | `actions_3b` | BUILD/BUY/BORROW, gap, rationale, owner, due date, status, `requires_po_signoff`, link to IDP and AI suggestion |
| | `idps` | Per employee, optional target role. Gaps JSONB, manager/employee agreement flags, status |
| | `idp_activities` | Category EXPERIENCE/EXPOSURE/EDUCATION (70-20-10), type, milestone, target date, status, progress 0-100 |
| Governance & AI | `approval_records` | Generic approval history (subject type/id, action, from → to, comment, user) |
| | `ai_suggestions` | Feature, subject, provider, model, evidence JSONB, output JSONB, status PENDING/ACCEPTED/EDITED/REJECTED, final output, decider, duration (model invocation log) |
| | `notifications` | In-app reminders; `dedupe_key` unique (per item per day) |
| | `email_outbox` | Local SES stand-in: `NOT_SENT_LOCAL` |
| | `import_batches` | Validated / committed imports, issues JSONB, normalised rows |
| | `audit_log` | Append-only (trigger `trg_audit_log_append_only` raises on UPDATE/DELETE). Who / what / when / IP / details |

## Integrity rules enforced in the database
- Score ranges (1-5, 1-3), enum values, progress 0-100.
- One emergency backup per slate (partial unique index).
- One placement per employee per cycle; one slate per role; one performance record per employee-year.
- The audit log cannot be modified or deleted.

## Integrity rules enforced in the API
- Workflow transitions (role, slate, cycle, 3Bs, IDP).
- Evidence required for readiness.
- A reason is required for calibration and readiness changes.
- Locked cycles cannot be edited.
- Only one open review cycle at a time.
- An employee cannot be their own manager or their own successor.

## Data retention and privacy (POC)
- All data is fictional.
- No real PII. Contact details are synthetic `@sample-alj.example.com` addresses.
- Diversity attributes (gender, nationality group) exist only to demonstrate the fairness and diversity dashboards (Q-BUS-15).
