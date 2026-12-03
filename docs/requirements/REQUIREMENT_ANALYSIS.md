# Requirement Analysis — ALJ Succession Management AI POC

**Source document:** `ALJ_Succession_Management_AI_POC_Plan.docx (1).pdf`, Bacancy Technology, Draft 0.1, November 2026, 16 pages.
A copy is at `docs/requirements/source_POC_Plan.pdf`, the extracted text at `source_POC_Plan.txt`, and the diagrams at `source_images/` (p6 system flow chart, p10 architecture).

**Secondary source:** the implementation brief given to the development team, cited as "Brief". It sets engineering rules: local-only, backend-enforced permissions, documentation set and test reporting.

All requirement IDs below are traced in `REQUIREMENT_TRACEABILITY_MATRIX.md`.

---

## 1. Project objective
Build a working POC of a secure web application. It gives ALJ one source of truth for critical roles, successors, talent profiles, talent reviews and development actions, with AI built into everyday HR and leadership steps (p2 §1).

## 2. Business problem
Succession work currently lives in spreadsheets, slide decks and meeting notes. That makes it hard to see who is ready, where the gaps are, and whether agreed actions are happening (p2 §1).

## 3. What the POC must prove (p2 §1.1) and success criteria (p16 §9)
| Outcome | Measure (p16) |
|---|---|
| All 10 capabilities work end-to-end on realistic sample data | Coverage: all 10 shown working end-to-end |
| Each role logs in, completes its tasks and sees only permitted data | All 8 roles tested; no user sees data outside their role or entity |
| AI reduces manual effort (review packs, IDPs) | Time saved: drafts in minutes, not hours |
| AI stays explainable and under human control | AI usefulness: share of suggestions accepted or lightly edited. AI trust: every output shows reasons and sources, and none takes effect without human approval |
| Architecture fits ALJ IT security, data residency and HR integration | Architecture and migration documentation (local POC) |

## 4. Guiding principles (p2 §1.2)
1. **Evidence over nomination.** Readiness must be backed by performance history, assessments and experience.
2. **People decide, AI assists.** A named person approves, and there are no automated talent decisions.
3. **Need-to-know access.** Access is limited by role *and* entity, and every view and change is logged.
4. **Values are a human judgement.** AI never scores character or values.
5. **Simple to use.** Few clicks, works on laptop and tablet, and phones per §4.1.

## 5. Modules (p13–15) and capability mapping
| Module | Focus | Capabilities |
|---|---|---|
| 1 | Discovery & alignment | All — definitions, IT alignment, wireframes, AWS setup |
| 2 | Foundation | Security, users & roles, data import, audit (supports 10) |
| 3 | Critical roles & talent cards | 1, 3, 5 |
| 4 | Successors, readiness & succession charts | 2, 6 |
| 5 | Talent review & 9-box calibration | 4 |
| 6 | Actions: 3Bs & IDPs | 8, 9 |
| 7 | Analytics, governance, testing & demo | 7, 10 |

**The 10 capabilities (p7 §4):**
1. Critical Role Identification
2. Successor Identification & Readiness
3. Digital Talent Cards
4. Talent Review & 9-Box Calibration
5. Leadership Assessment & Values
6. Succession Charts & Risk
7. Analytics & Decision Support
8. 3Bs (Build, Buy, Borrow)
9. IDPs (70-20-10)
10. Governance & Review Cycle

Module 1 consists of workshops, sign-offs and AWS account setup. Those are client and organisational activities that software cannot deliver. The POC substitutes them with documented assumptions (`ASSUMPTIONS.md`) and questions (`OPEN_QUESTIONS.md`); see RTM DISC-*.

## 6. Functional requirements by capability
Summarised here; the full atomic list is in the RTM.

### Foundation (Module 2)
- Login: ALJ SSO, or **test logins for the POC** (p13). The POC uses local test logins.
- Role-based **and** entity-based access control for all 8 roles.
- Org structure: entities, functions, leadership levels, reporting lines.
- Excel/CSV import for people and history data, with validation.
- **AI data-quality check on import:** flags missing fields, duplicates and odd values.
- Audit log of who viewed or changed what, and when. Admin settings for rating scales, readiness bands and review cycles.
- Role-based home screen showing only the user's role and entity data (p6 flow chart).

