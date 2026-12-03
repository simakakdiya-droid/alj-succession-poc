"""Generate docs/testing/TEST_CASES.md and TEST_EXECUTION_REPORT.md from the test catalogue below
and the ACTUAL results in docs/testing/results (JUnit XML + Vitest output). Nothing is marked passed
unless it appears as passed in a results file."""
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "docs" / "testing" / "results"

# name -> (TC id, requirement ids, scenario, expected)
CAT = {
    # ---- backend: foundation
    "test_health": ("TC-001", "GEN-01", "API health incl. DB connectivity", "200, database ok"),
    "test_login_valid_returns_token_and_cookie": ("TC-002", "FND-01", "Valid login", "200, httpOnly session cookie + roles"),
    "test_login_invalid_password": ("TC-003", "FND-01", "Wrong password", "401 invalid_credentials"),
    "test_login_unknown_user_same_error": ("TC-004", "FND-01", "Unknown user", "Same 401 (no user enumeration)"),
    "test_no_token_401": ("TC-005", "FND-01", "No token", "401"),
    "test_tampered_token_401": ("TC-006", "FND-01", "Tampered JWT signature", "401"),
    "test_expired_token_401": ("TC-007", "FND-01", "Expired JWT", "401 Session expired"),
    "test_logout_revokes_token": ("TC-008", "FND-01", "Logout revokes outstanding tokens", "Token rejected after logout"),
    "test_cookie_auth_requires_csrf_header_for_writes": ("TC-009", "FND-01, SEC", "Cookie-auth write without CSRF header", "403; succeeds with header"),
    "test_account_lockout_after_failed_attempts": ("TC-010", "FND-01, SEC", "5 failed logins", "Account temporarily locked"),
    "test_acc03_users_and_settings_admin_po_only": ("TC-011", "ACC-03, ACC-19", "Users/settings per role (8 roles, direct API)", "Admin+PO 200, others 403"),
    "test_acc15_audit_log_admin_po_tl_only": ("TC-012", "ACC-15", "Audit log per role (8 roles)", "Admin/PO/TL 200, others 403"),
    "test_acc03_settings_manage_admin_only": ("TC-013", "ACC-03, RSP-01", "Edit settings", "PO 403, Admin 200"),
    "test_acc06_admin_has_no_talent_card_access": ("TC-014", "ACC-06, A-24", "Admin opens talent cards", "403"),
    "test_acc02_hrbp_card_scope_limited_to_entity": ("TC-015", "ACC-02, ACC-06", "HRBP card list", "Only own-entity employees"),
    "test_acc06_line_manager_sees_only_team": ("TC-016", "ACC-06, A-21", "Line manager card list", "Exactly recursive team"),
    "test_acc17_18_employee_and_assessor_cannot_browse_people": ("TC-017", "ACC-17, ACC-18", "Employee/Assessor browse people", "403"),
    "test_entity_scope_on_employee_master": ("TC-018", "ACC-02", "HRBP opens other-entity employee", "403; own entity 200"),
    "test_employee_create_persist_and_audit": ("TC-019", "FND-02, FND-04", "Create employee", "Persisted in PostgreSQL + audit row; duplicate 409"),
    "test_employee_create_validation_errors": ("TC-020", "FND-02", "Invalid email / future hire date", "422 validation_error"),
    "test_hrbp_cannot_create_employee_in_other_entity": ("TC-021", "ACC-04", "HRBP creates employee in other entity", "403"),
    "test_login_is_audited": ("TC-022", "FND-04", "Login audited", "LOGIN audit row"),
    "test_audit_log_is_append_only": ("TC-023", "FND-04, GOV-04", "UPDATE/DELETE audit row in DB", "DB trigger raises"),
    "test_failed_login_audit_has_no_password": ("TC-024", "SEC", "Failed login audit", "Password never stored"),
    "test_import_validate_flags_dq_issues_and_commit": ("TC-025", "FND-03, FND-06", "CSV with duplicates/odd values/unknown/out-of-scope", "Issues flagged, AI DQ suggestion (local label), valid row committed, re-commit 409"),
    "test_import_rejects_missing_columns_and_bad_type": ("TC-026", "FND-03", "Bad columns / .exe upload", "400"),
    "test_import_forbidden_for_exec": ("TC-027", "ACC-04", "Executive imports data", "403"),
    "test_performance_import": ("TC-028", "FND-03", "Performance history import", "Valid row imported, invalid rating rejected"),
    "test_ai_decision_reject_requires_reason_and_is_recorded": ("TC-029", "AI-01, AI-02", "Reject without/with reason, then re-decide", "400, 200 REJECTED, 409"),
    "test_ai_suggestion_not_visible_to_unrelated_user": ("TC-030", "AI-05", "Other users read suggestion", "403"),
    "test_admin_user_lifecycle": ("TC-031", "FND, ACC-01", "Create user, login, deactivate", "Token invalid after deactivation; PO cannot create"),
    "test_permission_change_takes_effect_and_lockout_guard": ("TC-032", "ADR-007", "Grant/revoke permission at runtime", "Effective immediately; admin lock-out blocked"),
    # ---- backend: modules
    "test_cr03_propose_review_approve_workflow": ("TC-040", "CR-01..03, CR-06", "HRBP propose → PO return → revise → approve", "Correct states + history; slate created"),
    "test_cr_hrbp_cannot_propose_for_other_entity": ("TC-041", "ACC-05", "HRBP proposes role for other entity", "403"),
    "test_cr_score_validation": ("TC-042", "CR-02", "Criterion score 7", "422"),
    "test_cr_list_scoped": ("TC-043", "ACC-05, ACC-10", "Role list per role", "HRBP entity only; LM sees own role; Employee 403"),
    "test_cr04_ai_risk_requires_approver_to_confirm": ("TC-044", "CR-04, AI-03", "AI risk score; HRBP vs PO accept", "No change until approver accepts; PO sets level"),
    "test_tcard01_full_card_and_audit_view": ("TC-045", "TCARD-01, FND-04", "Open talent card", "All sections; VIEW audited"),
    "test_acc06_card_scope_line_manager_and_employee": ("TC-046", "ACC-06, ACC-17", "LM team/outsider; employee own card", "200/403; own card hides succession/9-box/values"),
    "test_acc17_employee_self_service": ("TC-047", "RSP-09", "Employee updates aspirations", "Persisted"),
    "test_as02_values_notes_human_only": ("TC-048", "AS-02, GEN-05", "Values note by Exec / HRBP / unknown principle", "201 / 403 / 400"),
    "test_tcard03_ai_summary_excludes_values_and_needs_hr_approval": ("TC-049", "TCARD-03, GEN-05, AI-07", "AI summary, LM accept, HRBP edit", "No values/gender; LM 403; edited summary stored, not stale"),
    "test_tcard02_pdf_export": ("TC-050", "TCARD-02", "Export card", "application/pdf; EXPORT audited"),
    "test_acc18_assessor_upload_assigned_only": ("TC-051", "ACC-18, AS-01", "Assessor uploads assigned/other/non-PDF", "201/403/400; no other data"),
    "test_as03_assessment_reader_and_injection_guard": ("TC-052", "AS-03, AI-16", "Read PDF containing injection text", "Strengths/score extracted, injection reported; TL confirms"),
    "test_suc_line_manager_nominates_hrbp_accepts": ("TC-053", "SUC-01, SUC-04, RSP-07", "LM nominates without/with evidence; HRBP accepts; change readiness", "400 / PROPOSED / ACTIVE; reason required"),
    "test_suc03_single_emergency_backup": ("TC-054", "SUC-03", "Mark two backups", "Only one backup remains"),
    "test_suc07_slate_submit_review_approve": ("TC-055", "SUC-07, RSP-03", "Slate submit → review → approve", "Other-entity exec 403; history recorded"),
    "test_suc05_successor_suggestions_respect_scope": ("TC-056", "SUC-05, ACC-16", "AI successor suggestions per role", "HRBP gets own-entity only; Exec 403"),
    "test_suc06_evidence_check_flags_weak_ready_now": ("TC-057", "SUC-06, GEN-03", "Evidence check on weakly evidenced Ready Now", "Not SUPPORTED with explicit gap"),
    "test_rk_overview_and_risk_explain": ("TC-058", "RK-01..04", "Overview flags + AI risk explanation", "Flags present; HRBP entity scope; drivers explained"),
    "test_tr_full_mock_calibration_and_signoff": ("TC-059", "TR-01..09", "Mock calibration session end-to-end", "Reasons enforced, history, AI flags/pack, PO sign-off, locked (409)"),
    "test_b3_propose_and_signoff_rules": ("TC-060", "B3-01, B3-02, B3-04", "3Bs propose/approve; top role", "HRBP cannot approve; top role needs PO"),
    "test_b3_ai_advisor_accept_creates_owned_action": ("TC-061", "B3-03, B3-05", "Accept AI 3Bs suggestion", "Owned PROPOSED action created"),
    "test_idp_ai_draft_agree_progress": ("TC-062", "IDP-01..04, RSP-10", "AI IDP draft → agree → progress", "70/20/10 activities; both agree; employee updates own only"),
    "test_an_dashboards_scoped_and_persisted": ("TC-063", "AN-01, AN-02, AN-04, ACC-13", "Dashboards per role and filter", "KPIs match DB; HRBP entity only; LM 403"),
    "test_an03_assistant_scoped_answers": ("TC-064", "AN-03, ACC-16, AI-16", "Ask assistant (HRBP/PO/Employee/injection)", "Scoped rows; Employee 403; injection ignored; private question"),
    "test_gov_tracker_scan_and_summary": ("TC-065", "GOV-01..06", "Governance tracker, reminder scan, AI summary", "Checks present; scan idempotent; outbox rows; HRBP 403"),
    "test_ai03_no_ai_suggestion_changes_business_data_without_decision": ("TC-066", "AI-03, GEN-02", "Generate AI suggestions on a role", "Role row unchanged"),
    "test_ai06_successor_suggestion_fairness": ("TC-070", "AI-06", "Fairness of successor suggestions", "Report generated (flags reviewed in KNOWN_ISSUES)"),
    "test_performance_key_endpoints": ("TC-071", "SC-06", "Latency of key endpoints", "Median < 2 s"),
    # ---- e2e
    "test_full_succession_cycle": ("TC-080", "GEN-07, SC-01, SC-02", "Brief §11 E2E steps 1-15 across 7 users", "All steps succeed; restricted users blocked"),
}
FE = {
    "sends the CSRF header": ("TC-090", "SEC, Brief §10", "API client headers", "CSRF header + same-origin credentials"),
    "maps backend error envelopes": ("TC-091", "Brief §10", "Error mapping", "Readable validation message"),
    "calls the unauthorized handler": ("TC-092", "FND-01", "401 handling", "Redirect handler invoked"),
    "reports network failures": ("TC-093", "Brief §10", "Network error", "network_error code"),
    "renders loading, error": ("TC-094", "Brief §10", "Loading/error/empty states", "Rendered; retry works"),
    "status badge always shows": ("TC-095", "GEN-06", "Badge accessibility", "Text label, not colour only"),
    "shows provider label, evidence": ("TC-096", "AI-01, AI-04, AI-17", "AI panel content", "Provider label, evidence links, inference/missing"),
    "Accept posts an ACCEPT": ("TC-097", "AI-01", "Accept action", "POST decision ACCEPT"),
    "Reject requires a reason": ("TC-098", "AI-01", "Reject action", "Disabled until reason"),
    "hides decision buttons": ("TC-099", "AI-01", "View-only suggestion", "No decision buttons"),
    "shows only items the user": ("TC-100", "ACC-20", "Permission-filtered navigation", "Only permitted menu items"),
}


