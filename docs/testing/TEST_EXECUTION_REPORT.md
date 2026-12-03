# Test Execution Report

_Generated 2026-11-30 12:28 by `scripts/gen_test_report.py` from the actual result files in `docs/testing/results/`. Template: `TEST_EXECUTION_REPORT.template.md`._

## 1. Summary
**88 passed, 0 failed, 0 skipped** (automated).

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
| TC-001 | GEN-01 | API health incl. DB connectivity | 200, database ok | As expected | **PASS** | `backend-junit.xml` (3.62s) |
| TC-002 | FND-01 | Valid login | 200, httpOnly session cookie + roles | As expected | **PASS** | `backend-junit.xml` (0.35s) |
| TC-003 | FND-01 | Wrong password | 401 invalid_credentials | As expected | **PASS** | `backend-junit.xml` (0.31s) |
| TC-004 | FND-01 | Unknown user | Same 401 (no user enumeration) | As expected | **PASS** | `backend-junit.xml` (0.01s) |
| TC-005 | FND-01 | No token | 401 | As expected | **PASS** | `backend-junit.xml` (0.01s) |
| TC-006 | FND-01 | Tampered JWT signature | 401 | As expected | **PASS** | `backend-junit.xml` (3.37s) |
| TC-007 | FND-01 | Expired JWT | 401 Session expired | As expected | **PASS** | `backend-junit.xml` (0.02s) |
| TC-008 | FND-01 | Logout revokes outstanding tokens | Token rejected after logout | As expected | **PASS** | `backend-junit.xml` (0.65s) |
| TC-009 | FND-01, SEC | Cookie-auth write without CSRF header | 403; succeeds with header | As expected | **PASS** | `backend-junit.xml` (0.73s) |
| TC-010 | FND-01, SEC | 5 failed logins | Account temporarily locked | As expected | **PASS** | `backend-junit.xml` (2.04s) |
| TC-011 | ACC-03, ACC-19 | Users/settings per role (8 roles, direct API) [admin-200] | Admin+PO 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.04s) |
| TC-011 | ACC-03, ACC-19 | Users/settings per role (8 roles, direct API) [programme.owner-200] | Admin+PO 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.04s) |
| TC-011 | ACC-03, ACC-19 | Users/settings per role (8 roles, direct API) [talent.lead-403] | Admin+PO 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-011 | ACC-03, ACC-19 | Users/settings per role (8 roles, direct API) [hrbp.energy-403] | Admin+PO 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-011 | ACC-03, ACC-19 | Users/settings per role (8 roles, direct API) [exec.automotive-403] | Admin+PO 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-011 | ACC-03, ACC-19 | Users/settings per role (8 roles, direct API) [line.manager-403] | Admin+PO 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-011 | ACC-03, ACC-19 | Users/settings per role (8 roles, direct API) [employee-403] | Admin+PO 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-011 | ACC-03, ACC-19 | Users/settings per role (8 roles, direct API) [assessor-403] | Admin+PO 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.04s) |
| TC-012 | ACC-15 | Audit log per role (8 roles) [admin-200] | Admin/PO/TL 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-012 | ACC-15 | Audit log per role (8 roles) [programme.owner-200] | Admin/PO/TL 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-012 | ACC-15 | Audit log per role (8 roles) [talent.lead-200] | Admin/PO/TL 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.02s) |
| TC-012 | ACC-15 | Audit log per role (8 roles) [hrbp.energy-403] | Admin/PO/TL 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.02s) |
| TC-012 | ACC-15 | Audit log per role (8 roles) [exec.automotive-403] | Admin/PO/TL 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.01s) |
| TC-012 | ACC-15 | Audit log per role (8 roles) [line.manager-403] | Admin/PO/TL 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.02s) |
| TC-012 | ACC-15 | Audit log per role (8 roles) [employee-403] | Admin/PO/TL 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.02s) |
| TC-012 | ACC-15 | Audit log per role (8 roles) [assessor-403] | Admin/PO/TL 200, others 403 | As expected | **PASS** | `backend-junit.xml` (0.02s) |
| TC-013 | ACC-03, RSP-01 | Edit settings | PO 403, Admin 200 | As expected | **PASS** | `backend-junit.xml` (0.04s) |
| TC-014 | ACC-06, A-24 | Admin opens talent cards | 403 | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-015 | ACC-02, ACC-06 | HRBP card list | Only own-entity employees | As expected | **PASS** | `backend-junit.xml` (0.21s) |
| TC-016 | ACC-06, A-21 | Line manager card list | Exactly recursive team | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-017 | ACC-17, ACC-18 | Employee/Assessor browse people [employee] | 403 | As expected | **PASS** | `backend-junit.xml` (0.04s) |
| TC-017 | ACC-17, ACC-18 | Employee/Assessor browse people [assessor] | 403 | As expected | **PASS** | `backend-junit.xml` (0.04s) |
| TC-018 | ACC-02 | HRBP opens other-entity employee | 403; own entity 200 | As expected | **PASS** | `backend-junit.xml` (0.09s) |
| TC-019 | FND-02, FND-04 | Create employee | Persisted in PostgreSQL + audit row; duplicate 409 | As expected | **PASS** | `backend-junit.xml` (0.20s) |
| TC-020 | FND-02 | Invalid email / future hire date | 422 validation_error | As expected | **PASS** | `backend-junit.xml` (0.04s) |
| TC-021 | ACC-04 | HRBP creates employee in other entity | 403 | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-022 | FND-04 | Login audited | LOGIN audit row | As expected | **PASS** | `backend-junit.xml` (0.31s) |
| TC-023 | FND-04, GOV-04 | UPDATE/DELETE audit row in DB | DB trigger raises | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-024 | SEC | Failed login audit | Password never stored | As expected | **PASS** | `backend-junit.xml` (0.36s) |
| TC-025 | FND-03, FND-06 | CSV with duplicates/odd values/unknown/out-of-scope | Issues flagged, AI DQ suggestion (local label), valid row committed, re-commit 409 | As expected | **PASS** | `backend-junit.xml` (0.12s) |
| TC-026 | FND-03 | Bad columns / .exe upload | 400 | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-027 | ACC-04 | Executive imports data | 403 | As expected | **PASS** | `backend-junit.xml` (0.02s) |
| TC-028 | FND-03 | Performance history import | Valid row imported, invalid rating rejected | As expected | **PASS** | `backend-junit.xml` (0.06s) |
| TC-029 | AI-01, AI-02 | Reject without/with reason, then re-decide | 400, 200 REJECTED, 409 | As expected | **PASS** | `backend-junit.xml` (0.08s) |
| TC-030 | AI-05 | Other users read suggestion | 403 | As expected | **PASS** | `backend-junit.xml` (0.05s) |
| TC-031 | FND, ACC-01 | Create user, login, deactivate | Token invalid after deactivation; PO cannot create | As expected | **PASS** | `backend-junit.xml` (0.83s) |
| TC-032 | ADR-007 | Grant/revoke permission at runtime | Effective immediately; admin lock-out blocked | As expected | **PASS** | `backend-junit.xml` (0.07s) |
| TC-040 | CR-01..03, CR-06 | HRBP propose → PO return → revise → approve | Correct states + history; slate created | As expected | **PASS** | `backend-junit.xml` (0.29s) |
| TC-041 | ACC-05 | HRBP proposes role for other entity | 403 | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-042 | CR-02 | Criterion score 7 | 422 | As expected | **PASS** | `backend-junit.xml` (0.03s) |
| TC-043 | ACC-05, ACC-10 | Role list per role | HRBP entity only; LM sees own role; Employee 403 | As expected | **PASS** | `backend-junit.xml` (0.18s) |
| TC-044 | CR-04, AI-03 | AI risk score; HRBP vs PO accept | No change until approver accepts; PO sets level | As expected | **PASS** | `backend-junit.xml` (0.14s) |
| TC-045 | TCARD-01, FND-04 | Open talent card | All sections; VIEW audited | As expected | **PASS** | `backend-junit.xml` (0.18s) |
| TC-046 | ACC-06, ACC-17 | LM team/outsider; employee own card | 200/403; own card hides succession/9-box/values | As expected | **PASS** | `backend-junit.xml` (0.16s) |
| TC-047 | RSP-09 | Employee updates aspirations | Persisted | As expected | **PASS** | `backend-junit.xml` (0.13s) |
| TC-048 | AS-02, GEN-05 | Values note by Exec / HRBP / unknown principle | 201 / 403 / 400 | As expected | **PASS** | `backend-junit.xml` (0.06s) |
| TC-049 | TCARD-03, GEN-05, AI-07 | AI summary, LM accept, HRBP edit | No values/gender; LM 403; edited summary stored, not stale | As expected | **PASS** | `backend-junit.xml` (0.14s) |
| TC-050 | TCARD-02 | Export card | application/pdf; EXPORT audited | As expected | **PASS** | `backend-junit.xml` (0.14s) |
| TC-051 | ACC-18, AS-01 | Assessor uploads assigned/other/non-PDF | 201/403/400; no other data | As expected | **PASS** | `backend-junit.xml` (0.14s) |
| TC-052 | AS-03, AI-16 | Read PDF containing injection text | Strengths/score extracted, injection reported; TL confirms | As expected | **PASS** | `backend-junit.xml` (0.15s) |
| TC-053 | SUC-01, SUC-04, RSP-07 | LM nominates without/with evidence; HRBP accepts; change readiness | 400 / PROPOSED / ACTIVE; reason required | As expected | **PASS** | `backend-junit.xml` (0.29s) |
| TC-054 | SUC-03 | Mark two backups | Only one backup remains | As expected | **PASS** | `backend-junit.xml` (0.16s) |
| TC-055 | SUC-07, RSP-03 | Slate submit → review → approve | Other-entity exec 403; history recorded | As expected | **PASS** | `backend-junit.xml` (0.15s) |
| TC-056 | SUC-05, ACC-16 | AI successor suggestions per role | HRBP gets own-entity only; Exec 403 | As expected | **PASS** | `backend-junit.xml` (0.16s) |
| TC-057 | SUC-06, GEN-03 | Evidence check on weakly evidenced Ready Now | Not SUPPORTED with explicit gap | As expected | **PASS** | `backend-junit.xml` (0.04s) |
| TC-058 | RK-01..04 | Overview flags + AI risk explanation | Flags present; HRBP entity scope; drivers explained | As expected | **PASS** | `backend-junit.xml` (0.29s) |
| TC-059 | TR-01..09 | Mock calibration session end-to-end | Reasons enforced, history, AI flags/pack, PO sign-off, locked (409) | As expected | **PASS** | `backend-junit.xml` (0.63s) |
| TC-060 | B3-01, B3-02, B3-04 | 3Bs propose/approve; top role | HRBP cannot approve; top role needs PO | As expected | **PASS** | `backend-junit.xml` (0.27s) |
| TC-061 | B3-03, B3-05 | Accept AI 3Bs suggestion | Owned PROPOSED action created | As expected | **PASS** | `backend-junit.xml` (0.06s) |
| TC-062 | IDP-01..04, RSP-10 | AI IDP draft → agree → progress | 70/20/10 activities; both agree; employee updates own only | As expected | **PASS** | `backend-junit.xml` (0.27s) |
| TC-063 | AN-01, AN-02, AN-04, ACC-13 | Dashboards per role and filter | KPIs match DB; HRBP entity only; LM 403 | As expected | **PASS** | `backend-junit.xml` (0.44s) |
| TC-064 | AN-03, ACC-16, AI-16 | Ask assistant (HRBP/PO/Employee/injection) | Scoped rows; Employee 403; injection ignored; private question | As expected | **PASS** | `backend-junit.xml` (0.20s) |
| TC-065 | GOV-01..06 | Governance tracker, reminder scan, AI summary | Checks present; scan idempotent; outbox rows; HRBP 403 | As expected | **PASS** | `backend-junit.xml` (0.93s) |
| TC-066 | AI-03, GEN-02 | Generate AI suggestions on a role | Role row unchanged | As expected | **PASS** | `backend-junit.xml` (0.11s) |
| TC-070 | AI-06 | Fairness of successor suggestions | Report generated (flags reviewed in KNOWN_ISSUES) | As expected | **PASS** | `backend-junit.xml` (2.28s) |
| TC-071 | SC-06 | Latency of key endpoints | Median < 2 s | As expected | **PASS** | `backend-junit.xml` (4.02s) |
| TC-080 | GEN-07, SC-01, SC-02 | Brief §11 E2E steps 1-15 across 7 users | All steps succeed; restricted users blocked | As expected | **PASS** | `e2e-junit.xml` (7.52s) |
| TC-090 | SEC, Brief §10 | API client headers | CSRF header + same-origin credentials | As expected | **PASS** | `frontend-vitest.txt` |
| TC-091 | Brief §10 | Error mapping | Readable validation message | As expected | **PASS** | `frontend-vitest.txt` |
| TC-092 | FND-01 | 401 handling | Redirect handler invoked | As expected | **PASS** | `frontend-vitest.txt` |
| TC-093 | Brief §10 | Network error | network_error code | As expected | **PASS** | `frontend-vitest.txt` |
| TC-094 | Brief §10 | Loading/error/empty states | Rendered; retry works | As expected | **PASS** | `frontend-vitest.txt` |
| TC-095 | GEN-06 | Badge accessibility | Text label, not colour only | As expected | **PASS** | `frontend-vitest.txt` |
| TC-096 | AI-01, AI-04, AI-17 | AI panel content | Provider label, evidence links, inference/missing | As expected | **PASS** | `frontend-vitest.txt` |
| TC-097 | AI-01 | Accept action | POST decision ACCEPT | As expected | **PASS** | `frontend-vitest.txt` |
| TC-098 | AI-01 | Reject action | Disabled until reason | As expected | **PASS** | `frontend-vitest.txt` |
| TC-099 | AI-01 | View-only suggestion | No decision buttons | As expected | **PASS** | `frontend-vitest.txt` |
| TC-100 | ACC-20 | Permission-filtered navigation | Only permitted menu items | As expected | **PASS** | `frontend-vitest.txt` |

## 4. Manual / browser checks
| Test ID | Scenario | Status | Notes |
|---|---|---|---|
| TC-101 | Browser walk-through of demo script (login per role, drag-and-drop 9-box, charts render, PDF download) | **BLOCKED** | Claude-in-Chrome extension was not connected during the build; Playwright declined. All routes compile (23/23) and the full flow passes at API level (TC-080). To run: connect the extension, or follow `docs/DEMO_SCRIPT.md` manually |
| TC-102 | Responsive layout at 390 / 1024 / 1366 px | **BLOCKED** | Same reason. Layout uses responsive Tailwind grids and a mobile menu, but this is not visually verified |
| TC-103 | Real Amazon Bedrock provider | **NOT RUN** | No AWS access (by design). Bedrock adapter is coded but untested |

## 5. Quality reports
- `FAIRNESS_REPORT.md`: selection-rate check of AI successor suggestions by gender, nationality and entity. Flags are listed in KNOWN_ISSUES K-04.
- `PERFORMANCE_REPORT.md`: key endpoint latency (worst median well under 2 s on ~200 employees).
