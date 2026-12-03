# Environment Assessment — ALJ Succession Management AI POC

- **Assessed:** 2026-11-30
- **Machine:** Windows 11 Pro 10.0.26200, 64-bit, 15.7 GB RAM
- **Method:** read-only PowerShell inspection. Nothing was installed, started, stopped or modified.
- **Git:** checked for information only. No repository was initialised.

## 1. Software detected

| Component | Status | Version / Location | Notes |
|---|---|---|---|
| Node.js | Installed | v24.13.1 — `C:\Program Files\nodejs\node.exe` | Compatible with Next.js 15/16 (needs Node ≥ 18.18/20). |
| npm | Installed | 11.8.0 (npx 11.8.0) | The npm registry is reachable (`npm view next` → 16.4.6, `react` → 19.3.1). |
| pnpm / yarn | Not installed | — | Not needed. npm will be used. |
| React | **No existing project** | — | `D:\ALJ` holds only the reference PDF, so there is no `package.json`. React is not installed globally, which is normal because it is a per-project dependency. It will be installed inside `frontend/`. |
| Next.js | **No existing project** | — | Not installed globally. It will be scaffolded per project with `npx create-next-app`. |
| Global npm packages (info) | — | @angular/cli, create-vite, electron, json-server, vercel, gemini-cli, codex, qwen-code, sp-rest-proxy | None will be used or modified. |
| Python | Installed (2 versions) | **3.12.10** (`...\Programs\Python\Python312\python.exe`, the `python` on PATH)<br>**3.14.3** (`py` launcher default) | **Use 3.12** for the backend because FastAPI, SQLAlchemy, psycopg and passlib wheels are mature on it. 3.14 wheel coverage is riskier. `venv` works and OpenSSL is 3.0.16. |
| pip | Installed | 25.0.1 (Python 3.12) | Backend packages will go into a project-local venv only. No global pip installs. |
| uv / poetry / pipx | Not installed | — | Not needed. Standard `venv` + `pip` is enough. |
| Python libraries (global 3.12) | None relevant | fastapi, sqlalchemy, psycopg, pypdf: absent | Expected. They will be installed in the project venv. |
| Docker | **Not installed** | `docker` command not found | Not required. Local-first setup. |
| PostgreSQL | Installed | **18.3** — `C:\Program Files\PostgreSQL\18` | Installed via the EDB installer with the PostGIS bundle (78 extensions available). |
| PostgreSQL server | **Running and accepting connections** on **port 5433** | `pg_isready -p 5433` → accepting | The installer configured port 5433, not 5432, and the superuser is `postgres`. |
| PostgreSQL Windows service | `postgresql-x64-18`, Auto start, **reports STOPPED** | Data dir `C:\Program Files\PostgreSQL\18\data`, runs as NetworkService | Anomaly: the SCM says stopped, but a postgres process (PID 6544, session 0) is serving 5433. The server was probably started outside the service manager. It works now, but after a reboot it may or may not come back. This will be documented in troubleshooting. |
| pgvector | **Not installed** | No `vector*.control` in `share\extension` | The POC will **not** depend on pgvector. AI retrieval will use permission-filtered SQL retrieval. pgvector stays an optional later add-on (or Aurora on AWS). |
| Git (info only) | Installed | 2.51.0 | **Will not be used.** No `git init`. |
| Poppler (`pdftoppm`) | Not installed | — | Blocks the PDF page rendering used by the file reader. See §4. |

## 2. Disk and directories

| Drive | Free | Used |
|---|---|---|
| C: | **8.5 GB** (low) | 130.8 GB |
| D: | 76.5 GB | 21.1 GB |

- `D:\ALJ` contains only `ALJ_Succession_Management_AI_POC_Plan.docx (1).pdf` (609 KB). The reference document is **present**.
- `D:\Projects` **does not exist**, and neither does `D:\Projects\alj-succession-poc`, so nothing can be overwritten.
- C: is low on space. Project, venv, `node_modules` and the npm cache impact should stay on D:. `node_modules` (~400–600 MB) and the venv (~150 MB) will live under D:. The npm global cache on C: will grow a little, roughly 100–300 MB.

