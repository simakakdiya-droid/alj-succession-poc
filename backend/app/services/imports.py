"""HR data import (CSV / XLSX) with validation and data-quality checks (PDF p13-14).

Flow: parse -> validate + DQ check -> batch stored as VALIDATED (preview) -> commit
(upsert by employee_no). Nothing touches business tables before commit.
This file implements the HRISConnector role for files; an SAP SF / Workday / Oracle
connector would produce the same normalised rows (see providers/hris.py).
"""
import csv
import io
import re
from collections import Counter
from datetime import date, datetime

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import bad_request
from app.models import Employee, Entity, Function, JobLevel, PerformanceRecord, PotentialRecord
from app.policy.principal import ScopeSet

EMPLOYEE_COLUMNS = ["employee_no", "first_name", "last_name", "email", "job_title", "grade", "entity_code",
                    "function_code", "level_code", "manager_employee_no", "location", "hire_date",
                    "date_of_birth", "gender", "nationality_group", "retention_risk"]
EMPLOYEE_REQUIRED = ["employee_no", "first_name", "last_name", "email", "job_title", "grade", "entity_code",
                     "function_code", "level_code", "location", "hire_date"]
PERFORMANCE_COLUMNS = ["employee_no", "year", "performance_rating", "potential"]
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_ROWS = 5000


def parse_file(filename: str, content: bytes) -> list[dict]:
    name = filename.lower()
    if name.endswith(".csv"):
        text = content.decode("utf-8-sig", errors="strict")
        reader = csv.DictReader(io.StringIO(text))
        rows = [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in reader]
    elif name.endswith(".xlsx"):
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        ws = wb.worksheets[0]
        it = ws.iter_rows(values_only=True)
        header = [str(h or "").strip().lower() for h in next(it, [])]
        rows = []
        for vals in it:
            if vals is None or all(v in (None, "") for v in vals):
                continue
            rows.append({header[i]: _cell(v) for i, v in enumerate(vals) if i < len(header)})
    else:
        raise bad_request("Only .csv and .xlsx files are supported")
    if len(rows) > MAX_ROWS:
        raise bad_request(f"File has more than {MAX_ROWS} rows")
    return rows


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def _date(v: str) -> date | None:
    try:
        return date.fromisoformat(v)
    except ValueError:
        return None


