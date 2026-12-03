# Test Execution Report

_Generated {{GENERATED}} by `scripts/gen_test_report.py` from the actual result files in `docs/testing/results/`. Template: `TEST_EXECUTION_REPORT.template.md`._

## 1. Summary
{{SUMMARY}}

| Suite | Tool | Environment | Result file |
|---|---|---|---|
| Backend API + integration (foundation, modules, fairness, performance) | pytest 9.2 + FastAPI TestClient | Windows 11, Python 3.12.10, PostgreSQL 18.3 test DB `alj_succession_poc_test` (re-seeded per run) | `results/backend-junit.xml`, `results/backend-pytest.txt` |
| End-to-end business scenario (API, 7 users, Brief §11 steps 1-15) | pytest | same | `results/e2e-junit.xml`, `results/e2e-pytest.txt` |
| Frontend unit/component | Vitest 5.1 + Testing Library (jsdom) | Node 24.13.1 | `results/frontend-vitest.txt` |
| Static checks | `tsc --noEmit`, ESLint, `next build` | Node 24 | clean (0 errors) — run during Stage 4-7 |
| Route compile check (all 23 pages, logged-in) | `scripts/smoke_pages.py` via dev server | localhost:3000 | 23/23 HTTP 200 |
| Proxy/session integration | `scripts/smoke_proxy.py` | localhost:3000 → :8000 | login cookie, CSRF 403, logout 401 — as expected |
| Dependency audit (frontend prod deps) | `npm audit --omit=dev` | | `results/npm-audit.txt` — 0 vulnerabilities |

## 2. Defects found and fixed during testing
| Ref | Found by | Defect | Fix | Re-test |
|---|---|---|---|---|
| D-01 | TC-053 (test data) | Test picked a candidate already on the slate | Test selects from indirect team | PASS |
| D-02 | TC-056 | Successor suggestion read ORM rows without `.scalars()` → 500 | Fixed query | PASS |
| D-03 | TC-059 | 9-box grid "unplaced" performance lookup same bug → 500 | Fixed query | PASS |
| D-04 | TC-065 | Ambiguous joins (multiple FKs to users) in governance/analytics queries → 500 | Explicit join conditions everywhere | PASS |
| D-05 | TC-065 | `email_outbox.status` too short for `NOT_SENT_LOCAL` → DB error | Migration `c068732d9505` widens column | PASS |
| D-06 | ESLint | `setState` in effect on My Profile page | Form split into child component | Lint clean |
| D-07 | Review | Initial migration missed `entities.data_owner_user_id` FK (use_alter) | Added in `c068732d9505` | Migration applied to both DBs |

## 3. Automated test results (one row per executed test)
| Test ID | Requirement IDs | Scenario | Expected | Actual | Status | Evidence |
|---|---|---|---|---|---|---|
{{ROWS}}

## 4. Manual / browser checks
| Test ID | Scenario | Status | Notes |
|---|---|---|---|
| TC-101 | Browser walk-through of demo script (login per role, drag-and-drop 9-box, charts render, PDF download) | **BLOCKED** | Claude-in-Chrome extension was not connected during the build; Playwright declined. All routes compile (23/23) and the full flow passes at API level (TC-080). To run: connect the extension, or follow `docs/DEMO_SCRIPT.md` manually |
| TC-102 | Responsive layout at 390 / 1024 / 1366 px | **BLOCKED** | Same reason. Layout uses responsive Tailwind grids and a mobile menu, but this is not visually verified |
| TC-103 | Real Amazon Bedrock provider | **NOT RUN** | No AWS access (by design). Bedrock adapter is coded but untested |

## 5. Quality reports
- `FAIRNESS_REPORT.md`: selection-rate check of AI successor suggestions by gender, nationality and entity. Flags are listed in KNOWN_ISSUES K-04.
- `PERFORMANCE_REPORT.md`: key endpoint latency (worst median well under 2 s on ~200 employees).
