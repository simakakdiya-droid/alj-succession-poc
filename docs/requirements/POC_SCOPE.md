# POC Scope and Proposed Architecture

**Status:** PROPOSED. Awaiting approval before Stage 3 (foundation build).

## 1. In scope: what will work locally

| # | Capability | Built | Local AI behaviour (deterministic, labelled) |
|---|---|---|---|
| F | Foundation | Local login (8 demo roles), RBAC + entity scope enforced in API, org structure, employees, CSV/XLSX import with validation and preview, settings (rating scales, readiness bands, 9-box labels, risk weights), audit log, role-based home | Data-quality check: missing fields, duplicates, odd values, with a narrative |
| 1 | Critical roles | Register by entity/level, 4-criteria scoring, Draft → Proposed → Approved / Returned with comments | Risk level from A-14 rules, with listed drivers |
| 2 | Successors & readiness | Slates, multiple successors, Ready Now / Soon / Later, emergency backup, evidence items, HRBP review, PO/Exec approval | Successor suggestions (skills/experience/performance match across entities); evidence check (band vs evidence rules) |
| 3 | Talent cards | Full profile, history, mobility and aspirations (self-service), development, readiness, values notes, PDF export | One-page summary from card data, with stale-detection |
| 4 | Talent review & 9-box | Cycle set-up, drag-and-drop 9-box, calibration mode across entities, mandatory reasons, change history, sign-off and lock | Calibration flags (performance mismatch, entity rating skew); review pack builder (editable) |
| 5 | Assessment & values | PDF upload (HR / Assessor for assigned people), extracted strengths and gaps, values notes by reviewers (no score) | Assessment reader from text extraction; TL confirms |
| 6 | Charts & risk | React Flow succession chart per role and per org unit; risk flags | Plain-language risk drivers |
| 7 | Analytics | ECharts dashboards: role risk, coverage, pipeline, readiness mix, diversity, bench strength, AI usefulness; filters entity/level/function | Ask-a-question: intent matching over a fixed set of scoped query templates, with links to records. Unrecognised questions get an honest "cannot answer" |
| 8 | 3Bs | Gap → Build/Buy/Borrow decision with rationale, owner, due date, status; top-role PO sign-off | Advisor: urgency vs time-to-readiness heuristics |
| 9 | IDPs | 70-20-10 activities, milestones, owners, target dates, progress, manager and employee agreement | IDP drafter from gaps |
| 10 | Governance | Cycle status, owners, governance tracker, overdue scan → in-app notifications + email outbox, audit viewer | Cycle progress summary |

Every AI output carries `provider: "local-deterministic"`. The UI shows a badge reading **"Local demo AI — rule-based, not an LLM"**. Every output has Accept / Edit / Reject, evidence links, and is recorded in `ai_suggestions` and the audit log.

## 2. Local substitutes for target services

| Target (PDF) | Local POC | Abstraction |
|---|---|---|
| Cognito + ALJ SSO | Local users, bcrypt, JWT in httpOnly cookie | `AuthProvider` |
| Aurora PostgreSQL + pgvector | PostgreSQL 18.3 on :5433 (no pgvector) | SQLAlchemy + Alembic |
| Bedrock Claude / Titan + Guardrails | Local deterministic provider; Bedrock adapter coded, inactive | `AIProvider` |
| Textract | pypdf text extraction (digital PDFs) | `DocumentReader` |
| S3 (encrypted) | `storage/` folder in project | `StorageProvider` |
| EventBridge / SQS / Lambda / SES | In-process periodic task + manual trigger; email outbox table | `Notifier`, job functions |
| CloudWatch | Structured JSON logs to console/file | logging config |
| Secrets Manager / KMS | `.env` (git-less, local) | settings loader |
| HRIS connector | CSV/XLSX import | `HRISConnector` |
| Amplify / ECS / CDK / GitHub Actions | `npm run dev` / `uvicorn` scripts | — (documented only) |

## 3. Deferred and external (not built)
- Module 1 workshops, wireframes, sign-offs and AWS accounts (**External**). Replaced by the assumption and question registers.
- Real Bedrock calls, Guardrails, Titan embeddings, LangGraph, Textract, SES, CDK and AWS hosting (**Deferred**, documented in LOCAL_TO_AWS_MIGRATION).
- Scanned-PDF OCR. Arabic/RTL. Native mobile.

