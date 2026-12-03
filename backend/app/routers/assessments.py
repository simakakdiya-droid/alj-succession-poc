"""Capability 5 — Leadership assessment uploads + AI assessment reader (PDF p7, p9, p14)."""
import io
from datetime import date

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import features as ai
from app.ai.service import suggestion_out
from app.audit.service import audit
from app.auth.deps import get_principal
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import bad_request, forbidden
from app.models import Assessment, Employee, StoredFile
from app.policy.principal import Principal
from app.providers.storage import get_storage
from app.services.common import get_or_404, iso
from app.services.scoping import employee_allowed
from app.services.talent import assessment_out

router = APIRouter(prefix="/api/assessments", tags=["assessments"])
PDF_MAGIC = b"%PDF-"


@router.get("")
def list_assessments(p: Principal = Depends(get_principal), db: Session = Depends(get_db), employee_id: int | None = None,
                     extract_status: str | None = None):
    full = p.scope("assessment.view")
    summ = p.scope("assessment.summary")
    up = p.scope("assessment.upload")
    if not (full or summ or up):
        raise forbidden()
    stmt = select(Assessment, Employee).join(Employee, Employee.id == Assessment.employee_id)
    if employee_id:
        stmt = stmt.where(Assessment.employee_id == employee_id)
    if extract_status:
        stmt = stmt.where(Assessment.extract_status == extract_status)
    out = []
    for a, e in db.execute(stmt.order_by(Assessment.assessment_date.desc()).limit(500)).unique().all():
        if full and full.allows(e.entity_id, e.id):
            d = assessment_out(a, True)
        elif summ and summ.allows(e.entity_id, e.id):
            d = assessment_out(a, False)
        elif up and up.allows(e.entity_id, e.id) and a.created_by_id == p.id:
            # Assessment Partner: own uploads for assigned people, metadata only (no other succession data)
            d = {"id": a.id, "assessment_type": a.assessment_type, "provider": a.provider,
                 "assessment_date": iso(a.assessment_date), "extract_status": a.extract_status}
        else:
            continue
        out.append(d | {"employee": {"id": e.id, "full_name": e.full_name, "job_title": e.job_title, "entity": e.entity.name}})
    return out


@router.get("/assigned")
def assigned_people(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    """People the caller may upload reports for (Assessment Partner: assigned only)."""
    s = p.require("assessment.upload")
    rows = db.execute(select(Employee).where(Employee.is_active, s.filter(Employee.entity_id, Employee.id))
                      .order_by(Employee.full_name).limit(300)).unique().scalars().all()
    return [{"id": e.id, "full_name": e.full_name, "job_title": e.job_title, "entity": e.entity.name} for e in rows]


@router.post("", status_code=201)
async def upload(request: Request, employee_id: int = Form(...), assessment_type: str = Form(..., pattern="^(COMPETENCY|PSYCHOMETRIC|LEADERSHIP_360)$"),
                 provider: str = Form(..., min_length=2, max_length=120), assessment_date: date = Form(...),
                 file: UploadFile = File(...), p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    e = get_or_404(db, Employee, employee_id, "Employee")
    if not employee_allowed(p, "assessment.upload", e):
        raise forbidden("You can only upload reports for people assigned to you")
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise bad_request("File too large")
    if not (file.filename or "").lower().endswith(".pdf") or not data.startswith(PDF_MAGIC):
        raise bad_request("Only PDF reports are accepted")
    if assessment_date > date.today():
        raise bad_request("Assessment date cannot be in the future")
    key, sha = get_storage().put(data, ".pdf")
    f = StoredFile(storage_key=key, original_name=(file.filename or "report.pdf")[:255], content_type="application/pdf",
                   size_bytes=len(data), sha256=sha, created_by_id=p.id)
    db.add(f)
    db.flush()
    a = Assessment(employee_id=e.id, assessment_type=assessment_type, provider=provider, assessment_date=assessment_date,
                   file_id=f.id, extract_status="NONE", created_by_id=p.id)
    db.add(a)
    db.flush()
    audit(db, user=p, action="CREATE", entity_type="assessment", entity_id=a.id, request=request,
          summary=f"Uploaded {assessment_type.lower()} report for {e.employee_no}", details={"sha256": sha})
    db.commit()
    return {"id": a.id, "extract_status": a.extract_status}


@router.post("/{assessment_id}/ai/extract")
def ai_extract(assessment_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    a = get_or_404(db, Assessment, assessment_id, "Assessment")
    e = db.get(Employee, a.employee_id)
    if not employee_allowed(p, "assessment.view", e):
        raise forbidden()
    s = ai.assessment_extract(db, p, a)
    if a.extract_status == "NONE":
        a.extract_status = "PENDING_REVIEW"
        db.commit()
    return suggestion_out(s)


@router.get("/{assessment_id}/file")
def download(assessment_id: int, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    a = get_or_404(db, Assessment, assessment_id, "Assessment")
    e = db.get(Employee, a.employee_id)
    if not employee_allowed(p, "assessment.view", e) or not a.file_id:
        raise forbidden()
    f = db.get(StoredFile, a.file_id)
    data = get_storage().get(f.storage_key)
    audit(db, user=p, action="VIEW", entity_type="assessment_file", entity_id=a.id, request=request,
          summary=f"Downloaded assessment report for {e.employee_no}", commit=True)
    return StreamingResponse(io.BytesIO(data), media_type="application/pdf",
                             headers={"Content-Disposition": f'inline; filename="{f.original_name}"'})