### Cap 1 — Critical roles
- Register by entity and level.
- Scoring form with four criteria: strategic importance, business impact, vacancy risk, continuity need.
- Propose → review → approve workflow, with a "No – revise" loop back to the HRBP (p6).
- **AI:** suggested risk score with plain-language reasons. The approver confirms the final score.

### Cap 2 — Successors & readiness
- Successor slate per role, with readiness bands **Ready Now (0–1 yr), Ready Soon (1–2 yrs), Ready Later (3–5 yrs)**.
- Emergency backup per role.
- Evidence attached to every readiness rating.
- Line Manager nominates, HRBP reviews the slate, Programme Owner approves the final slate.
- **AI:** suggests other successors from the wider talent pool, including across entities, and runs a readiness "evidence check".

### Cap 3 — Talent cards
- One profile per person: experience, performance and potential history, assessments, mobility, aspirations, development, readiness, and values notes (p12).
- Export to PDF.
- **AI:** auto-drafted one-page summary, kept up to date. The HRBP reviews it before it is shared.

### Cap 4 — Talent review & 9-box
- Review cycle set-up: scope, participants, dates.
- Interactive drag-and-drop 9-box.
- Calibration session mode across entities, with a recorded reason for every change.
- Change history for every rating. Final sign-off locks the cycle results, with a "No – discuss again" loop.
- **AI:** a calibration assistant flags ratings out of line with performance data or with other entities, and a review-pack builder produces charts, risk roles and discussion points, which the Talent Lead edits.

### Cap 5 — Assessment & values
- Upload competency and psychometric results, by HR or the Assessment Partner (assigned people only).
- Values / leadership-principles section recorded by reviewers (Executive Reviewer).
- **AI:** an assessment reader extracts strengths, development areas and fit to role, and the Talent Lead confirms the extract. **AI does not score values.**

### Cap 6 — Succession charts & risk
- Chart per role and per org unit, showing coverage, readiness, backup and gaps.
- Flags: no (credible) successor, same successor on many roles, retention risk, high continuity risk.
- **AI:** explains the main risk drivers, e.g. no Ready Now successor or a retirement window.

### Cap 7 — Analytics
- Dashboards: role risk, successor coverage, pipeline strength, readiness mix, diversity, bench strength.
- Filters: entity, level, function.
- **AI:** an "Ask a question" assistant, e.g. "Which Finance roles have no Ready Now successor?". It links to source records and answers only from data the user may see.

### Cap 8 — 3Bs
- Each gap is linked to a Build / Buy / Borrow decision with rationale, owner, due date and status.
- Build → IDP, Buy → external hiring action, Borrow → interim resourcing action (p6).
- The Programme Owner signs off 3Bs decisions for top roles.
- **AI:** a 3Bs advisor with reasons (time to readiness vs. urgency).

### Cap 9 — IDPs (70-20-10)
- IDP per successor, linked to readiness gaps.
- Activities: assignments, exposure, coaching, acting/deputising, education, using the 70/20/10 mix of experience, exposure and education.
- Progress tracking visible to manager, employee and HR. The manager and employee agree the plan.
- **AI:** IDP drafter from the identified gaps.

### Cap 10 — Governance & review cycle
- Review cycle set-up and status. Owners for data, ratings and actions.
- Reminders and overdue alerts (email via SES in the target architecture).
- Full audit log. Governance tracker covering data owners, overdue actions and cycle status.
- **AI:** cycle progress summary for leadership.

## 7. Users, roles and permissions (p3–4)
| # | Role | Scope |
|---|---|---|
| 1 | System Administrator | Users, roles, entities, HR data load, settings, audit log |
| 2 | Succession Programme Owner | Group-wide. Approves critical roles, final slates and top-role 3Bs |
| 3 | Talent Management Lead | Runs cycles and calibration, sets standards, owns data quality and action tracking, prepares packs |
| 4 | HR Business Partner | **Entity-limited.** Proposes roles, maintains cards and slates, proposes 3Bs, tracks IDPs |
| 5 | Executive Reviewer | Talent reviews, approves readiness and 9-box for their area, records values |
| 6 | Line Manager / Role Holder | Team-limited. Nominates successors and backup, gives a first view on readiness and 9-box, agrees IDPs |
| 7 | Employee (Successor) | Own record only: aspirations, mobility, own IDP progress. **No succession status or 9-box** |
| 8 | Assessment Partner (optional) | Uploads assessment reports for assigned people only. No other access |

