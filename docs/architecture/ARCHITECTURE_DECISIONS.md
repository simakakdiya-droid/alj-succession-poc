# Architecture Decision Records

| ID | Decision | Context / reason | Consequences |
|---|---|---|---|
| ADR-001 | **Modular monolith** (one FastAPI app, one Next.js app) | Tight timeline and a single team. PDF targets one ECS service | Simple to run and test. Modules are separated by router and service and can be split later |
| ADR-002 | **Local-first, no Docker, no Git** | Brief §3. Docker not installed | Start scripts in `scripts/`. Reproducible through `setup.ps1` |
| ADR-003 | **PostgreSQL 18 on the existing local server (:5433)** with a dedicated role and databases | Already installed and running. No impact on other databases | The `alj_poc` role is not a superuser. A separate `_test` database isolates tests |
| ADR-004 | **No pgvector** dependency; rule plus `pg_trgm` matching for successor search | pgvector not installed locally (ENVIRONMENT_ASSESSMENT) | Less "semantic" search. Titan embeddings + pgvector are an Aurora upgrade path (A-29) |
| ADR-005 | **Same-origin proxy** (Next.js rewrites `/api/*`) + `httpOnly` JWT cookie + CSRF header | Keeps tokens away from JS and avoids exposing CORS | The backend also accepts Bearer tokens for API clients and tests. The login JSON also returns the token (see KNOWN_ISSUES) |
| ADR-006 | **Turn off Next 16 Cache Components / partial prefetching** | Every page is authenticated and per-user, with client-side fetching | No prerendered per-user data. Simple client data flow |
| ADR-007 | **Permission matrix in the database (`role_permissions`)**, seeded from code, editable by Admin | Brief asks for permission management. PDF matrix must be traceable | Admin can change access at runtime (audited). Removing Admin's own user-management permission is blocked |
| ADR-008 | **Scope-based filtering** (`ScopeSet.filter`) as the single enforcement primitive | Role plus entity rules (PDF §2) must apply everywhere, including AI | Uniform and testable. Line Manager team computed with a recursive CTE per request |
| ADR-009 | **AI = deterministic facts + provider narration** | No Bedrock access. Explainability and human control are required | Local output is honest and reproducible. Bedrock only rephrases facts, which limits hallucination risk |
| ADR-010 | **AI suggestion lifecycle with appliers** | "No automated decisions" (§5.1) | AI has no write path. Accepting or editing runs domain logic with the decider's permissions. Usefulness metric comes for free |
| ADR-011 | **Rules and thresholds in admin settings** (readiness bands, scales, 9-box labels, risk weights, top roles) | The PDF leaves definitions open (OPEN_QUESTIONS) | ALJ can change definitions without code changes. Defaults documented as assumptions |
| ADR-012 | **Append-only audit log enforced by a DB trigger** | Audit integrity | Even the application role cannot update or delete audit rows |
| ADR-013 | **Local stand-ins behind interfaces**: Storage (local folder), DocumentReader (pypdf), Notifier (notifications + email_outbox), HRISConnector (file import), background job (asyncio task) | AWS services out of scope locally | Each maps one-to-one to an AWS service in the migration plan |
| ADR-014 | **ECharts + React Flow** for visuals | Named in PDF §6.2 | Matches the target stack |
| ADR-015 | **Native HTML5 drag-and-drop** for the 9-box | Avoids another dependency | Desktop and tablet with mouse or pen. Touch DnD is limited. Placements can also be edited through the API |
| ADR-016 | **Playwright not installed** (declined by user). Browser E2E planned via Claude-in-Chrome automation, plus a full API end-to-end scenario test | User decision. Chrome extension not connected during the build | Browser E2E evidence pending (KNOWN_ISSUES K-01) |
