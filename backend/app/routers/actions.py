"""Capabilities 8 & 9 — 3Bs decisions and 70-20-10 IDPs (PDF p7, p15)."""
from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import features as ai
from app.ai.service import suggestion_out
from app.audit.service import audit, audit_view
from app.auth.deps import get_principal
from app.core.db import get_db
from app.core.errors import bad_request, conflict, forbidden
from app.models import (
    ACTIVITY_STATUS, IDP, IDP_CATEGORY, Action3B, ApprovalRecord, CriticalRole, Employee, IDPActivity, User,
)
from app.policy.principal import Principal
from app.services.common import get_or_404, iso
from app.services.scoping import any_role_perm, employee_allowed, require_role, role_allowed
from app.services.settings_service import get_setting

router = APIRouter(prefix="/api", tags=["actions"])


# ======================================================================== 3Bs
def a3_out(a: Action3B, r: CriticalRole, owner: str | None, p: Principal) -> dict:
    open_ = a.status in ("PROPOSED", "APPROVED", "IN_PROGRESS")
    return {"id": a.id, "role": {"id": r.id, "code": r.code, "title": r.title, "entity": r.entity.name, "level": r.level.code},
            "decision_type": a.decision_type, "gap_description": a.gap_description, "rationale": a.rationale,
            "owner": {"id": a.owner_user_id, "full_name": owner}, "due_date": iso(a.due_date), "status": a.status,
            "overdue": open_ and a.due_date < date.today(), "requires_po_signoff": a.requires_po_signoff,
            "approved_at": iso(a.approved_at), "idp_id": a.idp_id, "slate_entry_id": a.slate_entry_id,
            "ai_suggestion_id": a.ai_suggestion_id,
            "can": {"approve": a.status == "PROPOSED" and _can_approve(p, a, r),
                    "edit": role_allowed(p, "b3.edit", r) or a.owner_user_id == p.id}}


def _can_approve(p: Principal, a: Action3B, r: CriticalRole) -> bool:
    if a.requires_po_signoff:
        return role_allowed(p, "b3.approve", r)  # Programme Owner signs off top roles (PDF p3)
    return role_allowed(p, "b3.approve", r) or role_allowed(p, "b3.edit", r)


@router.get("/actions")
def list_actions(p: Principal = Depends(get_principal), db: Session = Depends(get_db), status: str | None = None,
                 decision_type: str | None = None, overdue: bool = False, role_id: int | None = None):
    s = p.require("b3.view")
    stmt = (select(Action3B, CriticalRole, User.full_name).join(CriticalRole, CriticalRole.id == Action3B.critical_role_id)
            .join(User, User.id == Action3B.owner_user_id).where(s.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id)))
    if status:
        stmt = stmt.where(Action3B.status == status)
    if decision_type:
        stmt = stmt.where(Action3B.decision_type == decision_type)
    if role_id:
        stmt = stmt.where(Action3B.critical_role_id == role_id)
    if overdue:
        stmt = stmt.where(Action3B.status.in_(("PROPOSED", "APPROVED", "IN_PROGRESS")), Action3B.due_date < date.today())
    return [a3_out(a, r, n, p) for a, r, n in db.execute(stmt.order_by(Action3B.due_date)).unique().all()]


class A3In(BaseModel):
    critical_role_id: int
    decision_type: str = Field(pattern="^(BUILD|BUY|BORROW)$")
    gap_description: str = Field(min_length=3, max_length=2000)
    rationale: str = Field(min_length=3, max_length=4000)
    owner_user_id: int
    due_date: date
    slate_entry_id: int | None = None
    idp_id: int | None = None


