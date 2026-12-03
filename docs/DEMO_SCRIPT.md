# Demo Script — one review cycle, end to end (≈ 30 minutes)

Follows PDF §2.2 and the §3 flow chart. All people and data are fictional. The demo accounts are **local-only**.

- **Password for every demo account:** `Demo@2026!`
- **Email domain:** `@sample-alj.example.com`

**Before the demo:**
1. Run `.\scripts\start-backend.ps1` and `.\scripts\start-frontend.ps1`, then open http://localhost:3000.
2. For a clean state, re-seed first: `cd backend; .\.venv\Scripts\python.exe ..\database\seed\seed.py --reset`.
3. Use a desktop browser, which is needed for 9-box drag-and-drop.

> **AI label:** every AI panel shows **"Local demo AI — rule-based, not an LLM"**. Say so explicitly. The same panels call Amazon Bedrock in the AWS phase.

| # | Who (login) | Where | What to show | Talking point |
|---|---|---|---|---|
| 1 | `admin` | Home → **HR data import** | Upload `sample-data/employees_sample_with_errors.csv` → issues table + **AI data-quality check** → *Import 2 valid rows* | Validation before anything is saved; AI flags gaps and errors (p14) |
| 2 | `admin` | **Roles & permissions**, **Users**, **Settings** | Access matrix from the PDF; entity tags; readiness bands, 9-box labels and risk rules are configurable | Need-to-know access; definitions are open questions, so they are settings |
| 3 | `admin` | Try **Talent cards** (not in menu) or open `/talent/1` | "You do not have permission" | Admin has no talent-card access (matrix) |
| 4 | `hrbp.energy` (Dana Zahid, HRBP Energy & Industry Co.) | **Critical roles** → *Propose role* | Score the four criteria → save → **Submit for approval**. Only Energy & Industry roles are visible | HRBP proposes for their own entity only |
| 5 | `hrbp.energy` | Open the new role → **Risk** → *Suggest risk score* | AI risk with drivers and evidence links; HRBP cannot accept (approver only) | AI suggests, a named person decides |
| 6 | `programme.owner` (Rahul Okafor) | Home tasks → role → **Approve** (or *Return for revision* with a comment) → Risk → accept suggestion | Approval history tab | Propose → approve with a "No – revise" loop |
| 7 | `talent.lead` (Priya Okafor) | **Talent cards** → any successor → *Draft summary* → Accept or Edit. *Read report* on an un-read assessment → Accept | One-page summary (values excluded), stale flag; assessment strengths and gaps extracted from the PDF; *Export PDF* | Talent cards + assessment reader (p9) |
| 8 | `line.manager` (Hana Barakat, Finance Director EIC) | **Critical roles** → *Finance Director (EIC)* → **Successors** → *Suggest successors* → *Nominate…* with readiness + evidence | Nomination is "pending HR"; evidence is mandatory | Line manager proposes; evidence over nomination |
| 9 | `hrbp.energy` | Same role → accept the nomination → *Evidence check* on a Ready Now successor of **CR-020 Operations Director (EIC)** | Evidence check flags "Ready Now requires performance or assessment evidence" | HRBP reviews the slate; AI checks evidence (p9) |
| 10 | `hrbp.energy` → `programme.owner` | CR-020 → *Mark reviewed* → (PO) *Approve slate* | Slate history | Slate approval flow |
| 11 | `talent.lead` | **Talent review & 9-box** → *2026 Annual Talent Review* → *Calibration check*, *Build review pack* → Edit/Accept → *Start calibration* | Cross-entity grid; AI flags out-of-line ratings and entity skew; pack with risk roles and discussion points | Calibration assistant + review pack builder |
| 12 | `talent.lead` | Drag a person to another box → reason dialog → save; click the person → change history | Every change records a reason | Change history of every rating |
| 13 | `programme.owner` | Same cycle → **Sign off & lock** → try to drag → blocked | Locked results | Final sign-off |
| 14 | `programme.owner` | **Succession & risk** → risk table and **Org unit chart**; role **Succession chart** tab; *Explain risk* | Coverage, readiness, backup, gaps; flags (no successor, successor on many roles, retention) | Succession charts and risk (p7) |
| 15 | `hrbp.energy` | High-risk role → **3Bs actions** → *Suggest 3Bs option* → Accept → (PO) approve | Build / Buy / Borrow with reasons; top roles need Programme Owner sign-off | Each gap gets an owned decision |
| 16 | `line.manager` | **Talent cards** → *Faisal Khoury* → *Draft IDP → CR-018* → Accept → open the IDP → *Agree plan* | 70-20-10 activities from readiness gaps | IDP drafter |
| 17 | `employee` (Faisal Khoury) | **My profile & IDP** → update aspirations → *Agree plan* → update progress on an activity | No succession status or 9-box visible to the employee | Self-service; need-to-know |
| 18 | `talent.lead` | **Governance** → *Run reminder scan* → email outbox; *Progress summary* | Overdue actions and IDP activities; "done-when" checks; data owners | Governance and review cycle (p7) |
| 19 | `programme.owner` | **Dashboards** (filter by entity or function) → **Ask AI**: "Which Finance roles have no Ready Now successor?" | KPIs computed live, diversity, 9-box heatmap, AI usefulness table; answer links to records | Analytics and decision support |
| 20 | `hrbp.energy` | **Ask AI** with the same question | Only Energy & Industry roles in the answer | AI answers only from data the user can see |
| 21 | `exec.automotive` | Try `/roles/18` (EIC role) → 403; dashboards show only Automotive | Entity restriction for executives | Role + entity security |
| 22 | `assessor` | **Assessments** → upload a PDF for an assigned person; no other menus | Assessor sees nothing else | Optional assessment partner |
| 23 | `admin` | **Audit log** → filter `AI_DECISION`, `APPROVE`, `VIEW` | Every view, change, AI suggestion and decision | Full audit trail |

**Closing message:** all 10 capabilities shown on one system; 8 roles with enforced access; AI drafts, flags and suggests with reasons, and a person decides (see the AI usefulness table). Next step: Discovery sign-off of definitions (OPEN_QUESTIONS), then the AWS deployment per LOCAL_TO_AWS_MIGRATION.
