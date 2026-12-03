"""Capabilities 2 & 6 — successor slates, readiness + evidence, charts, risk (PDF p7, p14)."""
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import features as ai
from app.ai.service import suggestion_out
from app.audit.service import audit, audit_view
from app.auth.deps import get_principal
from app.core.db import get_db
from app.core.errors import bad_request, conflict, forbidden, not_found
from app.models import (
    EVIDENCE_TYPES, READINESS, ApprovalRecord, CriticalRole, Employee, ReadinessEvidence, SlateEntry, SuccessionSlate, User,
)
from app.policy.principal import Principal
from app.services.common import get_or_404, iso
from app.services.risk import compute_role_risk, successor_slate_counts
from app.services.scoping import any_role_perm, employee_allowed, require_role, role_allowed
from app.services.settings_service import get_setting

router = APIRouter(prefix="/api/succession", tags=["succession"])


def _slate(db: Session, role: CriticalRole, p: Principal) -> SuccessionSlate:
    s = db.execute(select(SuccessionSlate).where(SuccessionSlate.critical_role_id == role.id)).scalar_one_or_none()
    if s is None:
        if role.status != "APPROVED":
            raise conflict("Successors can only be named for approved critical roles")
        s = SuccessionSlate(critical_role_id=role.id, status="DRAFT", created_by_id=p.id)
        db.add(s)
        db.flush()
    return s


def entry_out(se: SlateEntry, p: Principal, counts: dict[int, int]) -> dict:
    e = se.employee
    return {"id": se.id, "employee": {"id": e.id, "full_name": e.full_name, "job_title": e.job_title, "entity": e.entity.name,
                                      "level": e.level.code, "retention_risk": e.retention_risk,
                                      "can_view_card": employee_allowed(p, "card.view", e)},
            "readiness": se.readiness, "is_emergency_backup": se.is_emergency_backup, "rank": se.rank, "rationale": se.rationale,
            "status": se.status, "other_slates": max(0, counts.get(e.id, 0) - 1), "updated_at": iso(se.updated_at),
            "evidence": [{"id": x.id, "type": x.evidence_type, "ref_id": x.ref_id, "description": x.description} for x in se.evidence]}