def junit(path: Path):
    if not path.exists():
        return []
    out = []
    for tc in ET.parse(path).getroot().iter("testcase"):
        name = tc.get("name")
        status = "FAIL" if tc.find("failure") is not None or tc.find("error") is not None else ("SKIP" if tc.find("skipped") is not None else "PASS")
        out.append((name, status, float(tc.get("time", 0)), Path(path).name))
    return out


def vitest(path: Path):
    out = []
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.search(r"([✓×]) tests/frontend\.test\.tsx > (.*?) > (.*?)\s+(\d+)ms", line)
            if m:
                out.append((m.group(3), "PASS" if m.group(1) == "✓" else "FAIL", int(m.group(4)) / 1000, path.name))
    return out


results = junit(RES / "backend-junit.xml") + junit(RES / "e2e-junit.xml")
fe = vitest(RES / "frontend-vitest.txt")
cases_md = ["# Test Cases", "", "_Generated by `scripts/gen_test_report.py` from the automated test catalogue. "
            "Each case maps to an automated test; parametrised cases run once per role._", "",
            "| Test ID | Requirement IDs | Scenario | Expected result | Automated test |", "|---|---|---|---|---|"]
for name, (tid, req, sc, exp) in sorted(CAT.items(), key=lambda x: x[1][0]):
    cases_md.append(f"| {tid} | {req} | {sc} | {exp} | `{name}` |")
