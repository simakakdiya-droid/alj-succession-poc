# User Guide — ALJ Succession Management (local POC)

All data is fictional. Sign in at http://localhost:3000 with a local demo account (see README). Production will use ALJ single sign-on.

## 1. Getting around
- **Home** shows tiles and tasks for *your* role and entity only: approvals waiting, overdue actions, your development plan.
- The left menu only lists areas your role can use. The server enforces the same rules, so typing a URL does not bypass them.
- Every list has filters (entity, function, level, status). Loading, error (with *Retry*) and empty states are shown clearly.
- **AI panels** (violet) always show:
  - the suggestion, the evidence used (with links), inferences, and missing data;
  - the provider label;
  - **Accept / Edit / Reject** (rejecting needs a reason).

  Nothing the AI suggests takes effect until an authorised person decides.

## 2. By role
| Role | Main tasks | Where |
|---|---|---|
| System Administrator | Users, role permissions, entities, settings (rating scales, readiness bands, 9-box labels, risk rules), HR data import, audit log | Administration menu |
| Succession Programme Owner | Approve critical roles, successor slates and top-role 3Bs; sign off review cycles; confirm risk levels; group dashboards | Critical roles, Succession & risk, Talent review, 3Bs, Dashboards |
| Talent Management Lead | Run review cycles and calibration, build review packs, maintain talent cards, confirm assessment extracts, governance tracker and reminders | Talent review, Talent cards, Assessments, Governance |
| HR Business Partner | Propose critical roles and maintain slates and cards **for your entity**, propose 3Bs, create IDPs | Critical roles, Successors tab, Talent cards, IDPs |
| Executive Reviewer | Approve roles, slates and 9-box for your area, record values / leadership-principle notes, view charts and dashboards | Critical roles, Talent cards, Talent review |
| Line Manager / Role Holder | Nominate successors and an emergency backup for roles you hold or that sit in your team (with evidence), propose 9-box placements for your team, agree IDPs | Critical roles → Successors, Talent review, Talent cards |
| Employee | Update aspirations and mobility; agree and update progress on your IDP | My profile & IDP |
| Assessment Partner | Upload PDF reports for people assigned to you | Assessments |

## 3. Key workflows
**Critical roles.**
1. *Propose role*: fill in the title, entity, level, holder, the four scores (1-5), requirements and skills.
2. *Submit for approval*.
3. The approver chooses *Approve* or *Return for revision* (a comment is required).
4. On the **Risk** tab, *Suggest risk score* gives the AI view. Only an approver can accept it or set the level manually.

**Successors.**
- On the role's **Successors** tab, choose *Nominate*: person, readiness (Ready Now 0-1 yr / Soon 1-2 / Later 3-5), optional emergency backup, rationale, and **at least one evidence item**.
- Line manager nominations appear as *pending HR*. HR accepts or removes them.
- *Suggest successors* searches the people you are allowed to see. *Evidence check* compares a rating with the evidence on file.
- *Submit* → *Mark reviewed* (HRBP) → *Approve slate* (Programme Owner / Executive Reviewer). Changing an approved slate re-opens it.

**Talent cards.**
- Sections: profile, performance and potential history, 9-box history, skills, experience, assessments, succession, IDPs, and values notes (reviewers only).
- *Draft summary* creates an AI one-page summary. HR approves it before it is shared. It is marked *Out of date* when the underlying data changes.
- *Export PDF* downloads the card. The export is audited.

**Assessments.**
- Upload PDF reports (max 10 MB).
- *Read report* extracts strengths, development areas and fit to role. The Talent Lead confirms the extract.
- Values are never scored by AI.

**Talent review (9-box).**
- The Talent Lead creates a cycle (scope, dates) and opens it.
- Managers drag people from *To place* into boxes.
- In *Calibration*, every move asks for a reason. Click a person to see their history.
- *Calibration check* flags placements that are out of line with performance or differ by entity. *Build review pack* drafts the meeting pack.
- An approver chooses *Sign off & lock*. After that, results cannot be changed.

**3Bs and IDPs.**
- On a role's **3Bs actions** tab, *Suggest 3Bs option* or *Record decision* (owner and due date).
- Top roles (L1/L2 or high risk) need Programme Owner sign-off.
- From a talent card, *Draft IDP* creates a 70-20-10 plan from readiness gaps. The manager and the employee both choose *Agree plan*. Progress is updated per activity; overdue items are highlighted.

**Governance.**
- The tracker shows cycle status, data owners, overdue actions and IDP activities, and the "done-when" checks.
- *Run reminder scan* creates in-app reminders and email-outbox entries. Emails are not sent locally.
- *Progress summary* drafts a leadership update.

**Dashboards and Ask AI.**
- KPIs: coverage, Ready Now coverage, pipeline and bench strength, risk by entity, readiness mix, diversity, 9-box heatmap, actions, AI usefulness. Metric definitions are under the charts.
- *Ask AI* answers a set of common questions using only data you can see. Each answer links to the records.

## 4. Help
- "You do not have permission": your role or entity does not allow this action. Ask an administrator.
- "Cycle is signed off": results are locked. A new cycle is needed.
- For any error message, try *Retry*. If the server is unreachable, check that the backend is running (README → Troubleshooting).
