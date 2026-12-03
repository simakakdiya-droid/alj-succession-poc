# ALJ Succession Management — AI POC (local)

A working proof of concept of an AI-enabled succession management web application. It covers:
- critical roles,
- successors and readiness,
- talent cards,
- 9-box talent review and calibration,
- assessments and values,
- succession charts and risk,
- analytics,
- 3Bs (Build / Buy / Borrow),
- 70-20-10 IDPs,
- governance with a full audit trail.

It has eight user roles with role- and entity-based access enforced by the API.

> **Local only. Fictional data only.** AI features use a **deterministic local provider (rules, not an LLM)** and every output is labelled as such. Amazon Bedrock and other AWS services are prepared behind interfaces but **not deployed**. See `docs/LOCAL_TO_AWS_MIGRATION.md`.

## 1. Stack
| Layer | Technology (installed version) |
|---|---|
| Web | Next.js 16.4.6, React 19.3, TypeScript, Tailwind 4, shadcn/ui, TanStack Query, Apache ECharts 6, React Flow (@xyflow/react 13) |
| API | Python 3.12.10, FastAPI 0.165, SQLAlchemy 2.1, Alembic 1.20, Pydantic 2.14, bcrypt, PyJWT |
| Database | PostgreSQL 18.3 (existing local server, **port 5433**) |
| Tests | pytest 9.2, Vitest 5.1 + Testing Library |

## 2. Prerequisites (verified on this machine — see `ENVIRONMENT_ASSESSMENT.md`)
- Windows 11, Node.js ≥ 20 (24.13.1 present), Python 3.12 (`C:\Users\<you>\AppData\Local\Programs\Python\Python312`).
- PostgreSQL 18 running on `localhost:5433`.
- No Docker, Git or AWS account needed.

## 3. Database setup (one time, already done on this machine)
Run once as the `postgres` superuser. This creates a dedicated non-superuser role and does not touch other databases:
```sql
CREATE ROLE alj_poc LOGIN PASSWORD '<choose a password>';
CREATE DATABASE alj_succession_poc OWNER alj_poc ENCODING 'UTF8';
CREATE DATABASE alj_succession_poc_test OWNER alj_poc ENCODING 'UTF8';
```

## 4. Environment configuration
Copy `.env.example` to `backend/.env` and fill in `DATABASE_URL`, `TEST_DATABASE_URL` and `JWT_SECRET`. Generate the secret with:
```powershell
backend\.venv\Scripts\python.exe -c "import secrets;print(secrets.token_hex(48))"
```
Secrets live only in `backend/.env`. Never put real secrets in documentation.

## 5. Install, migrate, seed
```powershell
cd D:\Projects\alj-succession-poc
.\scripts\setup.ps1        # venv + pip install, alembic upgrade (main + test DB), seed fictional data, npm install
```
Manual equivalents:
```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe ..\database\seed\seed.py --reset     # resets POC tables in alj_succession_poc only
cd ..\frontend; npm install
```

## 6. Start the application
Two terminals:
```powershell
.\scripts\start-backend.ps1     # http://localhost:8000  (Swagger: http://localhost:8000/docs)
.\scripts\start-frontend.ps1    # http://localhost:3000  (open this one)
```
The browser only talks to `:3000`. Next.js forwards `/api/*` to the backend.

## 7. Demo accounts (fictional, LOCAL ONLY)
Password for all accounts: **`Demo@2026!`**. Domain: `@sample-alj.example.com`.

| Login | Role | Scope |
|---|---|---|
| `admin` | System Administrator | Users, settings, import, audit (no talent cards) |
| `programme.owner` | Succession Programme Owner | Group-wide |
| `talent.lead` | Talent Management Lead | Group-wide |
| `hrbp.energy` | HR Business Partner | Energy & Industry Co. only |
| `hrbp.finserv` | HR Business Partner | Financial Services Co. only |
| `exec.group` | Executive Reviewer (Group CEO) + Line Manager | All entities |
| `exec.automotive` | Executive Reviewer + Line Manager | Automotive Distribution Co. |
| `line.manager` | Line Manager / Role Holder (Finance Director, EIC) | Own team and roles |
| `employee` | Employee / Successor | Own record only |
| `assessor` | Assessment Partner | 6 assigned people, upload only |