**Access matrix (p4).** Key: Full / Approve / Edit / Propose / View / Own / Entity / –.

| Feature | Admin | Prog. Owner | Talent Lead | HRBP | Exec | Line Mgr | Employee | Assessor |
|---|---|---|---|---|---|---|---|---|
| Users, roles & settings | Full | View | – | – | – | – | – | – |
| HR data import | Full | – | Edit | Entity | – | – | – | – |
| Critical role list | View | Approve | Edit | Propose | Approve | View | – | – |
| Talent cards | – | View | Edit | Edit (Entity) | View | View (team) | Own (limited) | – |
| Successor nomination & readiness | – | Approve | Edit | Edit (Entity) | Approve | Propose | – | – |
| Assessment results | – | View | Edit | View | Summary | Summary | Own summary | Upload |
| Talent review & 9-box | – | Approve | Full | Edit (Entity) | Approve | Propose | – | – |
| Succession charts & risk | – | View | View | Entity | View | Own roles | – | – |
| 3Bs decisions | – | Approve | Edit | Propose | View | View | – | – |
| IDPs | – | View | View | Edit | View | Edit | Own | – |
| Dashboards & analytics | – | View | View | Entity | View | – | – | – |
| AI assistant | – | Yes | Yes | Yes | Yes | Yes | – | – |
| Audit log | View | View | View | – | – | – | – | – |

Interpretation questions about the matrix (e.g. two approvers for critical roles, the scope of "for their area", Admin with no talent-card access) are in `OPEN_QUESTIONS.md` and the interim decisions are in `ASSUMPTIONS.md`.

## 8. End-to-end business workflow (p4–6, flow chart)
1. SSO / test login → role-based home screen.
2. Admin or Talent Lead loads HR data (AI data-quality check) and opens the review cycle.
3. HRBP proposes and scores critical roles (AI risk score) → Programme Owner / ExCo approve, or send back for revision.
4. Talent cards are completed, assessments uploaded, and the employee adds aspirations and mobility (AI summary, AI assessment reader).
5. Line Manager nominates successors and an emergency backup with evidence (AI successor suggestions).
6. HRBP reviews the slate (AI evidence check).
7. Talent Lead prepares the review pack (AI pack builder).
8. Calibration meeting: leaders agree 9-box and readiness (AI flags) → signed off, or discussed again.
9. Succession charts and risk view are generated (AI risk explanation).
10. Gap or high-risk role? Yes → 3Bs decision (AI advisor) → Build (IDP 70-20-10) / Buy (hiring) / Borrow (interim). No → keep monitoring.
11. Actions tracked, with reminders and overdue alerts (AI progress summary).
12. Dashboards and leadership decisions (AI Q&A).
13. Next review cycle repeats from data load.

Cross-cutting rules: the audit log records every view, change and AI suggestion, and every AI suggestion is accepted, edited or rejected by a user.

## 9. Data requirements (p12 §7)
- **Organisation:** entities, functions, levels, reporting lines.
- **People:** role, grade, tenure, location, entity. Diversity attributes (gender, nationality) are implied by the fairness and diversity requirements.
- **Critical roles:** details, four-criteria scores, risk level, approval status.
- **Talent cards:** experience, performance and potential history, mobility, aspirations, values notes.
- **Assessments:** competency and psychometric results, source report, key strengths and gaps.
- **Succession slates:** successors per role, readiness band, emergency backup, evidence links.
- **Talent reviews:** cycles, 9-box placements, calibration changes and reasons.
- **Actions:** 3Bs decisions, owners, due dates. IDPs with 70-20-10 activities and progress.
- **AI records:** suggestion, data used, human decision (accept / edit / reject).
- **Audit log:** who viewed or changed what, and when.
- **Sample data (p12 §7.1):** 3–4 entities, about 30 critical roles across Group, Finance and HR, about 200 employees with performance history, assessment results and career details, plus **one completed past review cycle**. All fictional.

## 10. AI requirements (p9 §5)
Nine AI features (each with a defined human check):
1. Talent card summary
2. Assessment reader
3. Critical role risk score
4. Successor suggestions
5. Readiness evidence check
6. Calibration assistant
7. Review pack builder
8. 3Bs advisor
9. IDP drafter
10. Ask-a-question assistant

Plus the AI data-quality check on import (p14) and the cycle progress summary (p15). That makes 12 AI touchpoints in total.

