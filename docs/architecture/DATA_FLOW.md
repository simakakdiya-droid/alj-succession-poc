# Data Flows

## 1. Authenticated request
```mermaid
sequenceDiagram
  participant B as Browser
  participant N as Next.js (:3000)
  participant A as FastAPI (:8000)
  participant P as PostgreSQL
  B->>N: POST /api/auth/login {email,password}
  N->>A: proxy
  A->>P: user lookup, bcrypt verify, failed-login counter
  A-->>B: Set-Cookie alj_session (httpOnly, SameSite=Lax) + audit LOGIN
  B->>N: GET /api/roles (cookie)
  N->>A: proxy
  A->>A: decode JWT, check token_version, load Principal (roles→permissions→scopes)
  A->>P: SELECT … WHERE <scope filter>
  A-->>B: rows within role/entity scope
```

## 2. HR data import (PDF p13-14)
Upload CSV/XLSX → parse (≤5,000 rows, ≤10 MB) → validate and run the data-quality check (missing, duplicate, unknown code, odd value, out-of-scope) → `import_batches` row (VALIDATED, normalised rows held) → AI data-quality suggestion → user commits → upsert employees by `employee_no` + reporting lines → audit `IMPORT_COMMIT`.

## 3. AI suggestion (every AI feature)
```mermaid
sequenceDiagram
  participant U as User
  participant A as API
  participant F as Feature rules
  participant V as AIProvider
  participant P as DB
  U->>A: POST …/ai/<feature>
  A->>A: permission + scope check on subject
  A->>F: read scoped facts (no values notes, PII minimised)
  F->>V: narrate(facts, local_text)
  V-->>F: text + provider/model label
  F->>P: INSERT ai_suggestions (PENDING, evidence, inferences, missing) + audit AI_SUGGEST
  A-->>U: suggestion (no business data changed)
  U->>A: POST /api/ai/suggestions/{id}/decision ACCEPT|EDIT|REJECT
  A->>A: decider permission check → applier (e.g. set risk level / save summary / create IDP)
  A->>P: business change + suggestion status + audit AI_DECISION (one transaction)
```

## 4. Succession lifecycle
Critical role DRAFT → PROPOSED → (RETURNED ↺) → APPROVED (slate auto-created) → nominations (Line Manager = PROPOSED, HR = ACTIVE, ≥1 evidence) → slate SUBMITTED → REVIEWED (HRBP) → APPROVED (Programme Owner / Executive Reviewer). Any later change re-opens the slate to DRAFT.

## 5. Talent review
Cycle DRAFT → OPEN (manager proposals) → CALIBRATION (every change records a `calibration_changes` row with its reason) → SIGNED_OFF (all placements FINAL, locked: edits return 409) → CLOSED.

## 6. Actions
- High-risk or gap role → 3Bs decision (PROPOSED → APPROVED by Talent Lead, or by Programme Owner for top roles → IN_PROGRESS → DONE).
- BUILD → IDP (DRAFT → manager + employee agree → AGREED → ACTIVE → COMPLETED when all activities are done). The employee updates progress on their own activities.

## 7. Reminders
An hourly in-process job (or "Run reminder scan" in Governance) finds overdue 3Bs actions, overdue IDP activities, and cycles ending within 14 days. It creates `notifications` and `email_outbox` rows, de-duplicated per item per day. Nothing is emailed locally.

## 8. Analytics
`/api/analytics/summary` computes every KPI live from persisted rows inside the caller's `analytics.view` scope, with entity, function and level filters. There are no cached aggregates.