## 8. Tests
```powershell
.\scripts\run-tests.ps1                     # all suites + evidence in docs\testing\results
cd tests\backend; ..\..\backend\.venv\Scripts\python.exe -m pytest -q      # 76 API/integration tests (uses *_test DB)
cd tests\e2e;     ..\..\backend\.venv\Scripts\python.exe -m pytest -q      # end-to-end business scenario
cd frontend; npm test; npm run typecheck; npm run lint; npm run build
backend\.venv\Scripts\python.exe scripts\gen_test_report.py                  # regenerate test reports from results
```
Latest run: **88 automated tests passed, 0 failed** (see `docs/testing/TEST_EXECUTION_REPORT.md`). Browser E2E is still pending; see Known Issues K-01.

## 9. Project layout
```
backend/   app/ (core, auth, policy, audit, routers, services, ai, providers), requirements.txt, .env (local secrets)
frontend/  src/app (pages), src/components, src/lib (api client, auth, types), tests/ (Vitest)
database/  migrations/ (Alembic), seed/seed.py (fictional data generator)
docs/      requirements, assumptions, architecture, database, api, testing, user guide, demo, migration, status
tests/     backend/ (pytest API + integration + quality), e2e/ (scenario). Frontend unit tests live in frontend/tests
scripts/   setup / start / test scripts, smoke checks, report generators
sample-data/ CSV templates + a file with deliberate errors for the import demo
storage/   local stand-in for S3 (generated fictional assessment PDFs)
```
Deviation from the suggested structure: frontend unit tests are in `frontend/tests` so they resolve the frontend's `node_modules`.

## 10. Troubleshooting
| Symptom | Fix |
|---|---|
| "Cannot reach the server" in the UI | Start the backend (`scripts/start-backend.ps1`); check `http://localhost:8000/api/health` |
| Backend fails with a DB connection error | PostgreSQL may be stopped. The `postgresql-x64-18` service reports Stopped on this machine even when the server runs (K-12). Run `pg_isready -h localhost -p 5433`. If it is down, start the service (admin rights) or ask IT |
| Login always fails | Re-seed (`seed.py --reset`), or wait 15 minutes after 5 failed attempts (lockout) |
| Port 3000/8000 in use | Stop the other process or change the port in the start scripts (and `BACKEND_URL` / `CORS_ORIGINS`) |
| 9-box drag does not work on a phone | Use a desktop browser (K-10) |
| Need a clean demo | `cd backend; .\.venv\Scripts\python.exe ..\database\seed\seed.py --reset` |

## 11. Documentation index
| Topic | File |
|---|---|
| Environment | `ENVIRONMENT_ASSESSMENT.md` |
| Requirements | `docs/requirements/REQUIREMENT_ANALYSIS.md`, `REQUIREMENT_TRACEABILITY_MATRIX.md`, `POC_SCOPE.md` |
| Assumptions & questions | `docs/assumptions/ASSUMPTIONS.md`, `OPEN_QUESTIONS.md` |
| Architecture | `docs/architecture/SOLUTION_ARCHITECTURE.md`, `ARCHITECTURE_DECISIONS.md`, `COMPONENT_DIAGRAM.md`, `DATA_FLOW.md` |
| Database | `docs/database/DATABASE_DESIGN.md`, `ERD.md` |
| API | `docs/api/API_DESIGN.md`, `API_REFERENCE.md` |
| Testing | `docs/testing/TEST_STRATEGY.md`, `TEST_CASES.md`, `TEST_EXECUTION_REPORT.md`, `KNOWN_ISSUES.md`, `FAIRNESS_REPORT.md`, `PERFORMANCE_REPORT.md` |
| Security | `docs/SECURITY_REVIEW.md` |
| Users & demo | `docs/USER_GUIDE.md`, `docs/DEMO_SCRIPT.md` |
| AWS | `docs/LOCAL_TO_AWS_MIGRATION.md` |
| Status | `docs/PROJECT_STATUS.md` |
