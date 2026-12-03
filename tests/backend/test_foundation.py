"""Module 2 Foundation tests — auth, RBAC + entity scope, audit, import, settings.
Requirement IDs in test names/docstrings map to docs/requirements/REQUIREMENT_TRACEABILITY_MATRIX.md."""
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlalchemy import select, text

from conftest import D, PW
from app.core.config import get_settings
from app.models import AuditLog, Employee, Entity, User


# ---------------------------------------------------------------- FND-01 authentication
def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["database"] == "ok"


def test_login_valid_returns_token_and_cookie(client):
    r = client.post("/api/auth/login", json={"email": f"talent.lead@{D}", "password": PW})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and "TALENT_LEAD" in body["user"]["roles"]
    assert get_settings().cookie_name in r.cookies
    client.cookies.clear()


def test_login_invalid_password(client):
    r = client.post("/api/auth/login", json={"email": f"admin@{D}", "password": "nope"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"


def test_login_unknown_user_same_error(client):
    r = client.post("/api/auth/login", json={"email": f"ghost@{D}", "password": "nope"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"


def test_no_token_401(client):
    assert client.get("/api/auth/me").status_code == 401


def test_tampered_token_401(client, tokens):
    tok = tokens["admin"]["Authorization"][7:]
    bad = tok[:-3] + ("aaa" if tok[-3:] != "aaa" else "bbb")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {bad}"}).status_code == 401


def test_expired_token_401(client, db):
    u = db.execute(select(User).where(User.email == f"admin@{D}")).scalar_one()
    s = get_settings()
    tok = jwt.encode({"sub": str(u.id), "tv": u.token_version, "exp": datetime.now(UTC) - timedelta(minutes=1)},
                     s.jwt_secret, algorithm="HS256")
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 401 and "expired" in r.json()["error"]["message"].lower()


def test_logout_revokes_token(client, throwaway_user):
    r = client.post("/api/auth/login", json={"email": throwaway_user, "password": PW})
    client.cookies.clear()
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=h).status_code == 200
    assert client.post("/api/auth/logout", headers=h).status_code == 200
    assert client.get("/api/auth/me", headers=h).status_code == 401


def test_cookie_auth_requires_csrf_header_for_writes(client, throwaway_user):
    r = client.post("/api/auth/login", json={"email": throwaway_user, "password": PW})
    assert r.status_code == 200
    assert client.get("/api/auth/me").status_code == 200  # cookie works for reads
    assert client.post("/api/auth/logout").status_code == 403  # no X-Requested-With
    assert client.post("/api/auth/logout", headers={"X-Requested-With": "fetch"}).status_code == 200
    client.cookies.clear()


def test_account_lockout_after_failed_attempts(client, db):
    for _ in range(5):
        client.post("/api/auth/login", json={"email": f"assessor@{D}", "password": "wrong-pass"})
    r = client.post("/api/auth/login", json={"email": f"assessor@{D}", "password": PW})
    assert r.status_code == 401  # locked even with the right password
    db.execute(text("UPDATE users SET locked_until=NULL, failed_logins=0 WHERE email=:e"), {"e": f"assessor@{D}"})
    db.commit()
    assert client.post("/api/auth/login", json={"email": f"assessor@{D}", "password": PW}).status_code == 200
    client.cookies.clear()


# ---------------------------------------------------------------- ACC role-based access (backend enforced)
@pytest.mark.parametrize("who,expected", [
    ("admin", 200), ("programme.owner", 200), ("talent.lead", 403), ("hrbp.energy", 403),
    ("exec.automotive", 403), ("line.manager", 403), ("employee", 403), ("assessor", 403)])
def test_acc03_users_and_settings_admin_po_only(client, tokens, who, expected):
    assert client.get("/api/admin/users", headers=tokens[who]).status_code == expected
    assert client.get("/api/admin/settings", headers=tokens[who]).status_code == expected


@pytest.mark.parametrize("who,expected", [
    ("admin", 200), ("programme.owner", 200), ("talent.lead", 200), ("hrbp.energy", 403),
    ("exec.automotive", 403), ("line.manager", 403), ("employee", 403), ("assessor", 403)])
def test_acc15_audit_log_admin_po_tl_only(client, tokens, who, expected):
    assert client.get("/api/audit", headers=tokens[who]).status_code == expected


def test_acc03_settings_manage_admin_only(client, tokens):
    body = {"value": {"employee_can_see_succession": False}}
    assert client.put("/api/admin/settings/employee_visibility", json=body, headers=tokens["programme.owner"]).status_code == 403
    assert client.put("/api/admin/settings/employee_visibility", json=body, headers=tokens["admin"]).status_code == 200


def test_acc06_admin_has_no_talent_card_access(client, tokens):
    assert client.get("/api/employees?scope=cards", headers=tokens["admin"]).status_code == 403


def test_acc02_hrbp_card_scope_limited_to_entity(client, tokens, db):
    eic = db.execute(select(Entity).where(Entity.code == "EIC")).scalar_one()
    r = client.get("/api/employees?scope=cards&page_size=200", headers=tokens["hrbp.energy"])
    assert r.status_code == 200
    items = r.json()["items"]
    assert items and all(i["entity"]["id"] == eic.id for i in items)


def test_acc06_line_manager_sees_only_team(client, tokens, db):
    lm = db.execute(select(User).where(User.email == f"line.manager@{D}")).scalar_one()
    team = db.execute(text("""WITH RECURSIVE t AS (SELECT id FROM employees WHERE manager_id=:m
                              UNION SELECT e.id FROM employees e JOIN t ON e.manager_id=t.id) SELECT id FROM t"""),
                      {"m": lm.employee_id}).scalars().all()
    r = client.get("/api/employees?scope=cards&page_size=200", headers=tokens["line.manager"])
    ids = {i["id"] for i in r.json()["items"]}
    assert ids == set(team) and lm.employee_id not in ids


@pytest.mark.parametrize("who", ["employee", "assessor"])
def test_acc17_18_employee_and_assessor_cannot_browse_people(client, tokens, who):
    assert client.get("/api/employees", headers=tokens[who]).status_code == 403
    assert client.get("/api/employees?scope=cards", headers=tokens[who]).status_code == 403


def test_entity_scope_on_employee_master(client, tokens, db):
    fsc_emp = db.execute(select(Employee).join(Entity).where(Entity.code == "FSC")).scalars().first()
    eic_emp = db.execute(select(Employee).join(Entity).where(Entity.code == "EIC")).scalars().first()
    assert client.get(f"/api/employees/{fsc_emp.id}/master", headers=tokens["hrbp.energy"]).status_code == 403
    assert client.get(f"/api/employees/{eic_emp.id}/master", headers=tokens["hrbp.energy"]).status_code == 200


# ---------------------------------------------------------------- FND-02/10 employee management + validation
def _emp_body(db, entity_code="EIC", no="T9001", email=None):
    ent = db.execute(select(Entity).where(Entity.code == entity_code)).scalar_one()
    any_emp = db.execute(select(Employee).where(Employee.entity_id == ent.id)).scalars().first()
    return {"employee_no": no, "first_name": "Test", "last_name": "Person", "email": email or f"{no.lower()}@{D}",
            "job_title": "Analyst", "grade": "G11", "entity_id": ent.id, "function_id": any_emp.function_id,
            "level_id": any_emp.level_id, "manager_id": any_emp.id, "location": "Dammam", "hire_date": "2024-01-10",
            "date_of_birth": "1990-05-05", "gender": "F", "nationality_group": "Other", "retention_risk": "LOW"}


def test_employee_create_persist_and_audit(client, tokens, db):
    body = _emp_body(db)
    r = client.post("/api/employees", json=body, headers=tokens["hrbp.energy"])
    assert r.status_code == 201, r.text
    eid = r.json()["id"]
    db.expire_all()
    e = db.get(Employee, eid)
    assert e is not None and e.full_name == "Test Person"
    a = db.execute(select(AuditLog).where(AuditLog.entity_type == "employee", AuditLog.entity_id == str(eid),
                                          AuditLog.action == "CREATE")).scalar_one()
    assert a.user_email == f"hrbp.energy@{D}"
    # duplicate number rejected
    assert client.post("/api/employees", json=body, headers=tokens["hrbp.energy"]).status_code == 409


def test_employee_create_validation_errors(client, tokens, db):
    body = _emp_body(db, no="T9002") | {"email": "not-an-email", "hire_date": "2099-01-01"}
    r = client.post("/api/employees", json=body, headers=tokens["talent.lead"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_hrbp_cannot_create_employee_in_other_entity(client, tokens, db):
    r = client.post("/api/employees", json=_emp_body(db, "FSC", "T9003"), headers=tokens["hrbp.energy"])
    assert r.status_code == 403


# ---------------------------------------------------------------- FND-04 audit integrity
def test_login_is_audited(client, db):
    client.post("/api/auth/login", json={"email": f"talent.lead@{D}", "password": PW})
    client.cookies.clear()
    row = db.execute(select(AuditLog).where(AuditLog.action == "LOGIN", AuditLog.user_email == f"talent.lead@{D}")
                     .order_by(AuditLog.id.desc())).scalars().first()
    assert row is not None


def test_audit_log_is_append_only(db):
    row_id = db.execute(select(AuditLog.id)).scalars().first()
    with pytest.raises(Exception, match="append-only"):
        db.execute(text("UPDATE audit_log SET summary='tampered' WHERE id=:i"), {"i": row_id})
        db.commit()
    db.rollback()
    with pytest.raises(Exception, match="append-only"):
        db.execute(text("DELETE FROM audit_log WHERE id=:i"), {"i": row_id})
        db.commit()
    db.rollback()


def test_failed_login_audit_has_no_password(db, client):
    client.post("/api/auth/login", json={"email": f"admin@{D}", "password": "SuperSecretGuess1"})
    rows = db.execute(text("SELECT summary, coalesce(details::text,'') FROM audit_log WHERE action='LOGIN_FAILED'")).all()
    assert rows and all("SuperSecretGuess1" not in s + d for s, d in rows)


# ---------------------------------------------------------------- FND-03/06 import + data-quality check
CSV_HEADER = ("employee_no,first_name,last_name,email,job_title,grade,entity_code,function_code,level_code,"
              "manager_employee_no,location,hire_date,date_of_birth,gender,nationality_group,retention_risk\n")


def test_import_validate_flags_dq_issues_and_commit(client, tokens, db):
    csv_body = CSV_HEADER + (
        f"N5001,Lina,Testa,n5001@{D},Analyst,G11,EIC,FIN,L5,,Dammam,2023-02-01,1992-03-03,F,Other,LOW\n"
        f"N5002,Omar,Testb,n5002@{D},Analyst,G11,EIC,FIN,L5,N5001,Dammam,2023-02-01,1991-03-03,M,Other,LOW\n"
        f"N5002,Dup,Row,dup@{D},Analyst,G11,EIC,FIN,L5,,Dammam,2023-02-01,1991-03-03,M,Other,LOW\n"
        f"N5003,Bad,Date,n5003@{D},Analyst,G11,EIC,FIN,L5,,Dammam,2099-02-01,1991-03-03,M,Other,LOW\n"
        f"N5004,No,Entity,n5004@{D},Analyst,G11,XXX,FIN,L5,,Dammam,2023-02-01,,M,Other,LOW\n"
        f"N5005,Out,Scope,n5005@{D},Analyst,G11,FSC,FIN,L5,,Dubai,2023-02-01,1990-01-01,M,Other,LOW\n")
    r = client.post("/api/imports", data={"kind": "employees"}, files={"file": ("people.csv", csv_body, "text/csv")},
                    headers=tokens["hrbp.energy"])
    assert r.status_code == 201, r.text
    b = r.json()
    codes = {(i["row"], i["code"]) for i in b["issues"]}
    assert (3, "duplicate_in_file") in codes and (4, "duplicate_in_file") in codes
    assert (5, "odd_value") in codes and (6, "unknown") in codes and (7, "out_of_scope") in codes
    assert b["valid_rows"] == 1  # only N5001
    sug = b["ai_suggestion"]
    assert sug["provider"] == "local-deterministic" and sug["status"] == "PENDING"
    assert "not an LLM" in sug["output"]["provider_label"]
    c = client.post(f"/api/imports/{b['id']}/commit", headers=tokens["hrbp.energy"])
    assert c.status_code == 200 and c.json()["result"]["created"] == 1
    db.expire_all()
    assert db.execute(select(Employee).where(Employee.employee_no == "N5001")).scalar_one_or_none() is not None
    assert client.post(f"/api/imports/{b['id']}/commit", headers=tokens["hrbp.energy"]).status_code == 409


def test_import_rejects_missing_columns_and_bad_type(client, tokens):
    r = client.post("/api/imports", data={"kind": "employees"}, files={"file": ("x.csv", "a,b\n1,2\n", "text/csv")},
                    headers=tokens["talent.lead"])
    assert r.status_code == 400 and "missing_columns" in r.json()["error"]["details"]
    r = client.post("/api/imports", data={"kind": "employees"}, files={"file": ("x.exe", b"MZ", "application/octet-stream")},
                    headers=tokens["talent.lead"])
    assert r.status_code == 400


def test_import_forbidden_for_exec(client, tokens):
    r = client.post("/api/imports", data={"kind": "employees"}, files={"file": ("p.csv", CSV_HEADER, "text/csv")},
                    headers=tokens["exec.automotive"])
    assert r.status_code == 403


def test_performance_import(client, tokens, db):
    e = db.execute(select(Employee).join(Entity).where(Entity.code == "EIC")).scalars().first()
    body = f"employee_no,year,performance_rating,potential\n{e.employee_no},2022,4,HIGH\n{e.employee_no},2021,9,\n"
    r = client.post("/api/imports", data={"kind": "performance"}, files={"file": ("perf.csv", body, "text/csv")},
                    headers=tokens["talent.lead"])
    assert r.status_code == 201 and r.json()["valid_rows"] == 1 and r.json()["error_rows"] == 1
    assert client.post(f"/api/imports/{r.json()['id']}/commit", headers=tokens["talent.lead"]).status_code == 200


# ---------------------------------------------------------------- AI-01/02/03 suggestion lifecycle (DQ feature)
def test_ai_decision_reject_requires_reason_and_is_recorded(client, tokens):
    r = client.post("/api/imports", data={"kind": "performance"},
                    files={"file": ("p.csv", "employee_no,year,performance_rating\nNOPE,2024,3\n", "text/csv")},
                    headers=tokens["talent.lead"])
    sid = r.json()["ai_suggestion_id"]
    assert client.post(f"/api/ai/suggestions/{sid}/decision", json={"decision": "REJECT"},
                       headers=tokens["talent.lead"]).status_code == 400
    ok = client.post(f"/api/ai/suggestions/{sid}/decision", json={"decision": "REJECT", "comment": "Not useful"},
                     headers=tokens["talent.lead"])
    assert ok.status_code == 200 and ok.json()["status"] == "REJECTED"
    again = client.post(f"/api/ai/suggestions/{sid}/decision", json={"decision": "ACCEPT"}, headers=tokens["talent.lead"])
    assert again.status_code == 409


def test_ai_suggestion_not_visible_to_unrelated_user(client, tokens):
    r = client.post("/api/imports", data={"kind": "performance"},
                    files={"file": ("p.csv", "employee_no,year,performance_rating\nNOPE,2024,3\n", "text/csv")},
                    headers=tokens["talent.lead"])
    sid = r.json()["ai_suggestion_id"]
    assert client.get(f"/api/ai/suggestions/{sid}", headers=tokens["employee"]).status_code == 403
    assert client.get(f"/api/ai/suggestions/{sid}", headers=tokens["exec.automotive"]).status_code == 403


# ---------------------------------------------------------------- admin user & permission management
def test_admin_user_lifecycle(client, tokens, db):
    eic = db.execute(select(Entity).where(Entity.code == "EIC")).scalar_one()
    body = {"email": f"new.hrbp@{D}", "full_name": "New HRBP (test)", "password": "LongEnough#123",
            "roles": ["HRBP"], "entity_ids": [eic.id]}
    r = client.post("/api/admin/users", json=body, headers=tokens["admin"])
    assert r.status_code == 201
    uid = r.json()["id"]
    login = client.post("/api/auth/login", json={"email": body["email"], "password": body["password"]})
    client.cookies.clear()
    h = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/employees?scope=cards", headers=h).status_code == 200
    # deactivate -> token invalidated
    upd = body | {"is_active": False, "password": None}
    assert client.put(f"/api/admin/users/{uid}", json=upd, headers=tokens["admin"]).status_code == 200
    assert client.get("/api/auth/me", headers=h).status_code == 401
    # PO can view users but not manage
    assert client.post("/api/admin/users", json=body | {"email": f"x@{D}"}, headers=tokens["programme.owner"]).status_code == 403


def test_permission_change_takes_effect_and_lockout_guard(client, tokens):
    r = client.put("/api/admin/roles/HRBP/permissions/audit.view", json={"scope": "ENTITY"}, headers=tokens["admin"])
    assert r.status_code == 200
    assert client.get("/api/audit", headers=tokens["hrbp.energy"]).status_code == 200
    client.put("/api/admin/roles/HRBP/permissions/audit.view", json={"scope": None}, headers=tokens["admin"])
    assert client.get("/api/audit", headers=tokens["hrbp.energy"]).status_code == 403
    g = client.put("/api/admin/roles/ADMIN/permissions/users.manage", json={"scope": None}, headers=tokens["admin"])
    assert g.status_code == 400