@router.post("/actions", status_code=201)
def create_action(body: A3In, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r = get_or_404(db, CriticalRole, body.critical_role_id, "Critical role")
    if not any_role_perm(p, r, "b3.edit", "b3.propose"):
        raise forbidden()
    if db.get(User, body.owner_user_id) is None:
        raise bad_request("Unknown owner")
    if body.due_date < date.today():
        raise bad_request("Due date cannot be in the past")
    top = get_setting(db, "top_roles")
    a = Action3B(**body.model_dump(), status="PROPOSED", created_by_id=p.id,
                 requires_po_signoff=r.level.code in top["level_codes"] or (top["include_high_risk"] and r.risk_level == "HIGH"))
    db.add(a)
    db.flush()
    db.add(ApprovalRecord(subject_type="action_3b", subject_id=a.id, action="CREATE", to_status="PROPOSED", user_id=p.id))
    audit(db, user=p, action="CREATE", entity_type="action_3b", entity_id=a.id, request=request,
          summary=f"Proposed {a.decision_type} action for {r.code}")
    db.commit()
    return {"id": a.id, "requires_po_signoff": a.requires_po_signoff}


class A3Update(BaseModel):
    status: str | None = Field(default=None, pattern="^(IN_PROGRESS|DONE|CANCELLED)$")
    due_date: date | None = None
    rationale: str | None = Field(default=None, max_length=4000)
    owner_user_id: int | None = None
    idp_id: int | None = None
    comment: str | None = Field(default=None, max_length=2000)


@router.put("/actions/{action_id}")
def update_action(action_id: int, body: A3Update, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    a = get_or_404(db, Action3B, action_id, "Action")
    r = db.get(CriticalRole, a.critical_role_id)
    if not (role_allowed(p, "b3.edit", r) or (a.owner_user_id == p.id and role_allowed(p, "b3.view", r))):
        raise forbidden()
    if body.status:
        if a.status in ("DONE", "CANCELLED"):
            raise conflict("Action is closed")
        if body.status in ("IN_PROGRESS", "DONE") and a.status == "PROPOSED":
            raise conflict("Action must be approved before it starts")
        a.status = body.status
    if body.due_date:
        a.due_date = body.due_date
    if body.rationale:
        a.rationale = body.rationale
    if body.owner_user_id:
        if not role_allowed(p, "b3.edit", r):
            raise forbidden("Only the Talent Lead can reassign ownership")
        a.owner_user_id = body.owner_user_id
    if body.idp_id is not None:
        a.idp_id = body.idp_id or None
    a.updated_by_id = p.id
    audit(db, user=p, action="UPDATE", entity_type="action_3b", entity_id=a.id, request=request,
          summary=f"Updated 3Bs action #{a.id} ({a.status})", details=body.model_dump(mode="json", exclude_none=True))
    db.commit()
    return {"id": a.id, "status": a.status}


class Decision(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)


@router.post("/actions/{action_id}/approve")
def approve_action(action_id: int, body: Decision, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    a = get_or_404(db, Action3B, action_id, "Action")
    r = db.get(CriticalRole, a.critical_role_id)
    if a.status != "PROPOSED":
        raise conflict("Only proposed actions can be approved")
    if not _can_approve(p, a, r):
        raise forbidden("Programme Owner sign-off required for this role" if a.requires_po_signoff else "Not allowed")
    a.status, a.approved_by_id, a.approved_at = "APPROVED", p.id, datetime.now(UTC)
    db.add(ApprovalRecord(subject_type="action_3b", subject_id=a.id, action="APPROVE", from_status="PROPOSED", to_status="APPROVED",
                          comment=body.comment, user_id=p.id))
    audit(db, user=p, action="APPROVE", entity_type="action_3b", entity_id=a.id, request=request,
          summary=f"Approved {a.decision_type} action for {r.code}")
    db.commit()
    return {"id": a.id, "status": a.status}


@router.post("/actions/{action_id}/return")
def return_action(action_id: int, body: Decision, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    a = get_or_404(db, Action3B, action_id, "Action")
    r = db.get(CriticalRole, a.critical_role_id)
    if a.status != "PROPOSED" or not _can_approve(p, a, r):
        raise forbidden()
    if not body.comment:
        raise bad_request("Please give a reason")
    a.status = "RETURNED"
    db.add(ApprovalRecord(subject_type="action_3b", subject_id=a.id, action="RETURN", from_status="PROPOSED", to_status="RETURNED",
                          comment=body.comment, user_id=p.id))
    audit(db, user=p, action="RETURN", entity_type="action_3b", entity_id=a.id, request=request, summary=f"Returned action #{a.id}")
    db.commit()
    return {"id": a.id, "status": a.status}


@router.post("/roles/{role_id}/ai/advise-3b")
def ai_advise(role_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r = get_or_404(db, CriticalRole, role_id, "Critical role")
    if not any_role_perm(p, r, "b3.edit", "b3.propose", "b3.approve"):
        raise forbidden()
    return suggestion_out(ai.advise_3b(db, p, r))


@router.get("/users/lookup")
def user_lookup(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    """Minimal user list for owner pickers (names only)."""
    if not p.has_any("b3.edit", "b3.propose", "idp.edit", "review.manage"):
        raise forbidden()
    return [{"id": u.id, "full_name": u.full_name} for u in db.execute(select(User).where(User.is_active).order_by(User.full_name)).scalars()]


# ======================================================================== IDPs
def idp_out(i: IDP) -> dict:
    acts = i.activities
    mix = {c: sum(1 for a in acts if a.category == c) for c in IDP_CATEGORY}
    return {"id": i.id, "employee": {"id": i.employee.id, "full_name": i.employee.full_name, "job_title": i.employee.job_title,
                                     "entity": i.employee.entity.name},
            "target_role_id": i.target_role_id, "title": i.title, "objective": i.objective, "gaps": i.gaps, "status": i.status,
            "manager_agreed": i.manager_agreed, "employee_agreed": i.employee_agreed, "start_date": iso(i.start_date),
            "target_date": iso(i.target_date), "owner_user_id": i.owner_user_id, "ai_suggestion_id": i.ai_suggestion_id,
            "progress": round(sum(a.progress_pct for a in acts) / len(acts)) if acts else 0, "mix": mix,
            "overdue_activities": sum(1 for a in acts if a.status not in ("DONE", "CANCELLED") and a.target_date < date.today()),
            "activities": [{"id": a.id, "category": a.category, "activity_type": a.activity_type, "title": a.title,
                            "description": a.description, "gap_ref": a.gap_ref, "owner_name": a.owner_name, "milestone": a.milestone,
                            "target_date": iso(a.target_date), "status": a.status, "progress_pct": a.progress_pct,
                            "progress_note": a.progress_note,
                            "overdue": a.status not in ("DONE", "CANCELLED") and a.target_date < date.today()} for a in acts]}


def _idp_access(p: Principal, db: Session, i: IDP) -> tuple[bool, bool, bool]:
    """(view, edit, own)"""
    e = i.employee
    own = p.employee_id == e.id and p.has("idp.own")
    edit = employee_allowed(p, "idp.edit", e)
    view = own or edit or employee_allowed(p, "idp.view", e)
    return view, edit, own


@router.get("/idps")
def list_idps(p: Principal = Depends(get_principal), db: Session = Depends(get_db), employee_id: int | None = None, status: str | None = None):
    s = p.scope_any("idp.view", "idp.edit")
    if s is None:
        raise forbidden()
    stmt = select(IDP).join(Employee, Employee.id == IDP.employee_id).where(s.filter(Employee.entity_id, Employee.id))
    if employee_id:
        stmt = stmt.where(IDP.employee_id == employee_id)
    if status:
        stmt = stmt.where(IDP.status == status)
    return [idp_out(i) for i in db.execute(stmt.order_by(IDP.id.desc())).unique().scalars()]


@router.get("/idps/{idp_id}")
def get_idp(idp_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    i = get_or_404(db, IDP, idp_id, "IDP")
    view, edit, own = _idp_access(p, db, i)
    if not view:
        raise forbidden()
    audit_view(db, p, "idp", i.id, f"Viewed IDP #{i.id}")
    return idp_out(i) | {"can": {"edit": edit, "own": own, "agree_manager": edit and not i.manager_agreed,
                                 "agree_employee": own and not i.employee_agreed}}


@router.get("/me/idp")
def my_idps(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    if not p.has("idp.own") or not p.employee_id:
        raise forbidden()
    rows = db.execute(select(IDP).where(IDP.employee_id == p.employee_id, IDP.status != "CANCELLED")).scalars().all()
    return [idp_out(i) | {"can": {"own": True, "agree_employee": not i.employee_agreed, "edit": False}} for i in rows]


class ActivityIn(BaseModel):
    category: str
    activity_type: str = Field(min_length=2, max_length=30)
    title: str = Field(min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    gap_ref: str | None = Field(default=None, max_length=80)
    owner_name: str | None = Field(default=None, max_length=120)
    milestone: str | None = Field(default=None, max_length=200)
    target_date: date


class IDPIn(BaseModel):
    employee_id: int
    target_role_id: int | None = None
    title: str = Field(min_length=3, max_length=160)
    objective: str | None = Field(default=None, max_length=4000)
    gaps: list[dict] = Field(default_factory=list, max_length=20)
    start_date: date
    target_date: date
    activities: list[ActivityIn] = Field(default_factory=list, max_length=30)


@router.post("/idps", status_code=201)
def create_idp(body: IDPIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    e = get_or_404(db, Employee, body.employee_id, "Employee")
    if not employee_allowed(p, "idp.edit", e):
        raise forbidden()
    if body.target_date <= body.start_date:
        raise bad_request("Target date must be after start date")
    i = IDP(**body.model_dump(exclude={"activities"}), status="DRAFT", owner_user_id=p.id, created_by_id=p.id)
    db.add(i)
    db.flush()
    for a in body.activities:
        if a.category not in IDP_CATEGORY:
            raise bad_request("Category must be EXPERIENCE, EXPOSURE or EDUCATION")
        db.add(IDPActivity(idp_id=i.id, **a.model_dump(), created_by_id=p.id))
    audit(db, user=p, action="CREATE", entity_type="idp", entity_id=i.id, request=request, summary=f"Created IDP for {e.employee_no}")
    db.commit()
    return {"id": i.id}


class IDPUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    objective: str | None = Field(default=None, max_length=4000)
    target_date: date | None = None
    status: str | None = Field(default=None, pattern="^(ACTIVE|COMPLETED|CANCELLED)$")


@router.put("/idps/{idp_id}")
def update_idp(idp_id: int, body: IDPUpdate, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    i = get_or_404(db, IDP, idp_id, "IDP")
    _, edit, _ = _idp_access(p, db, i)
    if not edit:
        raise forbidden()
    if body.status == "ACTIVE" and not (i.manager_agreed and i.employee_agreed):
        raise conflict("Manager and employee must both agree the plan before it starts")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(i, k, v)
    i.updated_by_id = p.id
    audit(db, user=p, action="UPDATE", entity_type="idp", entity_id=i.id, request=request, summary=f"Updated IDP #{i.id}",
          details=body.model_dump(mode="json", exclude_none=True))
    db.commit()
    return idp_out(i)


@router.post("/idps/{idp_id}/agree")
def agree(idp_id: int, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    """Manager and employee agree the plan (PDF p9 human check for the IDP drafter)."""
    i = get_or_404(db, IDP, idp_id, "IDP")
    _, edit, own = _idp_access(p, db, i)
    if own:
        i.employee_agreed = True
        who = "employee"
    elif edit:
        i.manager_agreed = True
        who = "manager/HR"
    else:
        raise forbidden()
    if i.manager_agreed and i.employee_agreed and i.status == "DRAFT":
        i.status = "AGREED"
    db.add(ApprovalRecord(subject_type="idp", subject_id=i.id, action="AGREE", to_status=i.status, comment=who, user_id=p.id))
    audit(db, user=p, action="APPROVE", entity_type="idp", entity_id=i.id, request=request, summary=f"IDP #{i.id} agreed by {who}")
    db.commit()
    return idp_out(i)


@router.post("/idps/{idp_id}/activities", status_code=201)
def add_activity(idp_id: int, body: ActivityIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    i = get_or_404(db, IDP, idp_id, "IDP")
    _, edit, _ = _idp_access(p, db, i)
    if not edit:
        raise forbidden()
    if body.category not in IDP_CATEGORY:
        raise bad_request("Category must be EXPERIENCE, EXPOSURE or EDUCATION")
    a = IDPActivity(idp_id=i.id, **body.model_dump(), created_by_id=p.id)
    db.add(a)
    audit(db, user=p, action="CREATE", entity_type="idp", entity_id=i.id, request=request, summary=f"Added activity to IDP #{i.id}")
    db.commit()
    return {"id": a.id}


class ProgressIn(BaseModel):
    status: str | None = None
    progress_pct: int | None = Field(default=None, ge=0, le=100)
    progress_note: str | None = Field(default=None, max_length=2000)
    target_date: date | None = None


@router.put("/idp-activities/{activity_id}")
def update_activity(activity_id: int, body: ProgressIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    a = get_or_404(db, IDPActivity, activity_id, "Activity")
    i = db.get(IDP, a.idp_id)
    _, edit, own = _idp_access(p, db, i)
    if not (edit or own):
        raise forbidden()
    if own and not edit and body.target_date:
        raise forbidden("Employees can update progress but not target dates")
    if body.status:
        if body.status not in ACTIVITY_STATUS:
            raise bad_request("Unknown status")
        a.status = body.status
        if body.status == "DONE":
            a.progress_pct = 100
    if body.progress_pct is not None:
        a.progress_pct = body.progress_pct
        if body.progress_pct == 100:
            a.status = "DONE"
        elif body.progress_pct > 0 and a.status == "NOT_STARTED":
            a.status = "IN_PROGRESS"
    if body.progress_note is not None:
        a.progress_note = body.progress_note
    if body.target_date:
        a.target_date = body.target_date
    a.updated_by_id = p.id
    if all(x.status in ("DONE", "CANCELLED") for x in i.activities) and i.status in ("ACTIVE", "AGREED"):
        i.status = "COMPLETED"
    audit(db, user=p, action="UPDATE", entity_type="idp_activity", entity_id=a.id, request=request,
          summary=f"Progress update on IDP #{i.id}: {a.status} {a.progress_pct}%", details={"note": body.progress_note})
    db.commit()
    return {"id": a.id, "status": a.status, "progress_pct": a.progress_pct}


class DraftIn(BaseModel):
    employee_id: int
    target_role_id: int | None = None


@router.post("/idps/ai/draft")
def ai_draft(body: DraftIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    e = get_or_404(db, Employee, body.employee_id, "Employee")
    if not employee_allowed(p, "idp.edit", e):
        raise forbidden()
    role = None
    if body.target_role_id:
        role = get_or_404(db, CriticalRole, body.target_role_id, "Critical role")
        if not role_allowed(p, "role.view", role):
            role = None  # cannot use role data the user may not see
    return suggestion_out(ai.idp_draft(db, p, e, role))