@router.get("/roles/{role_id}")
def slate_view(role_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    role = get_or_404(db, CriticalRole, role_id, "Critical role")
    require_role(p, "slate.view", role)
    s = db.execute(select(SuccessionSlate).where(SuccessionSlate.critical_role_id == role.id)).scalar_one_or_none()
    counts = successor_slate_counts(db)
    risk = compute_role_risk(db, role, counts)
    hist = []
    if s:
        hist = [{"action": a.action, "from": a.from_status, "to": a.to_status, "comment": a.comment, "by": n, "at": iso(a.created_at)}
                for a, n in db.execute(select(ApprovalRecord, User.full_name).join(User, User.id == ApprovalRecord.user_id).where(
                    ApprovalRecord.subject_type == "succession_slate", ApprovalRecord.subject_id == s.id).order_by(ApprovalRecord.id)).all()]
    edit = any_role_perm(p, role, "slate.edit", "slate.propose")
    audit_view(db, p, "succession_slate", role.id, f"Viewed successor slate for {role.code}")
    return {
        "role": {"id": role.id, "code": role.code, "title": role.title, "status": role.status, "entity": role.entity.name,
                 "level": role.level.code, "risk_level": role.risk_level,
                 "incumbent": {"id": role.incumbent.id, "full_name": role.incumbent.full_name} if role.incumbent else None},
        "slate": {"id": s.id, "status": s.status, "review_comment": s.review_comment, "approved_at": iso(s.approved_at)} if s else None,
        "entries": [entry_out(se, p, counts) for se in (s.entries if s else []) if se.status != "REMOVED"],
        "risk": {"level": risk.level, "points": risk.points, "drivers": risk.drivers, "flags": risk.flags, "stats": risk.stats},
        "history": hist,
        "can": {"edit": edit == "slate.edit", "propose": bool(edit), "approve": role_allowed(p, "slate.approve", role),
                "submit": bool(edit) and (not s or s.status in ("DRAFT", "RETURNED", "APPROVED")),
                "review": edit == "slate.edit" and bool(s) and s.status == "SUBMITTED"},
    }


class EvidenceIn(BaseModel):
    evidence_type: str
    description: str = Field(min_length=3, max_length=1000)
    ref_id: int | None = None


class EntryIn(BaseModel):
    employee_id: int
    readiness: str
    is_emergency_backup: bool = False
    rationale: str | None = Field(default=None, max_length=2000)
    evidence: list[EvidenceIn] = Field(default_factory=list, max_length=10)


def _check_evidence(db: Session, items: list[EvidenceIn]) -> None:
    rules = get_setting(db, "evidence_rules")
    if len(items) < int(rules["min_items"]):
        raise bad_request("Readiness must be backed by evidence (evidence over nomination) — add at least one evidence item")
    for x in items:
        if x.evidence_type not in EVIDENCE_TYPES:
            raise bad_request(f"Unknown evidence type {x.evidence_type}")


def _clear_backup(slate: SuccessionSlate, keep_id: int | None) -> None:
    for e in slate.entries:
        if e.id != keep_id and e.is_emergency_backup:
            e.is_emergency_backup = False


@router.post("/roles/{role_id}/entries", status_code=201)
def nominate(role_id: int, body: EntryIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    role = get_or_404(db, CriticalRole, role_id, "Critical role")
    perm = any_role_perm(p, role, "slate.edit", "slate.propose")
    if not perm:
        raise forbidden()
    if body.readiness not in READINESS:
        raise bad_request("Unknown readiness band")
    cand = get_or_404(db, Employee, body.employee_id, "Employee")
    if cand.id == role.incumbent_employee_id:
        raise bad_request("The current role holder cannot be their own successor")
    _check_evidence(db, body.evidence)
    slate = _slate(db, role, p)
    existing = db.execute(select(SlateEntry).where(SlateEntry.slate_id == slate.id, SlateEntry.employee_id == cand.id)).scalar_one_or_none()
    if existing and existing.status != "REMOVED":
        raise conflict("This person is already on the slate")
    status = "ACTIVE" if perm == "slate.edit" else "PROPOSED"  # Line Manager nominations are proposals (PDF p4)
    if existing:
        se = existing
        se.status, se.readiness, se.rationale, se.nominated_by_id = status, body.readiness, body.rationale, p.id
        se.evidence = []
    else:
        se = SlateEntry(slate_id=slate.id, employee_id=cand.id, readiness=body.readiness, rationale=body.rationale,
                        rank=len([x for x in slate.entries if x.status != "REMOVED"]) + 1, status=status,
                        nominated_by_id=p.id, created_by_id=p.id)
        db.add(se)
        db.flush()
    if body.is_emergency_backup:
        _clear_backup(slate, se.id)
        db.flush()
    se.is_emergency_backup = body.is_emergency_backup
    for x in body.evidence:
        db.add(ReadinessEvidence(slate_entry_id=se.id, evidence_type=x.evidence_type, ref_id=x.ref_id, description=x.description, created_by_id=p.id))
    if slate.status == "APPROVED":
        slate.status = "DRAFT"  # changes re-open the approved slate
    audit(db, user=p, action="CREATE", entity_type="slate_entry", entity_id=se.id, request=request,
          summary=f"Nominated {cand.employee_no} for {role.code} as {body.readiness}" + (" (emergency backup)" if body.is_emergency_backup else ""),
          details={"status": status, "evidence": len(body.evidence)})
    db.commit()
    return {"id": se.id, "status": se.status}


class EntryUpdate(BaseModel):
    readiness: str | None = None
    is_emergency_backup: bool | None = None
    rationale: str | None = Field(default=None, max_length=2000)
    rank: int | None = Field(default=None, ge=1, le=20)
    status: str | None = Field(default=None, pattern="^(ACTIVE|REMOVED)$")
    change_reason: str | None = Field(default=None, max_length=1000)


def _entry_role(db: Session, entry_id: int) -> tuple[SlateEntry, SuccessionSlate, CriticalRole]:
    se = get_or_404(db, SlateEntry, entry_id, "Slate entry")
    sl = db.get(SuccessionSlate, se.slate_id)
    return se, sl, db.get(CriticalRole, sl.critical_role_id)


@router.put("/entries/{entry_id}")
def update_entry(entry_id: int, body: EntryUpdate, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    se, slate, role = _entry_role(db, entry_id)
    perm = any_role_perm(p, role, "slate.edit", "slate.propose")
    if not perm:
        raise forbidden()
    if perm == "slate.propose" and (se.status != "PROPOSED" or se.nominated_by_id != p.id):
        raise forbidden("Line managers can only change their own pending nominations")
    if perm == "slate.propose" and body.status == "ACTIVE":
        raise forbidden("Only HR can accept a nomination onto the slate")
    before = {"readiness": se.readiness, "backup": se.is_emergency_backup, "status": se.status, "rank": se.rank}
    if body.readiness is not None:
        if body.readiness not in READINESS:
            raise bad_request("Unknown readiness band")
        if body.readiness != se.readiness and not (body.change_reason and body.change_reason.strip()):
            raise bad_request("Please give a reason for changing the readiness rating")
        se.readiness = body.readiness
    if body.is_emergency_backup is not None:
        if body.is_emergency_backup:
            _clear_backup(slate, se.id)
            db.flush()
        se.is_emergency_backup = body.is_emergency_backup
    if body.rationale is not None:
        se.rationale = body.rationale
    if body.rank is not None:
        se.rank = body.rank
    if body.status is not None:
        se.status = body.status
        if body.status == "REMOVED":
            se.is_emergency_backup = False
    se.updated_by_id = p.id
    if slate.status == "APPROVED":
        slate.status = "DRAFT"
    after = {"readiness": se.readiness, "backup": se.is_emergency_backup, "status": se.status, "rank": se.rank}
    audit(db, user=p, action="UPDATE", entity_type="slate_entry", entity_id=se.id, request=request,
          summary=f"Updated successor entry on {role.code}", details={"before": before, "after": after, "reason": body.change_reason})
    db.commit()
    return {"id": se.id} | after


@router.post("/entries/{entry_id}/evidence", status_code=201)
def add_evidence(entry_id: int, body: EvidenceIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    se, _, role = _entry_role(db, entry_id)
    if not any_role_perm(p, role, "slate.edit", "slate.propose"):
        raise forbidden()
    if body.evidence_type not in EVIDENCE_TYPES:
        raise bad_request("Unknown evidence type")
    x = ReadinessEvidence(slate_entry_id=se.id, evidence_type=body.evidence_type, ref_id=body.ref_id, description=body.description, created_by_id=p.id)
    db.add(x)
    audit(db, user=p, action="CREATE", entity_type="readiness_evidence", entity_id=se.id, request=request,
          summary=f"Added {body.evidence_type.lower()} evidence on {role.code}")
    db.commit()
    return {"id": x.id}


@router.delete("/evidence/{evidence_id}")
def delete_evidence(evidence_id: int, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    x = get_or_404(db, ReadinessEvidence, evidence_id, "Evidence")
    se, _, role = _entry_role(db, x.slate_entry_id)
    if not role_allowed(p, "slate.edit", role):
        raise forbidden()
    if len(se.evidence) <= int(get_setting(db, "evidence_rules")["min_items"]):
        raise bad_request("A readiness rating must keep at least one evidence item")
    db.delete(x)
    audit(db, user=p, action="DELETE", entity_type="readiness_evidence", entity_id=se.id, request=request,
          summary=f"Removed evidence from successor entry on {role.code}")
    db.commit()
    return {"ok": True}


class CommentIn(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)


def _transition(db, p, role, slate, to, action, comment, request):
    frm = slate.status
    slate.status = to
    db.add(ApprovalRecord(subject_type="succession_slate", subject_id=slate.id, action=action, from_status=frm, to_status=to,
                          comment=comment, user_id=p.id))
    audit(db, user=p, action=action, entity_type="succession_slate", entity_id=role.id, request=request,
          summary=f"{action.title()} successor slate for {role.code}: {frm} -> {to}", details={"comment": comment} if comment else None)


@router.post("/roles/{role_id}/submit")
def submit_slate(role_id: int, body: CommentIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    role = get_or_404(db, CriticalRole, role_id, "Critical role")
    if not any_role_perm(p, role, "slate.edit", "slate.propose"):
        raise forbidden()
    slate = _slate(db, role, p)
    if slate.status not in ("DRAFT", "RETURNED", "APPROVED"):
        raise conflict(f"Slate is already {slate.status}")
    if not [e for e in slate.entries if e.status != "REMOVED"]:
        raise bad_request("Add at least one successor before submitting")
    _transition(db, p, role, slate, "SUBMITTED", "SUBMIT", body.comment, request)
    db.commit()
    return {"status": slate.status}


@router.post("/roles/{role_id}/review")
def review_slate(role_id: int, body: CommentIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    """HRBP reviews the successor slate (flow chart step) before final approval."""
    role = get_or_404(db, CriticalRole, role_id, "Critical role")
    require_role(p, "slate.edit", role)
    slate = _slate(db, role, p)
    if slate.status != "SUBMITTED":
        raise conflict("Only submitted slates can be reviewed")
    pending = [e for e in slate.entries if e.status == "PROPOSED"]
    if pending:
        raise conflict(f"{len(pending)} nomination(s) still pending — accept or remove them first")
    slate.reviewed_by_id, slate.reviewed_at, slate.review_comment = p.id, datetime.now(UTC), body.comment
    _transition(db, p, role, slate, "REVIEWED", "REVIEW", body.comment, request)
    db.commit()
    return {"status": slate.status}


@router.post("/roles/{role_id}/approve")
def approve_slate(role_id: int, body: CommentIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    role = get_or_404(db, CriticalRole, role_id, "Critical role")
    require_role(p, "slate.approve", role)
    slate = _slate(db, role, p)
    if slate.status not in ("SUBMITTED", "REVIEWED"):
        raise conflict("Only submitted or reviewed slates can be approved")
    if any(e.status == "PROPOSED" for e in slate.entries):
        raise conflict("Pending nominations must be accepted or removed before approval")
    slate.approved_by_id, slate.approved_at = p.id, datetime.now(UTC)
    _transition(db, p, role, slate, "APPROVED", "APPROVE", body.comment, request)
    db.commit()
    return {"status": slate.status}


@router.post("/roles/{role_id}/return")
def return_slate(role_id: int, body: CommentIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    role = get_or_404(db, CriticalRole, role_id, "Critical role")
    if not (role_allowed(p, "slate.approve", role) or role_allowed(p, "slate.edit", role)):
        raise forbidden()
    if not body.comment:
        raise bad_request("Please explain why the slate is returned")
    slate = _slate(db, role, p)
    if slate.status not in ("SUBMITTED", "REVIEWED"):
        raise conflict("Only submitted or reviewed slates can be returned")
    _transition(db, p, role, slate, "RETURNED", "RETURN", body.comment, request)
    db.commit()
    return {"status": slate.status}


# ---------------------------------------------------------------- AI
@router.post("/roles/{role_id}/ai/suggest-successors")
def ai_suggest(role_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    role = get_or_404(db, CriticalRole, role_id, "Critical role")
    if not any_role_perm(p, role, "slate.edit", "slate.propose"):
        raise forbidden()
    return suggestion_out(ai.successor_suggest(db, p, role))


@router.post("/entries/{entry_id}/ai/evidence-check")
def ai_evidence(entry_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    se, _, role = _entry_role(db, entry_id)
    if not (any_role_perm(p, role, "slate.edit", "slate.propose", "slate.approve")):
        raise forbidden()
    return suggestion_out(ai.evidence_check(db, p, se))


@router.post("/roles/{role_id}/ai/risk-explain")
def ai_risk_explain(role_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    role = get_or_404(db, CriticalRole, role_id, "Critical role")
    require_role(p, "chart.view", role)
    return suggestion_out(ai.risk_explain(db, p, role))


# ---------------------------------------------------------------- charts & risk overview
@router.get("/overview")
def overview(p: Principal = Depends(get_principal), db: Session = Depends(get_db), entity_id: int | None = None,
             function_id: int | None = None, level_id: int | None = None):
    s = p.require("chart.view")
    stmt = select(CriticalRole).where(CriticalRole.status == "APPROVED", s.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id))
    for col, val in ((CriticalRole.entity_id, entity_id), (CriticalRole.function_id, function_id), (CriticalRole.level_id, level_id)):
        if val:
            stmt = stmt.where(col == val)
    roles = db.execute(stmt.order_by(CriticalRole.code)).unique().scalars().all()
    counts = successor_slate_counts(db)
    out = []
    for r in roles:
        rk = compute_role_risk(db, r, counts)
        sl = db.execute(select(SuccessionSlate).where(SuccessionSlate.critical_role_id == r.id)).scalar_one_or_none()
        entries = [se for se in (sl.entries if sl else []) if se.status != "REMOVED"]
        out.append({"id": r.id, "code": r.code, "title": r.title, "entity": {"id": r.entity_id, "name": r.entity.name},
                    "function": r.function.name, "level": r.level.code, "risk_level": r.risk_level, "computed_risk": rk.level,
                    "flags": rk.flags, "stats": rk.stats, "slate_status": sl.status if sl else None,
                    "incumbent": {"id": r.incumbent.id, "full_name": r.incumbent.full_name, "retention_risk": r.incumbent.retention_risk} if r.incumbent else None,
                    "successors": [{"id": se.employee_id, "full_name": se.employee.full_name, "readiness": se.readiness,
                                    "is_emergency_backup": se.is_emergency_backup, "status": se.status,
                                    "other_slates": max(0, counts.get(se.employee_id, 0) - 1)} for se in entries]})
    return out