## 3. Ports

| Port | Status | Planned use |
|---|---|---|
| 3000 | Free | Next.js frontend |
| 8000 | Free | FastAPI backend |
| 5433 | **In use — PostgreSQL 18** | POC database (a new DB will be created inside the existing server) |
| 5432 | Free (no listener) | — |
| 3001, 8001, 8080 | Free | Fallbacks |

## 4. Missing prerequisites and blockers

| # | Item | Impact | Proposed resolution (needs approval) |
|---|---|---|---|
| 1 | **PostgreSQL password** for `postgres` (or another role allowed to create a DB) | Cannot create the POC database | **You supply it** (it goes only into the local `.env`, never into docs). Alternatively, you run one command that creates a dedicated `alj_poc` role and database. I will give the exact SQL. Existing databases will not be touched. |
| 2 | **PDF text extraction.** The reader needs poppler, which is absent, and no Python PDF library is present | Cannot read the requirements PDF (Stage 2) | Install `pypdf` (pure Python, ~300 KB) into a project-local venv at `D:\Projects\alj-succession-poc\.venv-tools`. No system change. Alternative: you export the PDF to `.docx` or `.txt`. |
| 3 | pgvector | None for the POC | Defer. Not installed. Document as an AWS/Aurora enhancement. |
| 4 | Docker | None | Not needed. Will not be installed. |

## 5. Compatibility assessment

| Stack element | Verdict |
|---|---|
| Next.js (16.x or 15.x) + React 19 + TypeScript + Tailwind on Node 24 | Compatible |
| FastAPI + SQLAlchemy 2 + Alembic + Pydantic 2 + psycopg 3 on Python 3.12 | Compatible |
| PostgreSQL 18.3 with SQLAlchemy/Alembic/psycopg 3 | Compatible |
| pgvector | Unavailable. Design avoids hard dependency. |
| Docker | Unavailable. Not required. |

## 6. Recommended local setup

```
D:\Projects\alj-succession-poc\
  backend\   Python 3.12 venv (backend\.venv), FastAPI on http://localhost:8000
  frontend\  Next.js + TS + Tailwind + shadcn/ui on http://localhost:3000
  database\  Alembic migrations + seed scripts
  docs\ tests\ sample-data\ scripts\
```

- **DB:** new database `alj_succession_poc` on `localhost:5433`, owned by a new role `alj_poc`. The existing databases stay untouched.
- **Python:** `C:\Users\Bacancy\AppData\Local\Programs\Python\Python312\python.exe -m venv backend\.venv`. Explicit 3.12, not the `py` default 3.14.
- **Node:** project-local deps only. No global installs.
- **AI:** provider abstraction. The default is `LOCAL_DETERMINISTIC`, clearly labelled in the UI and API output. A `BEDROCK` provider stub is configured via env and stays inactive without credentials.
- **Auth:** local bcrypt/argon2 password hashing + signed JWT. The provider interface is ready for Cognito/SSO later.
- **Storage:** local `storage/` folder behind an interface ready for S3 later.

## 7. Installations requiring your approval

All installs are project-local, and there are no system-level changes.

1. Create the directory `D:\Projects\alj-succession-poc` (and parent `D:\Projects`).
2. A Python 3.12 venv inside the project, with pip packages: `fastapi`, `uvicorn`, `sqlalchemy`, `alembic`, `psycopg[binary]`, `pydantic-settings`, `passlib/bcrypt` (or `argon2-cffi`), `python-jose`/`pyjwt`, `pytest`, `httpx`, `pypdf` (for reading the requirements PDF), and `boto3` (optional, Bedrock adapter only).
3. npm packages inside `frontend/` via `create-next-app`: Next.js, React, TypeScript, Tailwind, shadcn/ui, a chart library (Recharts), and Playwright for E2E tests. Playwright downloads a Chromium build (~150 MB) to `%LOCALAPPDATA%\ms-playwright` on C:, so this needs separate approval. The alternative is the browser automation already available to me.
4. A new PostgreSQL role and database on the existing server, which needs credentials from you.

**Nothing above has been done yet.**