def validate_employees(db: Session, rows: list[dict], scope: ScopeSet) -> tuple[list[dict], list[dict]]:
    """Returns (normalised valid rows, issues). Issue = {row, field, severity, code, message}."""
    issues: list[dict] = []
    if rows:
        missing_cols = [c for c in EMPLOYEE_REQUIRED if c not in rows[0]]
        if missing_cols:
            raise bad_request("Missing required columns", {"missing_columns": missing_cols, "expected": EMPLOYEE_COLUMNS})
    entities = {e.code: e for e in db.execute(select(Entity)).scalars()}
    functions = {f.code: f for f in db.execute(select(Function)).scalars()}
    levels = {lv.code: lv for lv in db.execute(select(JobLevel)).scalars()}
    existing = {e.employee_no: e for e in db.execute(select(Employee)).scalars()}
    existing_email = {e.email.lower(): e.employee_no for e in existing.values()}
    file_nos = Counter(r.get("employee_no", "") for r in rows)
    file_emails = Counter(r.get("email", "").lower() for r in rows)
    file_names = Counter((r.get("first_name", "").lower(), r.get("last_name", "").lower(), r.get("date_of_birth", "")) for r in rows)
    known_nos = set(existing) | set(file_nos)
    valid: list[dict] = []
    today = date.today()

    for i, r in enumerate(rows, start=2):  # row 1 = header
        errs: list[dict] = []

        def add(field, code, msg, sev="error"):
            (errs if sev == "error" else issues).append({"row": i, "field": field, "severity": sev, "code": code, "message": msg})

        for c in EMPLOYEE_REQUIRED:
            if not r.get(c):
                add(c, "missing", f"Required field '{c}' is empty")
        no = r.get("employee_no", "")
        if no and file_nos[no] > 1:
            add("employee_no", "duplicate_in_file", f"Employee number {no} appears {file_nos[no]} times")
        em = r.get("email", "").lower()
        if em and not EMAIL_RE.match(em):
            add("email", "invalid", "Email format is invalid")
        if em and file_emails[em] > 1:
            add("email", "duplicate_in_file", "Email appears more than once in the file")
        if em and existing_email.get(em) not in (None, no):
            add("email", "duplicate_existing", f"Email already used by employee {existing_email[em]}")
        name_key = (r.get("first_name", "").lower(), r.get("last_name", "").lower(), r.get("date_of_birth", ""))
        if r.get("first_name") and file_names[name_key] > 1:
            add("first_name", "possible_duplicate_person", "Same name and date of birth appear more than once", "warning")
        ent = entities.get(r.get("entity_code", "").upper())
        if r.get("entity_code") and ent is None:
            add("entity_code", "unknown", f"Unknown entity code '{r.get('entity_code')}'")
        elif ent is not None and not scope.allows(ent.id):
            add("entity_code", "out_of_scope", "You can only import employees for your own entity")
        if r.get("function_code") and r["function_code"].upper() not in functions:
            add("function_code", "unknown", f"Unknown function code '{r['function_code']}'")
        if r.get("level_code") and r["level_code"].upper() not in levels:
            add("level_code", "unknown", f"Unknown level code '{r['level_code']}'")
        mgr = r.get("manager_employee_no", "")
        if mgr and mgr not in known_nos:
            add("manager_employee_no", "unknown", f"Manager {mgr} not found in file or system")
        if mgr and mgr == no:
            add("manager_employee_no", "self_manager", "Employee cannot be their own manager")
        hd = _date(r.get("hire_date", "")) if r.get("hire_date") else None
        if r.get("hire_date") and hd is None:
            add("hire_date", "invalid", "Hire date must be YYYY-MM-DD")
        elif hd and hd > today:
            add("hire_date", "odd_value", "Hire date is in the future")
        dob = _date(r.get("date_of_birth", "")) if r.get("date_of_birth") else None
        if r.get("date_of_birth") and dob is None:
            add("date_of_birth", "invalid", "Date of birth must be YYYY-MM-DD")
        elif dob:
            age = (today - dob).days // 365
            if age < 18 or age > 75:
                add("date_of_birth", "odd_value", f"Implausible age {age}")
            if hd and (hd - dob).days // 365 < 16:
                add("hire_date", "odd_value", "Hired before age 16", "warning")
        elif not r.get("date_of_birth"):
            add("date_of_birth", "missing_optional", "Date of birth missing — retirement-window risk cannot be assessed", "warning")
        g = r.get("gender", "").upper()
        if g and g not in ("F", "M"):
            add("gender", "invalid", "Gender must be F or M (or blank)")
        rr = (r.get("retention_risk") or "LOW").upper()
        if rr not in ("LOW", "MEDIUM", "HIGH"):
            add("retention_risk", "invalid", "Retention risk must be LOW, MEDIUM or HIGH")
        if errs:
            issues.extend(errs)
            continue
        valid.append({
            "employee_no": no, "first_name": r["first_name"], "last_name": r["last_name"], "email": em,
            "job_title": r["job_title"], "grade": r["grade"], "entity_id": ent.id,
            "function_id": functions[r["function_code"].upper()].id, "level_id": levels[r["level_code"].upper()].id,
            "manager_employee_no": mgr or None, "location": r["location"], "hire_date": hd.isoformat(),
            "date_of_birth": dob.isoformat() if dob else None, "gender": g or None,
            "nationality_group": r.get("nationality_group") or None, "retention_risk": rr,
            "_action": "update" if no in existing else "create",
        })
    return valid, issues


