# Solution Architecture — ALJ Succession Management AI POC

_Status: as implemented locally (Stage 3-7). AWS components are target-state only — see `LOCAL_TO_AWS_MIGRATION.md`._

## 1. Overview
A **modular monolith**:
- **Next.js 16 / React 19 / TypeScript** web app.
- **FastAPI (Python 3.12)** API.
- **PostgreSQL 18** database.

All three run on the developer machine. The browser talks only to Next.js on `:3000`. Next.js rewrites `/api/*` to FastAPI on `:8000`, so the session cookie is first-party and `httpOnly`, and the backend is never called cross-origin by the UI.

```
Browser ─► Next.js :3000 (UI, /api/* proxy) ─► FastAPI :8000 ─► PostgreSQL 18 :5433 (alj_succession_poc)
                                                    ├─ AIProvider ─ LocalDeterministic (active) | Bedrock (coded, inactive)
                                                    ├─ StorageProvider ─ LocalStorage ./storage (S3 later)
                                                    ├─ DocumentReader ─ pypdf (Textract later)
                                                    ├─ Notifier ─ notifications + email_outbox (SES later)
                                                    └─ HRISConnector ─ CSV/XLSX import (SuccessFactors/Workday/Oracle later)
```

## 2. Frontend
| Concern | Implementation |
|---|---|
| Framework | Next.js 16 App Router (`src/app`). Authenticated pages under the `(app)` route group with the `AppShell` layout |
| Rendering | Client components fetching via **TanStack Query**. Cache Components turned off (ADR-006) |
| API access | Single client `src/lib/api.ts`: same-origin `fetch`, `X-Requested-With: fetch` CSRF header, error envelope → `ApiError`, 401 → redirect to login |
| Auth state | `src/lib/auth.tsx` (`/api/auth/me`). The `can(perm)` / `hasRole` helpers only hide UI; the backend enforces access |
| UI kit | Tailwind 4 + shadcn/ui (Base UI primitives), lucide icons. Native `<select>` for simple, testable forms |
| Charts | Apache ECharts (`echarts-for-react`) for dashboards, React Flow (`@xyflow/react`) for succession charts, a custom drag-and-drop 9-box (HTML5 DnD) |
| Shared states | `DataState` (loading / error+retry / empty), toasts (sonner), `AISuggestionPanel` (Accept / Edit / Reject + evidence) |
| No browser storage | Business data is never put in local or session storage. The only client state is the React Query cache |

## 3. Backend
| Layer | Location | Notes |
|---|---|---|
| Config | `app/core/config.py` | pydantic-settings, `backend/.env` |
| DB | `app/core/db.py`, `app/models/__init__.py` | SQLAlchemy 2, 37 tables, Alembic migrations in `database/migrations` |
| Errors | `app/core/errors.py` | Uniform `{"error":{code,message,details}}`. Unhandled errors return 500 without internals |
| AuthN | `app/auth/provider.py`, `app/core/security.py`, `app/auth/deps.py` | `AuthProvider` protocol, `LocalAuthProvider` (bcrypt), JWT HS256 (60 min, `token_version` revocation), lockout after 5 failures |
| AuthZ | `app/policy/matrix.py`, `app/policy/principal.py` | Permission matrix (PDF §2.1) seeded into `role_permissions`. `Principal.scope(perm)` returns a `ScopeSet` (GLOBAL / ENTITY / TEAM / TEAM_SELF / OWN / ASSIGNED) applied as SQL filters |
| Audit | `app/audit/service.py` | Same-transaction audit rows. View events for sensitive records. Append-only enforced by a DB trigger |
| Modules | `app/routers/*.py` | auth, me, admin, org, imports, roles, talent, assessments, succession, reviews, actions (3Bs+IDP), insights (analytics, assistant, governance), ai, audit |
| Services | `app/services/*` | risk rules, talent card aggregation, settings, imports, scoping helpers |
| AI | `app/ai/provider.py`, `service.py`, `features.py` | 12 features, suggestion lifecycle, appliers, viewers |
| Jobs | `insights.overdue_scan_loop` | Hourly in-process task plus a manual trigger (EventBridge+Lambda later) |

## 4. Authorization model
- **Role-based.** Eight roles, each with a permission set taken from the PDF access matrix.
- **Entity-based.** Each permission has a scope. HRBP and Executive Reviewer use ENTITY (their tagged entities). Line Manager uses TEAM (recursive reporting line) or TEAM_SELF (roles they hold or that sit in their team). Employee uses OWN. Assessment Partner uses ASSIGNED.
- **Field-level projection.**
  - Employee: limited own card, no succession or 9-box data unless the setting is enabled.
  - Executive Reviewer / Line Manager: assessment summary only.
  - Assessment Partner: upload metadata only.
- **Enforcement.** Every endpoint calls `p.require(...)` or `require_role/require_employee`, and every list query applies `scope.filter(entity_col, employee_col)`.
- **AI respects the same scope** because feature context is built through the same scoped queries. Successor suggestions only consider people in the caller's `card.view` scope (A-39).

## 5. AI design
- **Pipeline:** scoped facts → deterministic rules → `AIProvider.narrate()` → `ai_suggestions` row (PENDING) with evidence links, inferences, missing data, provider, model and duration.
- **Human decision:** `POST /api/ai/suggestions/{id}/decision` (ACCEPT / EDIT / REJECT, reason required to reject). A feature-specific **applier** runs only on accept or edit, with the decider's permissions. For example, risk-level confirmation requires `role.approve`, and a summary becoming shareable requires `card.edit`.
- **Labelling:** `LocalDeterministicProvider` outputs are labelled "Local demo AI — rule-based, not an LLM" in the API (`provider`, `model`, `provider_label`) and in the UI.
- **Bedrock:** `BedrockProvider` sends PII-minimised facts with a system prompt that forbids adding facts or scoring values. It is coded but inactive.
- **Prompt-injection guard:** record text is treated as data. The assessment reader and the assistant detect instruction-like text and report it as ignored. The assistant matches intents to fixed, permission-scoped query templates and never executes free text.

## 6. Data
See `docs/database/DATABASE_DESIGN.md` and `ERD.md`. Highlights:
- CHECK constraints on enums.
- A partial unique index for one emergency backup per slate.
- A trigram index on names.
- JSONB for settings, required skills, IDP gaps and AI outputs.
- An append-only audit trigger.

## 7. Error handling and logging
- The backend returns typed error codes. The frontend shows the message in a toast or an inline alert, with a retry option on lists.
- Logs are JSON-style lines to stdout. Passwords and tokens are never logged, and audit details redact `password` / `token` / `secret` keys.

## 8. Security boundaries
1. Browser ↔ Next.js: same-origin, `httpOnly` cookie, SameSite=Lax, CSRF header on writes.
2. Next.js ↔ FastAPI: localhost only, and the backend URL is server-side config.
3. FastAPI ↔ PostgreSQL: the dedicated non-superuser role `alj_poc` owns only its own databases.
4. The AI provider receives no DB handle and no direct identifiers. Assessment text is parsed by rules only.

See `docs/SECURITY_REVIEW.md` for the full review.
