# Test Strategy

## Objectives
Prove the POC success criteria (PDF §9) with executed evidence:
- All 10 capabilities work end-to-end.
- All 8 roles are tested, and no one sees data outside their role or entity.
- AI output always carries reasons and sources and never takes effect without human approval.
- Analytics reflect persisted data.

## Levels
| Level | Scope | Tooling | Data |
|---|---|---|---|
| Backend API / integration | Every router through HTTP (TestClient), real PostgreSQL, real migrations, real policy and audit | pytest | `alj_succession_poc_test`, re-seeded with the fictional generator at the start of each run |
| Access-control matrix | Direct API calls per role (bypassing the UI) for each protected area; entity, team and assigned scopes; field projections | pytest (parametrised) | seeded demo users for all 8 roles |
| AI behaviour | Lifecycle (pending → decision), approver permissions, no-write guarantee, scope of retrieval, values exclusion, injection handling, provider labelling | pytest | seeded + uploaded fictional PDFs |
| End-to-end scenario | Brief §11 steps 1-15 across Admin, Talent Lead, HRBP, Programme Owner, Executive Reviewer, Line Manager, Employee | pytest (`tests/e2e`) | test DB |
| Frontend unit/component | API client (CSRF, errors, 401), shared states, AI panel decisions, permission-filtered navigation | Vitest + Testing Library | stubbed fetch |
| Static / build | TypeScript, ESLint, `next build`, route compile check of all pages while logged in | tsc, eslint, next, `scripts/smoke_pages.py` | dev server |
| Integration via proxy | Cookie session through Next.js, CSRF enforcement, logout revocation | `scripts/smoke_proxy.py` | main DB |
| Quality | Fairness indicator (four-fifths rule) on AI successor suggestions; latency of key endpoints | pytest `test_quality.py` | test DB |
| Security | Code review checklist (SECURITY_REVIEW.md), dependency audit (`npm audit`) | manual + tools | — |
| Browser E2E / responsive | Demo script in a real browser at three widths | Claude-in-Chrome (Playwright declined) | main DB |

## Entry and exit criteria
- **Entry:** migrations applied to the test DB, and the seed runs cleanly.
- **Exit:** all automated tests pass, any defects found are fixed and re-tested, and remaining gaps are listed in KNOWN_ISSUES with honest status (BLOCKED / NOT RUN).

## Rules
- Tests never touch the demo database except the read-mostly smoke scripts, which only log in and read pages.
- No test is reported as passed unless it appears as passed in `docs/testing/results/*`. The execution report is generated from those files.
- All test data is fictional.

## How to run
```powershell
.\scripts\run-tests.ps1                                   # everything, saves evidence
cd tests\backend; ..\..\backend\.venv\Scripts\python.exe -m pytest -q
cd tests\e2e;     ..\..\backend\.venv\Scripts\python.exe -m pytest -q
cd frontend; npm test; npm run typecheck; npm run lint
.\backend\.venv\Scripts\python.exe scripts\gen_test_report.py   # regenerate TEST_CASES / TEST_EXECUTION_REPORT
```
