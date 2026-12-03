"""Capability 1 — Critical role identification (PDF p7, p14): register, 4-criteria scoring,
propose -> review -> approve workflow (with 'No – revise' loop), AI risk score."""
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.ai import features as ai
from app.ai.service import suggestion_out
from app.audit.service import audit, audit_view, diff
from app.auth.deps import get_principal
from app.core.db import get_db
from app.core.errors import bad_request, conflict, forbidden
from app.models import ApprovalRecord, CriticalRole, Employee, Entity, Function, JobLevel, SuccessionSlate, User
from app.policy.principal import Principal
from app.services.common import get_or_404, iso
from app.services.risk import compute_role_risk, criticality, successor_slate_counts
from app.services.scoping import any_role_perm, require_role, role_allowed

router = APIRouter(prefix="/api/roles", tags=["critical roles"])


def role_out(r: CriticalRole, risk=None) -> dict:
    d = {"id": r.id, "code": r.code, "title": r.title, "status": r.status,
         "entity": {"id": r.entity_id, "name": r.entity.name}, "function": {"id": r.function_id, "name": r.function.name},
         "level": {"id": r.level_id, "code": r.level.code, "name": r.level.name},
         "incumbent": {"id": r.incumbent.id, "full_name": r.incumbent.full_name, "job_title": r.incumbent.job_title} if r.incumbent else None,
         "description": r.description, "requirements": r.requirements, "required_skills": r.required_skills,
         "scores": {"strategic_importance": r.strategic_importance, "business_impact": r.business_impact,
                    "vacancy_risk": r.vacancy_risk, "continuity_need": r.continuity_need},
         "criticality_score": float(r.criticality_score), "risk_level": r.risk_level, "risk_confirmed_at": iso(r.risk_confirmed_at),
         "approved_at": iso(r.approved_at), "updated_at": iso(r.updated_at)}
    if risk is not None:
        d["computed_risk"] = {"level": risk.level, "points": risk.points, "drivers": risk.drivers, "flags": risk.flags, "stats": risk.stats}
    return d


class RoleIn(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    entity_id: int
    function_id: int
    level_id: int
    incumbent_employee_id: int | None = None
    description: str | None = Field(default=None, max_length=4000)
    requirements: str | None = Field(default=None, max_length=4000)
    required_skills: list[dict] = Field(default_factory=list, max_length=15)
    strategic_importance: int = Field(ge=1, le=5)
    business_impact: int = Field(ge=1, le=5)
    vacancy_risk: int = Field(ge=1, le=5)
    continuity_need: int = Field(ge=1, le=5)


def _validate(db: Session, body: RoleIn) -> None:
    for model, val, name in ((Entity, body.entity_id, "entity"), (Function, body.function_id, "function"), (JobLevel, body.level_id, "level")):
        if db.get(model, val) is None:
            raise bad_request(f"Unknown {name}")
    if body.incumbent_employee_id and db.get(Employee, body.incumbent_employee_id) is None:
        raise bad_request("Unknown incumbent")
    for s in body.required_skills:
        if not isinstance(s.get("skill"), str) or not s["skill"].strip() or not isinstance(s.get("level"), int) or not 1 <= s["level"] <= 5:
            raise bad_request("Each required skill needs a name and a level 1-5")


def _record(db, p, r: CriticalRole, action, frm, to, comment=None, request=None):
    db.add(ApprovalRecord(subject_type="critical_role", subject_id=r.id, action=action, from_status=frm, to_status=to,
                          comment=comment, user_id=p.id))
    audit(db, user=p, action=action, entity_type="critical_role", entity_id=r.id, request=request,
          summary=f"{action.title()} critical role {r.code}: {frm} -> {to}", details={"comment": comment} if comment else None)


@router.get("")
def list_roles(p: Principal = Depends(get_principal), db: Session = Depends(get_db),
               status: str | None = None, entity_id: int | None = None, function_id: int | None = None,
               level_id: int | None = None, risk: str | None = None, q: str | None = Query(None, max_length=100)):
    s = p.require("role.view")
    stmt = select(CriticalRole).where(s.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id))
    if status:
        stmt = stmt.where(CriticalRole.status == status)
    else:
        stmt = stmt.where(CriticalRole.status != "RETIRED")
    for col, val in ((CriticalRole.entity_id, entity_id), (CriticalRole.function_id, function_id), (CriticalRole.level_id, level_id)):
        if val:
            stmt = stmt.where(col == val)
    if q:
        stmt = stmt.where(or_(CriticalRole.title.ilike(f"%{q}%"), CriticalRole.code.ilike(f"%{q}%")))
    roles = db.execute(stmt.order_by(CriticalRole.code)).unique().scalars().all()
    counts = successor_slate_counts(db)
    out = []
    for r in roles:
        rk = compute_role_risk(db, r, counts)
        if risk and (r.risk_level or rk.level) != risk:
            continue
        out.append(role_out(r, rk) | {"can": {"approve": r.status == "PROPOSED" and role_allowed(p, "role.approve", r)}})
    return out