for key, (tid, req, sc, exp) in sorted(FE.items(), key=lambda x: x[1][0]):
    cases_md.append(f"| {tid} | {req} | {sc} | {exp} | vitest: “{key}…” |")
cases_md += ["", "Manual / browser cases (TC-1xx) are listed in TEST_EXECUTION_REPORT §4 with their actual status."]
(ROOT / "docs" / "testing" / "TEST_CASES.md").write_text("\n".join(cases_md), encoding="utf-8")

rows, counts = [], {"PASS": 0, "FAIL": 0, "SKIP": 0}
for name, status, t, src in results:
    base = name.split("[")[0]
    tid, req, sc, exp = CAT.get(base, ("TC-?", "?", base, "?"))
    counts[status] += 1
    actual = "As expected" if status == "PASS" else "See results file"
    rows.append(f"| {tid} | {req} | {sc}{' ' + name[len(base):] if '[' in name else ''} | {exp} | {actual} | **{status}** | `{src}` ({t:.2f}s) |")
for name, status, t, src in fe:
    tid, req, sc, exp = next((v for k, v in FE.items() if name.startswith(k)), ("TC-?", "?", name, "?"))
    counts[status] += 1
    rows.append(f"| {tid} | {req} | {sc} | {exp} | {'As expected' if status == 'PASS' else 'See results file'} | **{status}** | `{src}` |")
summary = f"**{counts['PASS']} passed, {counts['FAIL']} failed, {counts['SKIP']} skipped** (automated)."
report = (ROOT / "docs" / "testing" / "TEST_EXECUTION_REPORT.template.md").read_text(encoding="utf-8")
report = report.replace("{{GENERATED}}", datetime.now().strftime("%Y-%m-%d %H:%M")).replace("{{SUMMARY}}", summary).replace(
    "{{ROWS}}", "\n".join(rows))
(ROOT / "docs" / "testing" / "TEST_EXECUTION_REPORT.md").write_text(report, encoding="utf-8")
print(summary)