## 4. Proposed architecture (modular monolith)

```
Browser ──► Next.js (localhost:3000)
              │  /api/* rewrite (same-origin → httpOnly cookie, no CORS exposure)
              ▼
           FastAPI (localhost:8000)
              ├─ core: config, db session, security (JWT, bcrypt), errors, logging
              ├─ policy: permission matrix + entity/team/own scoping (single source)
              ├─ audit: middleware + explicit view/change events (append-only)
              ├─ modules: org · employees · imports · critical_roles · talent_cards
              │           assessments · succession · reviews(9-box) · actions_3b
              │           idps · analytics · governance · ai_assistant
              ├─ ai: AIProvider (LocalDeterministic | Bedrock), context builder
              │      (scoped repos, PII-minimised), output labelling, suggestion store
              └─ providers: Storage(Local|S3) · DocumentReader(pypdf|Textract)
                            Notifier(outbox|SES) · HRISConnector(CSV|…)
              ▼
           PostgreSQL 18 :5433  db=alj_succession_poc  role=alj_poc
```

**Key design rules:**
- Every router uses `require(permission)` plus scoped repository queries. The frontend hides controls only as a convenience.
- The AI context builder only ever calls the same scoped repositories, so AI cannot read beyond the user's scope.
- AI has no write path to business tables. Acceptance is a separate user API call that writes the accepted or edited value.
- State machines (role, slate, cycle, 3Bs, IDP) live in the backend with transitions validated and audited.
- Next.js uses the App Router, a TypeScript central API client (`lib/api.ts`) and TanStack Query for loading and error states. No business data in localStorage.

## 5. Stack and versions to install (project-local)
- **Backend (Python 3.12 venv):** fastapi, uvicorn, sqlalchemy 2, alembic, psycopg[binary] 3, pydantic-settings, bcrypt, pyjwt, python-multipart, openpyxl (XLSX import), pypdf + pillow (installed), reportlab (PDF export), pytest, httpx. boto3 is optional and only loaded if `AI_PROVIDER=bedrock`.
- **Frontend:** Next.js (current stable, 16.x) + React 19 + TypeScript, Tailwind, shadcn/ui, @tanstack/react-query, echarts + echarts-for-react, @xyflow/react (React Flow), zod, react-hook-form, vitest + @testing-library/react (component tests).
- **E2E:** no Playwright, as instructed. Browser E2E runs through the Chrome automation available to the developer, with executed steps recorded in the test report, plus API-level end-to-end scenario tests in pytest.
- **Test database:** a separate `alj_succession_poc_test` database owned by `alj_poc`, created with the same approved method.

## 6. Build order
1. **Foundation:** scaffold, DB migrations, auth, policy, audit, org/employees, settings, seed and import. Verify login, scoping and persistence.
2. **Critical roles + talent cards + assessments/values.**
3. **Succession slates, readiness, evidence, charts, risk.**
4. **Review cycles, 9-box, calibration, sign-off.**
5. **3Bs and IDPs.**
6. **AI features** wired into each module. The provider is built in step 1 and the features are added per module, as the PDF requires.
7. **Analytics, governance, notifications, Q&A.**
8. **Testing, security review, documentation, demo run.**

## 7. Sample data plan (fictional, matches PDF §7.1)
- 4 entities: Group Corporate, Automotive Distribution Co., Energy & Industry Co., Financial Services Co.
- Functions: Executive, Finance, HR, Operations, Sales, IT. Levels L1–L5.
- ~200 employees with 3 years of performance history, potential ratings, skills, experience, gender and nationality group, date of birth, retention risk and mobility. All generated with fixed seeds.
- ~30 critical roles across Group, Finance and HR. Slates in mixed states, including deliberate gaps for risk demos.
- One **completed past review cycle** (signed off) and one **open current cycle**.
- ~40 generated assessment PDFs with fictional providers.
- 8+ demo users, at least one per role, with entity tags designed to demonstrate access restrictions (e.g. an HRBP for Energy only).
