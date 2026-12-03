"""End-to-end business scenario through the HTTP API (Brief §11 E2E steps 1-15), on the
test database, acting as several fictional users in sequence. Complements the browser run.

Run:  cd tests/e2e && ..\\..\\backend\\.venv\\Scripts\\python.exe -m pytest -q
"""
import io
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from conftest import D, PW, client, seeded_db  # noqa: E402,F401  (reuse backend fixtures)


def login(client, who):
    r = client.post("/api/auth/login", json={"email": f"{who}@{D}", "password": PW})
    assert r.status_code == 200, r.text
    client.cookies.clear()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_full_succession_cycle(client):
    admin, tl, hrbp, po, lm, emp, exec_adc = (login(client, w) for w in
                                              ("admin", "talent.lead", "hrbp.energy", "programme.owner", "line.manager", "employee", "exec.automotive"))
    # 1-2. Admin: organisation structure (new entity) and access
    ent = client.post("/api/admin/entities", json={"code": "E2E", "name": "E2E Test Co. (fictional)"}, headers=admin)
    assert ent.status_code == 201
    ents = {e["code"]: e for e in client.get("/api/org/entities", headers=admin).json()}
    fns = {f["code"]: f for f in client.get("/api/org/functions", headers=admin).json()}
    lvls = {lv["code"]: lv for lv in client.get("/api/org/levels", headers=admin).json()}
    # 3. Add employees via import (HR data load + AI data-quality check)
    csv = ("employee_no,first_name,last_name,email,job_title,grade,entity_code,function_code,level_code,manager_employee_no,location,hire_date,date_of_birth,gender,nationality_group,retention_risk\n"
           f"X1001,Mona,Example,x1001@{D},Finance Director,G15,EIC,FIN,L3,,Dammam,2015-01-01,1968-01-01,F,Other,HIGH\n"
           f"X1002,Ali,Sample,x1002@{D},Financial Controller,G13,EIC,FIN,L4,X1001,Dammam,2018-01-01,1985-02-02,M,Other,LOW\n"
           f"X1003,Rua,Demo,x1003@{D},Treasury Manager,G13,EIC,FIN,L4,X1001,Dammam,2019-01-01,1987-03-03,F,Other,LOW\n")
    b = client.post("/api/imports", data={"kind": "employees"}, files={"file": ("people.csv", csv, "text/csv")}, headers=tl).json()
    assert b["valid_rows"] == 3 and b["ai_suggestion"]["provider"] == "local-deterministic"
    assert client.post(f"/api/imports/{b['id']}/commit", headers=tl).json()["result"]["created"] == 3
    people = {e["employee_no"]: e["id"] for e in client.get("/api/employees?q=X100&page_size=10", headers=tl).json()["items"]}
    assert set(people) == {"X1001", "X1002", "X1003"}
    # 4-5. HRBP proposes a critical role with requirements; Programme Owner approves
    role = client.post("/api/roles", json={
        "title": "Finance Director (E2E)", "entity_id": ents["EIC"]["id"], "function_id": fns["FIN"]["id"], "level_id": lvls["L3"]["id"],
        "incumbent_employee_id": people["X1001"], "description": "E2E role", "requirements": "Group reporting, treasury",
        "required_skills": [{"skill": "Treasury management", "level": 4}, {"skill": "IFRS reporting", "level": 4}],
        "strategic_importance": 5, "business_impact": 5, "vacancy_risk": 5, "continuity_need": 4}, headers=hrbp).json()
    rid = role["id"]
    client.post(f"/api/roles/{rid}/submit", headers=hrbp)
    assert client.post(f"/api/roles/{rid}/approve", json={"comment": "Approved"}, headers=po).json()["status"] == "APPROVED"
    risk = client.post(f"/api/roles/{rid}/ai/risk", headers=po).json()
    assert client.post(f"/api/ai/suggestions/{risk['id']}/decision", json={"decision": "ACCEPT"}, headers=po).json()["status"] == "ACCEPTED"
    # 6-7. Nominate successors with evidence and assess readiness
    for no, band, backup in (("X1002", "READY_SOON", True), ("X1003", "READY_LATER", False)):
        r = client.post(f"/api/succession/roles/{rid}/entries", json={"employee_id": people[no], "readiness": band, "is_emergency_backup": backup,
                        "rationale": "E2E", "evidence": [{"evidence_type": "EXPERIENCE", "description": "Leads controllership"}]}, headers=hrbp)
        assert r.status_code == 201
    client.post(f"/api/succession/roles/{rid}/submit", json={}, headers=hrbp)
    client.post(f"/api/succession/roles/{rid}/review", json={"comment": "ok"}, headers=hrbp)
    assert client.post(f"/api/succession/roles/{rid}/approve", json={}, headers=po).json()["status"] == "APPROVED"
    view = client.get(f"/api/succession/roles/{rid}", headers=po).json()
    assert view["risk"]["stats"]["ready_soon"] == 1 and view["risk"]["stats"]["has_backup"]
    # 8-9. Open a talent review, complete 9-box placements, calibrate, sign off
    cyc = client.post("/api/reviews", json={"name": "E2E Review 2027", "year": 2027, "start_date": str(date.today()),
                                            "end_date": str(date.today() + timedelta(days=30)), "scope_entity_ids": [ents["EIC"]["id"]]}, headers=tl).json()
    open_cycles = [c for c in client.get("/api/reviews", headers=tl).json() if c["status"] in ("OPEN", "CALIBRATION")]
    for c in open_cycles:  # only one open cycle is allowed
        client.post(f"/api/reviews/{c['id']}/status", json={"to": "CALIBRATION"}, headers=tl) if c["status"] == "OPEN" else None
        client.post(f"/api/reviews/{c['id']}/status", json={"to": "SIGNED_OFF"}, headers=po)
    assert client.post(f"/api/reviews/{cyc['id']}/status", json={"to": "OPEN"}, headers=tl).json()["status"] == "OPEN"
    client.post(f"/api/reviews/{cyc['id']}/placements", json={"employee_id": people["X1002"], "performance": 3, "potential": 3}, headers=hrbp)
    client.post(f"/api/reviews/{cyc['id']}/status", json={"to": "CALIBRATION"}, headers=tl)
    client.post(f"/api/reviews/{cyc['id']}/placements", json={"employee_id": people["X1002"], "performance": 2, "potential": 3,
                                                               "reason": "Calibrated vs peers"}, headers=tl)
    assert client.post(f"/api/reviews/{cyc['id']}/status", json={"to": "SIGNED_OFF"}, headers=po).json()["locked"]
    # 10. 3Bs recommendation reviewed and recorded
    adv = client.post(f"/api/roles/{rid}/ai/advise-3b", headers=hrbp).json()
    assert client.post(f"/api/ai/suggestions/{adv['id']}/decision", json={"decision": "ACCEPT"}, headers=hrbp).status_code == 200
    acts = client.get(f"/api/actions?role_id={rid}", headers=po).json()
    assert acts and acts[0]["status"] == "PROPOSED"
    approver = po if acts[0]["requires_po_signoff"] else tl
    assert client.post(f"/api/actions/{acts[0]['id']}/approve", json={}, headers=approver).json()["status"] == "APPROVED"
    # 11-12. IDP created from gaps, agreed, progress updated
    idp_s = client.post("/api/idps/ai/draft", json={"employee_id": people["X1002"], "target_role_id": rid}, headers=hrbp).json()
    client.post(f"/api/ai/suggestions/{idp_s['id']}/decision", json={"decision": "ACCEPT"}, headers=hrbp)
    idp = next(i for i in client.get(f"/api/idps?employee_id={people['X1002']}", headers=hrbp).json())
    client.post(f"/api/idps/{idp['id']}/agree", headers=hrbp)
    upd = client.put(f"/api/idp-activities/{idp['activities'][0]['id']}", json={"progress_pct": 50}, headers=hrbp)
    assert upd.json()["status"] == "IN_PROGRESS"
    # 13. Analytics reflect persisted records
    a = client.get(f"/api/analytics/summary?entity_id={ents['EIC']['id']}", headers=po).json()
    assert any(r["id"] == rid for r in a["top_risk_roles"]) or a["kpis"]["critical_roles"] >= 1
    # 14. Audit history covers the flow
    audit = client.get(f"/api/audit?entity_type=critical_role&entity_id={rid}&page_size=200", headers=admin).json()["items"]
    actions = {x["action"] for x in audit}
    assert {"CREATE", "SUBMIT", "APPROVE", "AI_SUGGEST", "AI_DECISION"} <= actions
    # 15. Restricted users cannot reach the same records
    assert client.get(f"/api/roles/{rid}", headers=exec_adc).status_code == 403
    assert client.get(f"/api/talent/{people['X1002']}", headers=emp).status_code == 403
    assert client.get(f"/api/succession/roles/{rid}", headers=login(client, "hrbp.finserv")).status_code == 403
    assert client.post("/api/assistant/ask", json={"question": "Which roles are high risk?"}, headers=emp).status_code == 403