def validate_performance(db: Session, rows: list[dict], scope: ScopeSet) -> tuple[list[dict], list[dict]]:
    issues: list[dict] = []
    if rows:
        missing_cols = [c for c in ("employee_no", "year", "performance_rating") if c not in rows[0]]
        if missing_cols:
            raise bad_request("Missing required columns", {"missing_columns": missing_cols, "expected": PERFORMANCE_COLUMNS})
    emps = {e.employee_no: e for e in db.execute(select(Employee)).scalars()}
    seen = Counter((r.get("employee_no"), r.get("year")) for r in rows)
    valid = []
    this_year = date.today().year
    for i, r in enumerate(rows, start=2):
        errs = []

        def add(field, code, msg):
            errs.append({"row": i, "field": field, "severity": "error", "code": code, "message": msg})

        e = emps.get(r.get("employee_no", ""))
        if e is None:
            add("employee_no", "unknown", "Unknown employee number")
        elif not scope.allows(e.entity_id):
            add("employee_no", "out_of_scope", "Employee is outside your entity")
        try:
            year = int(r.get("year", ""))
            if year < 2000 or year > this_year:
                add("year", "odd_value", f"Year {year} is out of range")
        except ValueError:
            add("year", "invalid", "Year must be a number")
            year = 0
        try:
            rating = int(r.get("performance_rating", ""))
            if not 1 <= rating <= 5:
                add("performance_rating", "odd_value", "Rating must be 1-5")
        except ValueError:
            add("performance_rating", "invalid", "Rating must be a whole number 1-5")
            rating = 0
        pot = (r.get("potential") or "").upper()
        if pot and pot not in ("LOW", "MEDIUM", "HIGH"):
            add("potential", "invalid", "Potential must be LOW, MEDIUM or HIGH")
        if seen[(r.get("employee_no"), r.get("year"))] > 1:
            add("year", "duplicate_in_file", "Same employee and year appear more than once")
        if errs:
            issues.extend(errs)
            continue
        valid.append({"employee_id": e.id, "employee_no": e.employee_no, "year": year, "rating": rating, "potential": pot or None})
    return valid, issues


def commit_employees(db: Session, rows: list[dict], user_id: int) -> dict:
    by_no = {e.employee_no: e for e in db.execute(select(Employee)).scalars()}
    created = updated = 0
    for r in rows:
        data = {k: v for k, v in r.items() if not k.startswith("_") and k != "manager_employee_no"}
        data["hire_date"] = date.fromisoformat(data["hire_date"])
        data["date_of_birth"] = date.fromisoformat(data["date_of_birth"]) if data["date_of_birth"] else None
        data["full_name"] = f"{data['first_name']} {data['last_name']}"
        e = by_no.get(r["employee_no"])
        if e is None:
            e = Employee(**data, created_by_id=user_id)
            db.add(e)
            by_no[e.employee_no] = e
            created += 1
        else:
            for k, v in data.items():
                setattr(e, k, v)
            e.updated_by_id = user_id
            updated += 1
    db.flush()
    for r in rows:  # second pass: reporting lines
        mgr = by_no.get(r["manager_employee_no"]) if r["manager_employee_no"] else None
        by_no[r["employee_no"]].manager_id = mgr.id if mgr else None
    return {"created": created, "updated": updated}


def commit_performance(db: Session, rows: list[dict], user_id: int) -> dict:
    created = updated = 0
    for r in rows:
        pr = db.execute(select(PerformanceRecord).where(PerformanceRecord.employee_id == r["employee_id"],
                                                        PerformanceRecord.year == r["year"])).scalar_one_or_none()
        if pr:
            pr.rating, pr.updated_by_id = r["rating"], user_id
            updated += 1
        else:
            db.add(PerformanceRecord(employee_id=r["employee_id"], year=r["year"], rating=r["rating"], created_by_id=user_id))
            created += 1
        if r["potential"]:
            pot = db.execute(select(PotentialRecord).where(PotentialRecord.employee_id == r["employee_id"],
                                                           PotentialRecord.year == r["year"])).scalar_one_or_none()
            if pot:
                pot.potential = r["potential"]
            else:
                db.add(PotentialRecord(employee_id=r["employee_id"], year=r["year"], potential=r["potential"], created_by_id=user_id))
    return {"created": created, "updated": updated}
