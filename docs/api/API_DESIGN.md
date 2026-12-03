# API Design

The full endpoint list is in `API_REFERENCE.md` (generated). When the backend is running, live OpenAPI / Swagger is at `http://localhost:8000/docs`.

## Conventions
- **Base path:** `/api`. Resource-oriented REST with JSON bodies. File uploads use `multipart/form-data`.
- **Workflow transitions** are explicit POST verbs: `/submit`, `/approve`, `/return`, `/review`, `/status`, `/agree`, `/decision`.
- **AI endpoints** sit under the subject: `/api/roles/{id}/ai/risk`, `/api/talent/{id}/ai/summary`, and so on. They always return a *suggestion* object and never change business data.
- **Authentication:** an `alj_session` `httpOnly` cookie (set by `/api/auth/login`) or `Authorization: Bearer`. Cookie-authenticated unsafe methods require the `X-Requested-With: fetch` header.
- **Errors:** `{"error": {"code": "...", "message": "...", "details": ...}}`.

| Status | Code |
|---|---|
| 400 | `bad_request` |
| 401 | `unauthorized` / `invalid_credentials` |
| 403 | `forbidden` |
| 404 | `not_found` |
| 409 | `conflict` (wrong workflow state, locked cycle, duplicate) |
| 422 | `validation_error` with `details[{field, message}]` |
| 500 | `internal_error` (no internals leaked) |

- **Pagination** where lists are large: `page`, `page_size` → `{total, page, page_size, items}` (employees, audit).
- **Filters:** `entity_id`, `function_id`, `level_id`, `status`, `q`.
- **Responses** include a `can` object where useful (e.g. `can.approve`) so the UI does not re-implement the rules. The backend still enforces them.
- **Caching:** API responses carry `Cache-Control: no-store`.

## Permission map (enforced server-side)
| Area | Read | Write |
|---|---|---|
| Users, roles, settings | `users.view`, `settings.view` (Admin, Programme Owner) | `users.manage`, `settings.manage` (Admin) |
| HR import / employee master | `import.run` | `import.run` (Admin, Talent Lead: global; HRBP: entity) |
| Directory (basic fields) | `directory.view` | — |
| Critical roles | `role.view` | `role.edit` (Talent Lead), `role.propose` (HRBP, entity), `role.approve` (Programme Owner global, Executive Reviewer entity) |
| Talent cards | `card.view` (Line Manager: team) / `card.own` | `card.edit` (Talent Lead, HRBP entity), `profile.self_edit` (Employee), `values.edit` (Executive Reviewer entity, Programme Owner, Talent Lead) |
| Assessments | `assessment.view` (full), `assessment.summary`, `assessment.own_summary` | `assessment.upload` (Talent Lead, Assessment Partner: assigned), `assessment.edit` (Talent Lead confirms extracts) |
| Slates and readiness | `slate.view` | `slate.edit` (Talent Lead, HRBP), `slate.propose` (Line Manager, own roles), `slate.approve` (Programme Owner, Executive Reviewer) |
| Charts and risk | `chart.view` | — |
| Talent review / 9-box | `review.view` | `review.manage` (Talent Lead), `review.edit` (Talent Lead, HRBP), `review.propose` (Line Manager), `review.signoff` (Programme Owner, Executive Reviewer) |
| 3Bs | `b3.view` | `b3.edit` (Talent Lead), `b3.propose` (HRBP), `b3.approve` (Programme Owner: required for top roles) |
| IDPs | `idp.view` / `idp.own` | `idp.edit` (HRBP, Line Manager team), employee updates own progress and agreement |
| Dashboards | `analytics.view` | — |
| AI assistant | `ai.assistant` | — |
| Governance | `governance.view` | `governance.manage` (Talent Lead: run reminder scan, outbox) |
| Audit | `audit.view` (Admin, Programme Owner, Talent Lead) | append-only |

Scope semantics are in `docs/architecture/SOLUTION_ARCHITECTURE.md` §4. The live matrix is visible and editable at **Administration → Roles & permissions**.

## Key resources (summary)
| Resource | Endpoints |
|---|---|
| Auth | `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `GET /me/home` |
| Admin | `/admin/users[/{id}]`, `/admin/roles`, `PUT /admin/roles/{role}/permissions/{perm}`, `/admin/settings[/{key}]`, `/admin/entities` |
| Organisation | `/org/entities`, `/org/functions`, `/org/levels`, `/employees`, `/employees/{id}/master` |
| Import | `POST /imports` (validate + DQ), `POST /imports/{id}/commit`, `/imports/templates/{kind}` |
| Critical roles | `/roles`, `/roles/{id}`, `/submit`, `/approve`, `/return`, `/retire`, `PUT /risk-level`, `POST /ai/risk` |
| Talent cards | `/talent/{id}`, `/profile`, `/experience`, `/values`, `/ai/summary`, `/export.pdf`, `/me/card`, `/me/profile` |
| Assessments | `/assessments`, `/assessments/assigned`, `POST /assessments` (PDF), `/ai/extract`, `/file` |
| Succession | `/succession/roles/{id}` (+ `/entries`, `/submit`, `/review`, `/approve`, `/return`, `/ai/suggest-successors`, `/ai/risk-explain`), `/succession/entries/{id}` (+ `/evidence`, `/ai/evidence-check`), `/succession/overview` |
| Reviews | `/reviews`, `/reviews/{id}` (grid), `/status`, `/placements`, `/placements/{id}/history`, `/ai/calibration-flags`, `/ai/review-pack` |
| 3Bs | `/actions`, `/actions/{id}` (+ `/approve`, `/return`), `/roles/{id}/ai/advise-3b` |
| IDPs | `/idps`, `/idps/{id}` (+ `/agree`, `/activities`), `/idp-activities/{id}`, `/idps/ai/draft`, `/me/idp` |
| Insights | `/analytics/summary`, `/assistant/ask`, `/assistant/examples`, `/governance`, `/governance/scan`, `/governance/outbox`, `/governance/ai/cycle-summary`, `/notifications` |
| AI | `/ai/provider`, `/ai/suggestions[/{id}]`, `POST /ai/suggestions/{id}/decision`, `/ai/usage` |
| Audit | `/audit` |

## Examples
```http
POST /api/auth/login
{"email":"hrbp.energy@sample-alj.example.com","password":"<local demo password>"}
→ 200 Set-Cookie: alj_session=…; HttpOnly; SameSite=Lax
```
```http
POST /api/succession/roles/17/entries          (X-Requested-With: fetch)
{"employee_id":120,"readiness":"READY_SOON","is_emergency_backup":true,"rationale":"…",
 "evidence":[{"evidence_type":"PERFORMANCE","description":"2025 rating 4/5"}]}
→ 201 {"id":91,"status":"ACTIVE"}        (Line Manager → "PROPOSED")
→ 400 if evidence is empty ("evidence over nomination")
```
```http
POST /api/roles/17/ai/risk
→ 200 {"id":55,"feature":"role_risk","provider":"local-deterministic","status":"PENDING",
       "output":{"narrative":"Suggested succession risk … HIGH …","structured":{"risk_level":"HIGH",…},
                 "evidence":[{"type":"critical_role","id":17,"label":"…","link":"/roles/17"}],
                 "provider_label":"Local demo AI — rule-based, not an LLM", …}}
POST /api/ai/suggestions/55/decision {"decision":"ACCEPT"}
→ 403 for HRBP (approver required); 200 for Programme Owner → critical_roles.risk_level = HIGH
```