@router.post("", status_code=201)
def create_role(body: RoleIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    s = p.scope_any("role.edit", "role.propose")
    if s is None or not s.allows(body.entity_id, body.incumbent_employee_id):
        raise forbidden("You can only propose critical roles for your own entity")
    _validate(db, body)
    n = db.scalar(select(func.count()).select_from(CriticalRole)) + 1
    code = f"CR-{n:03d}"
    while db.scalar(select(CriticalRole.id).where(CriticalRole.code == code)):
        n += 1
        code = f"CR-{n:03d}"
    r = CriticalRole(code=code, **body.model_dump(), criticality_score=0, status="DRAFT", proposed_by_id=p.id, created_by_id=p.id)
    r.criticality_score = criticality(r)
    db.add(r)
    db.flush()
    _record(db, p, r, "CREATE", None, "DRAFT", request=request)
    db.commit()
    db.refresh(r)
    return role_out(r)


@router.get("/{role_id}")
def get_role(role_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r = get_or_404(db, CriticalRole, role_id, "Critical role")
    require_role(p, "role.view", r)
    risk = compute_role_risk(db, r)
    hist = db.execute(select(ApprovalRecord, User.full_name).join(User, User.id == ApprovalRecord.user_id)
                      .where(ApprovalRecord.subject_type == "critical_role", ApprovalRecord.subject_id == r.id)
                      .order_by(ApprovalRecord.id)).all()
    edit_perm = any_role_perm(p, r, "role.edit", "role.propose")
    audit_view(db, p, "critical_role", r.id, f"Viewed critical role {r.code}")
    return role_out(r, risk) | {
        "history": [{"action": a.action, "from": a.from_status, "to": a.to_status, "comment": a.comment, "by": name,
                     "at": iso(a.created_at)} for a, name in hist],
        "can": {
            "edit": bool(edit_perm) and (r.status in ("DRAFT", "RETURNED") or (edit_perm == "role.edit" and r.status != "RETIRED")),
            "submit": bool(edit_perm) and r.status in ("DRAFT", "RETURNED"),
            "approve": r.status == "PROPOSED" and role_allowed(p, "role.approve", r),
            "confirm_risk": role_allowed(p, "role.approve", r),
            "retire": role_allowed(p, "role.edit", r) and r.status == "APPROVED",
            "ai_risk": bool(edit_perm) or role_allowed(p, "role.approve", r),
            "view_succession": role_allowed(p, "slate.view", r),
        },
    }


@router.put("/{role_id}")
def update_role(role_id: int, body: RoleIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r = get_or_404(db, CriticalRole, role_id, "Critical role")
    perm = any_role_perm(p, r, "role.edit", "role.propose")
    if not perm:
        raise forbidden()
    if perm == "role.propose" and r.status not in ("DRAFT", "RETURNED"):
        raise conflict("Only draft or returned roles can be edited by the proposer")
    if r.status == "RETIRED":
        raise conflict("Retired roles cannot be edited")
    if not p.scope(perm).allows(body.entity_id, body.incumbent_employee_id):
        raise forbidden("Target entity outside your scope")
    _validate(db, body)
    before = role_out(r)
    for k, v in body.model_dump().items():
        setattr(r, k, v)
    r.criticality_score = criticality(r)
    r.updated_by_id = p.id
    db.flush()
    db.refresh(r)
    after = role_out(r)
    audit(db, user=p, action="UPDATE", entity_type="critical_role", entity_id=r.id, request=request,
          summary=f"Updated critical role {r.code}", details=diff(before, after))
    db.commit()
    return after


@router.post("/{role_id}/submit")
def submit(role_id: int, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r = get_or_404(db, CriticalRole, role_id, "Critical role")
    if not any_role_perm(p, r, "role.edit", "role.propose"):
        raise forbidden()
    if r.status not in ("DRAFT", "RETURNED"):
        raise conflict(f"Cannot submit a role in status {r.status}")
    frm, r.status = r.status, "PROPOSED"
    _record(db, p, r, "SUBMIT", frm, "PROPOSED", request=request)
    db.commit()
    return {"id": r.id, "status": r.status}


class CommentIn(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)


@router.post("/{role_id}/approve")
def approve(role_id: int, body: CommentIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r = get_or_404(db, CriticalRole, role_id, "Critical role")
    require_role(p, "role.approve", r)
    if r.status != "PROPOSED":
        raise conflict(f"Cannot approve a role in status {r.status}")
    r.status, r.approved_by_id, r.approved_at = "APPROVED", p.id, datetime.now(UTC)
    if not db.execute(select(SuccessionSlate).where(SuccessionSlate.critical_role_id == r.id)).scalar_one_or_none():
        db.add(SuccessionSlate(critical_role_id=r.id, status="DRAFT", created_by_id=p.id))
    _record(db, p, r, "APPROVE", "PROPOSED", "APPROVED", body.comment, request)
    db.commit()
    return {"id": r.id, "status": r.status}


@router.post("/{role_id}/return")
def return_role(role_id: int, body: CommentIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r = get_or_404(db, CriticalRole, role_id, "Critical role")
    require_role(p, "role.approve", r)
    if r.status != "PROPOSED":
        raise conflict(f"Cannot return a role in status {r.status}")
    if not body.comment or not body.comment.strip():
        raise bad_request("Please explain what needs to be revised")
    r.status = "RETURNED"
    _record(db, p, r, "RETURN", "PROPOSED", "RETURNED", body.comment, request)
    db.commit()
    return {"id": r.id, "status": r.status}


@router.post("/{role_id}/retire")
def retire(role_id: int, body: CommentIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r = get_or_404(db, CriticalRole, role_id, "Critical role")
    require_role(p, "role.edit", r)
    frm, r.status = r.status, "RETIRED"
    _record(db, p, r, "RETIRE", frm, "RETIRED", body.comment, request)
    db.commit()
    return {"id": r.id, "status": r.status}


class RiskIn(BaseModel):
    risk_level: str = Field(pattern="^(LOW|MEDIUM|HIGH)$")
    comment: str = Field(min_length=3, max_length=2000)


@router.put("/{role_id}/risk-level")
def set_risk_level(role_id: int, body: RiskIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    """Human override/confirmation of the risk level without using the AI suggestion."""
    r = get_or_404(db, CriticalRole, role_id, "Critical role")
    require_role(p, "role.approve", r)
    before = r.risk_level
    r.risk_level, r.risk_confirmed_by_id, r.risk_confirmed_at = body.risk_level, p.id, datetime.now(UTC)
    audit(db, user=p, action="UPDATE", entity_type="critical_role", entity_id=r.id, request=request,
          summary=f"Risk level for {r.code}: {before} -> {body.risk_level}", details={"comment": body.comment})
    db.commit()
    return {"id": r.id, "risk_level": r.risk_level}


@router.post("/{role_id}/ai/risk")
def ai_risk(role_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r = get_or_404(db, CriticalRole, role_id, "Critical role")
    if not (any_role_perm(p, r, "role.edit", "role.propose") or role_allowed(p, "role.approve", r)):
        raise forbidden()
    return suggestion_out(ai.role_risk(db, p, r))