Every feature shows its suggestion, its reasons and an Accept / Edit / Reject choice. Acceptance is recorded.

**Safeguards (§5.1):**
- No automated decisions.
- Reasons shown with links to source records.
- Respects access rights.
- Fairness checks across gender, nationality and entity.
- Privacy filters (Bedrock Guardrails).
- No training on ALJ data, with an agreed region.
- Values stay human.
- Every AI suggestion and every human decision on it is audited.

**Target tech:** Bedrock Claude (Sonnet for reasoning, Haiku for quick tasks), Titan embeddings, Guardrails, model invocation logging, LangGraph, Textract.

**Local POC:** deterministic, clearly labelled provider behind the same interface (see ASSUMPTIONS A-10).

## 11. Integrations
- HR data via an Excel/CSV import template now. A connector design for SAP SuccessFactors, Workday or Oracle HCM later, showing where the connector will go (p7, p11).
- SSO: Cognito linked to ALJ SSO (e.g. Microsoft Entra ID), later.
- Email: SES reminders, later. The POC uses an in-app outbox.

## 12. Non-functional requirements
- Security: encryption (KMS), secrets (Secrets Manager), WAF, CloudTrail. These are target, not local.
- Data residency: AWS region (e.g. UAE or Bahrain) and Saudi PDPL, to be confirmed (p11).
- Usability: simple screens, few clicks, laptop, tablet and phone.
- Testing: functions, access rights, security, performance, AI quality and fairness (p15).
- Monitoring with CloudWatch, and IaC with CDK + GitHub Actions. These are target; GitHub is excluded locally by the Brief.

## 13. Governance and audit
- Every view and change is logged.
- Every AI suggestion and decision is logged.
- Change history for ratings, with reasons.
- Locked cycle results after sign-off.
- Owners for data, ratings and actions.
- Overdue alerts.
- The audit log is viewable by Admin, Programme Owner and Talent Lead.

## 14. Expected demonstrations
- Each module ends with a demo (p13).
- The final end-to-end demo for ALJ HR, IT and leadership follows the review-cycle flow in §8, with a handover pack (p15).

## 15. Acceptance criteria ("Done when", p13–16)
| Module | Done when |
|---|---|
| 1 | ALJ signs off scope, definitions, screen designs and access matrix *(external)* |
| 2 | Each role can log in and sees only what it should. Sample data loaded cleanly |
| 3 | Critical role list can be built and approved. Talent cards complete for all sample successors |
| 4 | A leader can open any critical role and see successors, readiness, backup and risk in one view |
| 5 | A full mock calibration session can be run in the system and signed off |
| 6 | Every high-risk role has an owned action, and every Ready Soon successor has an IDP |
| 7 | POC success criteria met (§9) |

## 16. Explicit exclusions (p7–8 §4.1)
- Live HR system integration.
- Real employee data.
- Arabic / RTL. Designed for, built after the POC.
- Native mobile apps. The web app must work on tablets and phones.
- **Brief-imposed:** no Git/GitHub, no AWS deployment in this phase, no Docker dependency.

## 17. Document gaps and inconsistencies found
| # | Observation |
|---|---|
| G1 | Module 1 refers to "Section 11" (IT questions) and Module 7 to "Section 10" (success criteria). The PDF has no Section 10 or 11, and success criteria are numbered §9. The IT question list is **missing** from the document. |
| G2 | Readiness bands leave **2–3 years** undefined (0–1, 1–2, 3–5). |
| G3 | No 9-box axis scales, thresholds or box labels are defined. |
| G4 | No scale or weighting for the four critical-role criteria, and no rule for deriving the risk level. |
| G5 | "Pipeline strength", "bench strength", "coverage" and "credible successor" are not defined. |
| G6 | "Top roles" (Programme Owner 3Bs sign-off) is not defined. |
| G7 | The access matrix gives **Approve** to both Programme Owner and Executive Reviewer for critical roles, slates and 9-box, but the approval order and quorum are undefined. |
| G8 | Admin has "–" on talent cards but "Full" on HR data import. Whether import may touch card data is unclear. |
| G9 | Line Manager has no Dashboards access but does have the AI assistant, so the assistant's answer scope for an LM must be limited to their team and roles. |
| G10 | Employee visibility of succession status and 9-box is "unless ALJ decides otherwise", so it is configurable and pending. |
