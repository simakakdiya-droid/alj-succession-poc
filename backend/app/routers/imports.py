"""HR data import endpoints (PDF p13: Excel/CSV import with validation; p14 AI data-quality check)."""
import time
from collections import Counter

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.service import create_suggestion, ev, register, suggestion_out
from app.audit.service import audit
from app.auth.deps import get_principal
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import bad_request, conflict, forbidden
from app.models import ImportBatch
from app.policy.principal import Principal
from app.services import imports as svc
from app.services.common import get_or_404, iso

router = APIRouter(prefix="/api/imports", tags=["imports"])

register("data_quality", ("import.run",), None,
         viewer=lambda p, s, db: p.has("import.run"))


def batch_out(b: ImportBatch, include_rows: bool = False) -> dict:
    out = {"id": b.id, "kind": b.kind, "filename": b.filename, "status": b.status, "total_rows": b.total_rows,
           "valid_rows": b.valid_rows, "error_rows": b.error_rows, "issues": b.issues,
           "ai_suggestion_id": b.ai_suggestion_id, "created_at": iso(b.created_at), "created_by_id": b.created_by_id}
    if include_rows:
        out["preview"] = b.rows[:50]
    return out


def _dq_suggestion(db: Session, p: Principal, b: ImportBatch, started: float):
    by_code = Counter(i["code"] for i in b.issues)
    errors = [i for i in b.issues if i["severity"] == "error"]
    warnings = [i for i in b.issues if i["severity"] == "warning"]
    lines = [f"Checked {b.total_rows} rows in '{b.filename}': {b.valid_rows} ready to import, "
             f"{len({i['row'] for i in errors})} rows blocked by errors, {len(warnings)} warnings."]
    labels = {"missing": "missing required fields", "duplicate_in_file": "duplicates within the file",
              "duplicate_existing": "clashes with existing records", "unknown": "unknown codes or references",
              "odd_value": "odd or implausible values", "invalid": "invalid formats",
              "missing_optional": "missing optional data", "possible_duplicate_person": "possible duplicate people",
              "out_of_scope": "rows outside your entity", "self_manager": "self-referencing managers"}
    for code, n in by_code.most_common():
        lines.append(f"- {n} × {labels.get(code, code)}")
    if not b.issues:
        lines.append("No gaps or errors found.")
    lines.append("Review the flagged rows; fix them in the source file and re-upload, or commit only the valid rows.")
    return create_suggestion(
        db, p, feature="data_quality", subject_type="import_batch", subject_id=b.id,
        facts={"total": b.total_rows, "valid": b.valid_rows, "issue_counts": dict(by_code)},
        local_text="\n".join(lines),
        structured={"issue_counts": dict(by_code), "blocked_rows": sorted({i["row"] for i in errors})[:200]},
        evidence=[ev("import_batch", b.id, f"Import batch #{b.id} ({b.filename})", f"/admin/import?batch={b.id}")],
        missing=[f"Row {i['row']}: {i['message']}" for i in warnings[:20]],
        started=started)


@router.post("", status_code=201)
async def upload(request: Request, kind: str = Form(..., pattern="^(employees|performance)$"),
                 file: UploadFile = File(...), p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    scope = p.require("import.run")
    t0 = time.perf_counter()
    content = await file.read(get_settings().max_upload_mb * 1024 * 1024 + 1)
    if len(content) > get_settings().max_upload_mb * 1024 * 1024:
        raise bad_request("File too large")
    rows = svc.parse_file(file.filename or "upload", content)
    if not rows:
        raise bad_request("File contains no data rows")
    valid, issues = (svc.validate_employees if kind == "employees" else svc.validate_performance)(db, rows, scope)
    b = ImportBatch(kind=kind, filename=(file.filename or "upload")[:255], status="VALIDATED", total_rows=len(rows),
                    valid_rows=len(valid), error_rows=len({i["row"] for i in issues if i["severity"] == "error"}),
                    issues=issues, rows=valid, created_by_id=p.id,
                    entity_scope=[] if scope.all else sorted(scope.entity_ids))
    db.add(b)
    db.flush()
    audit(db, user=p, action="IMPORT_VALIDATE", entity_type="import_batch", entity_id=b.id, request=request,
          summary=f"Validated {kind} import {b.filename}: {b.valid_rows}/{b.total_rows} valid")
    db.commit()
    s = _dq_suggestion(db, p, b, t0)
    b.ai_suggestion_id = s.id
    db.commit()
    return batch_out(b, include_rows=True) | {"ai_suggestion": suggestion_out(s)}


@router.get("")
def list_batches(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("import.run")
    rows = db.execute(select(ImportBatch).order_by(ImportBatch.id.desc()).limit(50)).scalars().all()
    if not p.scope("import.run").all:
        rows = [b for b in rows if b.created_by_id == p.id]
    return [batch_out(b) for b in rows]


@router.get("/{batch_id}")
def get_batch(batch_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    scope = p.require("import.run")
    b = get_or_404(db, ImportBatch, batch_id, "Import batch")
    if not scope.all and b.created_by_id != p.id:
        raise forbidden()
    return batch_out(b, include_rows=True)


@router.post("/{batch_id}/commit")
def commit(batch_id: int, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    scope = p.require("import.run")
    b = get_or_404(db, ImportBatch, batch_id, "Import batch")
    if not scope.all and b.created_by_id != p.id:
        raise forbidden()
    if b.status != "VALIDATED":
        raise conflict(f"Batch is {b.status}")
    if not b.rows:
        raise bad_request("No valid rows to import")
    result = (svc.commit_employees if b.kind == "employees" else svc.commit_performance)(db, b.rows, p.id)
    b.status, b.updated_by_id = "COMMITTED", p.id
    audit(db, user=p, action="IMPORT_COMMIT", entity_type="import_batch", entity_id=b.id, request=request,
          summary=f"Committed {b.kind} import {b.filename}", details=result)
    db.commit()
    return batch_out(b) | {"result": result}


@router.get("/templates/{kind}")
def template(kind: str, p: Principal = Depends(get_principal)):
    p.require("import.run")
    if kind == "employees":
        return {"columns": svc.EMPLOYEE_COLUMNS, "required": svc.EMPLOYEE_REQUIRED}
    if kind == "performance":
        return {"columns": svc.PERFORMANCE_COLUMNS, "required": ["employee_no", "year", "performance_rating"]}
    raise bad_request("Unknown template")
