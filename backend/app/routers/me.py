"""Role-based home screen data (flow chart: 'only data for the user's role and entity')."""
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.deps import get_principal
from app.core.db import get_db
from app.models import (
    IDP, Action3B, AISuggestion, CriticalRole, Employee, IDPActivity, Notification, ReviewCycle, SuccessionSlate,
)
from app.policy.principal import Principal

router = APIRouter(prefix="/api/me", tags=["me"])


@router.get("/home")
def home(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    out: dict = {"tiles": [], "tasks": []}
    tiles, tasks = out["tiles"], out["tasks"]

    if (s := p.scope("card.view")) is not None:
        n = db.scalar(select(func.count()).select_from(Employee).where(Employee.is_active, s.filter(Employee.entity_id, Employee.id)))
        tiles.append({"key": "people", "label": "People in your scope", "value": n, "link": "/talent"})
    if (s := p.scope("role.view")) is not None:
        cond = s.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id)
        rows = dict(db.execute(select(CriticalRole.status, func.count()).where(cond).group_by(CriticalRole.status)).all())
        tiles.append({"key": "roles", "label": "Approved critical roles", "value": rows.get("APPROVED", 0), "link": "/roles"})
        high = db.scalar(select(func.count()).select_from(CriticalRole).where(cond, CriticalRole.risk_level == "HIGH",
                                                                               CriticalRole.status == "APPROVED"))
        tiles.append({"key": "high_risk", "label": "High-risk roles (confirmed)", "value": high, "link": "/succession", "tone": "bad"})
        if (a := p.scope("role.approve")) is not None:
            n = db.scalar(select(func.count()).select_from(CriticalRole).where(
                CriticalRole.status == "PROPOSED", a.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id)))
            if n:
                tasks.append({"label": f"{n} critical role(s) awaiting your approval", "link": "/roles?status=PROPOSED"})
        if (e := p.scope("role.edit")) is not None or p.has("role.propose"):
            sc = e or p.scope("role.propose")
            n = db.scalar(select(func.count()).select_from(CriticalRole).where(
                CriticalRole.status == "RETURNED", sc.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id)))
            if n:
                tasks.append({"label": f"{n} critical role(s) returned for revision", "link": "/roles?status=RETURNED"})
    if (a := p.scope("slate.approve")) is not None:
        n = db.scalar(select(func.count()).select_from(SuccessionSlate).join(CriticalRole, CriticalRole.id == SuccessionSlate.critical_role_id).where(
            SuccessionSlate.status.in_(("SUBMITTED", "REVIEWED")), a.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id)))
        if n:
            tasks.append({"label": f"{n} successor slate(s) awaiting review/approval", "link": "/succession"})
    if p.has("review.view"):
        cyc = db.execute(select(ReviewCycle).where(ReviewCycle.status.in_(("OPEN", "CALIBRATION"))).order_by(ReviewCycle.year.desc())).scalars().first()
        if cyc:
            tiles.append({"key": "cycle", "label": "Current review cycle", "value": cyc.name, "sub": cyc.status, "link": f"/reviews/{cyc.id}"})
    if p.has("b3.view"):
        n = db.scalar(select(func.count()).select_from(Action3B).where(
            Action3B.owner_user_id == p.id, Action3B.status.in_(("PROPOSED", "APPROVED", "IN_PROGRESS")), Action3B.due_date < date.today()))
        if n:
            tasks.append({"label": f"{n} of your 3Bs actions are overdue", "link": "/actions?overdue=1"})
    if p.employee_id and p.has("idp.own"):
        idp = db.execute(select(IDP).where(IDP.employee_id == p.employee_id, IDP.status != "CANCELLED")).scalars().first()
        if idp:
            acts = db.execute(select(IDPActivity).where(IDPActivity.idp_id == idp.id)).scalars().all()
            pct = round(sum(a.progress_pct for a in acts) / len(acts)) if acts else 0
            tiles.append({"key": "my_idp", "label": "My development plan", "value": f"{pct}%", "sub": idp.title, "link": "/me"})
    pending_ai = db.scalar(select(func.count()).select_from(AISuggestion).where(AISuggestion.created_by_id == p.id,
                                                                                 AISuggestion.status == "PENDING"))
    if pending_ai:
        tasks.append({"label": f"{pending_ai} AI suggestion(s) you generated still need a decision", "link": None})
    if p.has("assessment.upload") and not p.has("card.view"):
        tiles.append({"key": "assigned", "label": "People assigned to you", "value": len(p.assigned_ids), "link": "/assessments"})
    unread = db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == p.id, Notification.is_read.is_(False)))
    out["unread_notifications"] = unread
    return out
