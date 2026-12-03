"""Capabilities 7 & 10 — analytics dashboards, ask-a-question assistant, governance tracker,
reminders / overdue alerts, notifications (PDF p7, p15). All metrics are computed live from
persisted records within the caller's scope; definitions in ASSUMPTIONS A-17."""
import asyncio
import logging
from collections import Counter
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai import features as ai
from app.ai.service import suggestion_out
from app.audit.service import audit
from app.auth.deps import get_principal
from app.core.db import SessionLocal, get_db
from app.core.errors import forbidden
from app.models import (
    IDP, Action3B, AISuggestion, CriticalRole, EmailOutbox, Employee, Entity, IDPActivity, NineBoxPlacement, Notification,
    ReviewCycle, SlateEntry, SuccessionSlate, User,
)
from app.policy.principal import Principal, ScopeSet
from app.services.common import get_or_404, iso
from app.services.risk import compute_role_risk, successor_slate_counts
from app.services.settings_service import get_setting

router = APIRouter(prefix="/api", tags=["analytics & governance"])
log = logging.getLogger("app.jobs")


# ======================================================================== analytics
@router.get("/analytics/summary")
def analytics(p: Principal = Depends(get_principal), db: Session = Depends(get_db), entity_id: int | None = None,
              function_id: int | None = None, level_id: int | None = None):
    s = p.require("analytics.view")
    stmt = select(CriticalRole).where(CriticalRole.status == "APPROVED", s.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id))
    for col, val in ((CriticalRole.entity_id, entity_id), (CriticalRole.function_id, function_id), (CriticalRole.level_id, level_id)):
        if val:
            stmt = stmt.where(col == val)
    roles = db.execute(stmt).unique().scalars().all()
    counts = successor_slate_counts(db)
    risks = [(r, compute_role_risk(db, r, counts)) for r in roles]
    n = len(roles) or 1
    covered = sum(1 for _, k in risks if k.stats["successors"] > 0)
    rn = sum(1 for _, k in risks if k.stats["ready_now"] > 0)
    pipeline = sum(1 for _, k in risks if k.stats["successors"] >= 2 and (k.stats["ready_now"] + k.stats["ready_soon"]) >= 1)
    bench = sum(k.stats["ready_now"] + k.stats["ready_soon"] for _, k in risks) / n
    backup = sum(1 for _, k in risks if k.stats["has_backup"])
    role_ids = [r.id for r in roles]
    entries = db.execute(select(SlateEntry, Employee).join(SuccessionSlate, SuccessionSlate.id == SlateEntry.slate_id)
                         .join(Employee, Employee.id == SlateEntry.employee_id)
                         .where(SuccessionSlate.critical_role_id.in_(role_ids or [0]), SlateEntry.status != "REMOVED")).unique().all()
    readiness_mix = Counter(se.readiness for se, _ in entries)
    successors = {e.id: e for _, e in entries}
    pop_stmt = select(Employee).where(Employee.is_active, s.filter(Employee.entity_id, Employee.id))
    if entity_id:
        pop_stmt = pop_stmt.where(Employee.entity_id == entity_id)
    if function_id:
        pop_stmt = pop_stmt.where(Employee.function_id == function_id)
    population = db.execute(pop_stmt).unique().scalars().all()

    def mix(people, attr):
        c = Counter(getattr(x, attr) or "Not recorded" for x in people)
        total = sum(c.values()) or 1
        return [{"key": k, "count": v, "share": round(v / total, 3)} for k, v in c.most_common()]

    cyc = db.execute(select(ReviewCycle).where(ReviewCycle.status.in_(("SIGNED_OFF", "CLOSED"))).order_by(ReviewCycle.year.desc())).scalars().first()
    nine = Counter()
    if cyc:
        for pl in db.execute(select(NineBoxPlacement).join(Employee, Employee.id == NineBoxPlacement.employee_id).where(NineBoxPlacement.cycle_id == cyc.id,
                                                                            s.filter(Employee.entity_id, Employee.id))).scalars():
            nine[(pl.potential - 1) * 3 + pl.performance] += 1
    by_entity: dict[str, dict] = {}
    for r, k in risks:
        d = by_entity.setdefault(r.entity.name, {"entity": r.entity.name, "roles": 0, "covered": 0, "ready_now": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0})
        d["roles"] += 1
        d["covered"] += k.stats["successors"] > 0
        d["ready_now"] += k.stats["ready_now"] > 0
        d[r.risk_level or k.level] += 1
    idps = db.execute(select(IDP).join(Employee, Employee.id == IDP.employee_id).where(IDP.status != "CANCELLED", s.filter(Employee.entity_id, Employee.id))).unique().scalars().all()
    acts = [a for i in idps for a in i.activities]
    a3 = db.execute(select(Action3B).join(CriticalRole, CriticalRole.id == Action3B.critical_role_id).where(CriticalRole.id.in_(role_ids or [0]))).scalars().all()
    return {
        "filters": {"entity_id": entity_id, "function_id": function_id, "level_id": level_id},
        "kpis": {"critical_roles": len(roles), "coverage": round(covered / n, 3), "ready_now_coverage": round(rn / n, 3),
                 "pipeline_strength": round(pipeline / n, 3), "bench_strength": round(bench, 2), "backup_coverage": round(backup / n, 3),
                 "high_risk": sum(1 for r, k in risks if (r.risk_level or k.level) == "HIGH"),
                 "unique_successors": len(successors)},
        "role_risk": Counter((r.risk_level or k.level) for r, k in risks),
        "readiness_mix": {k: readiness_mix.get(k, 0) for k in ("READY_NOW", "READY_SOON", "READY_LATER")},
        "by_entity": list(by_entity.values()),
        "diversity": {"successors_gender": mix(successors.values(), "gender"), "population_gender": mix(population, "gender"),
                      "successors_nationality": mix(successors.values(), "nationality_group"),
                      "population_nationality": mix(population, "nationality_group")},
        "nine_box": {"cycle": cyc.name if cyc else None, "counts": {str(b): nine.get(b, 0) for b in range(1, 10)},
                     "labels": get_setting(db, "nine_box_labels")["labels"]},
        "idp": {"plans": len(idps), "by_status": Counter(i.status for i in idps), "activities": len(acts),
                "activities_done": sum(1 for a in acts if a.status == "DONE"),
                "avg_progress": round(sum(a.progress_pct for a in acts) / len(acts)) if acts else 0,
                "mix": Counter(a.category for a in acts)},
        "actions_3b": {"by_type": Counter(a.decision_type for a in a3), "by_status": Counter(a.status for a in a3),
                       "overdue": sum(1 for a in a3 if a.status in ("PROPOSED", "APPROVED", "IN_PROGRESS") and a.due_date < date.today())},
        "top_risk_roles": [{"id": r.id, "code": r.code, "title": r.title, "entity": r.entity.name, "level": r.risk_level or k.level,
                            "drivers": [d["label"] for d in k.drivers[:3]]}
                           for r, k in sorted(risks, key=lambda x: -x[1].points)[:8]],
        "definitions": {
            "coverage": "% of approved critical roles with at least one named successor",
            "ready_now_coverage": "% of roles with at least one Ready Now successor",
            "pipeline_strength": "% of roles with ≥2 successors including ≥1 Ready Now / Ready Soon",
            "bench_strength": "Average number of Ready Now + Ready Soon successors per role",
            "backup_coverage": "% of roles with an emergency backup",
            "risk": "Confirmed risk level where approved, otherwise rule-based level (A-14)"},
    }


# ======================================================================== assistant
class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@router.post("/assistant/ask")
def ask(body: AskIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("ai.assistant")
    return suggestion_out(ai.ask(db, p, body.question))


@router.get("/assistant/examples")
def examples(p: Principal = Depends(get_principal)):
    p.require("ai.assistant")
    return ai.EXAMPLES


# ======================================================================== governance
def governance_data(db: Session, s: ScopeSet) -> dict:
    today = date.today()
    roles = db.execute(select(CriticalRole).where(CriticalRole.status != "RETIRED",
                                                  s.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id))).unique().scalars().all()
    approved = [r for r in roles if r.status == "APPROVED"]
    counts = successor_slate_counts(db)
    slates = Counter()
    hr_no_action, no_slate = [], []
    for r in approved:
        sl = db.execute(select(SuccessionSlate).where(SuccessionSlate.critical_role_id == r.id)).scalar_one_or_none()
        slates[sl.status if sl else "NONE"] += 1
        if not sl or sl.status != "APPROVED":
            no_slate.append({"id": r.id, "code": r.code, "title": r.title, "status": sl.status if sl else "NONE"})
        level = r.risk_level or compute_role_risk(db, r, counts).level
        if level == "HIGH":
            owned = db.scalar(select(Action3B.id).where(Action3B.critical_role_id == r.id, Action3B.status.notin_(("CANCELLED", "RETURNED"))))
            if not owned:
                hr_no_action.append({"id": r.id, "code": r.code, "title": r.title, "entity": r.entity.name})
    sub = select(IDP.employee_id).where(IDP.status != "CANCELLED")
    soon = db.execute(select(SlateEntry, Employee, CriticalRole).join(Employee, Employee.id == SlateEntry.employee_id)
                      .join(SuccessionSlate, SuccessionSlate.id == SlateEntry.slate_id)
                      .join(CriticalRole, CriticalRole.id == SuccessionSlate.critical_role_id)
                      .where(SlateEntry.readiness == "READY_SOON", SlateEntry.status != "REMOVED", ~SlateEntry.employee_id.in_(sub),
                             s.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id))).unique().all()
    soon_list = list({e.id: {"employee_id": e.id, "full_name": e.full_name, "role": r.title, "role_id": r.id} for _, e, r in soon}.values())
    a3 = db.execute(select(Action3B, CriticalRole, User.full_name).join(CriticalRole, CriticalRole.id == Action3B.critical_role_id).join(User, User.id == Action3B.owner_user_id)
                    .where(s.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id))).unique().all()
    overdue_a3 = [{"id": a.id, "role": r.code, "title": r.title, "type": a.decision_type, "owner": n, "due_date": iso(a.due_date)}
                  for a, r, n in a3 if a.status in ("PROPOSED", "APPROVED", "IN_PROGRESS") and a.due_date < today]
    acts = db.execute(select(IDPActivity, IDP, Employee).join(IDP, IDP.id == IDPActivity.idp_id).join(Employee, Employee.id == IDP.employee_id)
                      .where(IDPActivity.status.in_(("NOT_STARTED", "IN_PROGRESS")), IDPActivity.target_date < today,
                             IDP.status != "CANCELLED", s.filter(Employee.entity_id, Employee.id))).unique().all()
    cyc = db.execute(select(ReviewCycle).order_by(ReviewCycle.year.desc())).scalars().first()
    placements = Counter()
    if cyc:
        for pl in db.execute(select(NineBoxPlacement).join(Employee, Employee.id == NineBoxPlacement.employee_id).where(NineBoxPlacement.cycle_id == cyc.id,
                                                                            s.filter(Employee.entity_id, Employee.id))).scalars():
            placements[pl.status] += 1
    owners = []
    for e in db.execute(select(Entity).order_by(Entity.name)).scalars():
        if s.all or e.id in s.entity_ids:
            u = db.get(User, e.data_owner_user_id) if e.data_owner_user_id else None
            owners.append({"entity": e.name, "data_owner": u.full_name if u else None})
    return {
        "cycle": {"id": cyc.id, "name": cyc.name, "status": cyc.status, "end_date": iso(cyc.end_date),
                  "owner": (db.get(User, cyc.owner_user_id).full_name if cyc.owner_user_id else None)} if cyc else None,
        "placements": dict(placements) | {"total": sum(placements.values())},
        "roles": {"approved": len(approved), "proposed": sum(1 for r in roles if r.status == "PROPOSED"),
                  "draft_or_returned": sum(1 for r in roles if r.status in ("DRAFT", "RETURNED"))},
        "slates": dict(slates),
        "actions": {"open": sum(1 for a, _, _ in a3 if a.status in ("PROPOSED", "APPROVED", "IN_PROGRESS")), "overdue": len(overdue_a3)},
        "overdue_actions": overdue_a3,
        "overdue_idp_activities": [{"id": a.id, "idp_id": i.id, "employee": e.full_name, "title": a.title, "target_date": iso(a.target_date)}
                                   for a, i, e in acts],
        "idp_activities_overdue": len(acts),
        "data_owners": owners,
        "checks": {"high_risk_without_action": hr_no_action, "ready_soon_without_idp": soon_list, "slates_not_approved": no_slate},
    }


@router.get("/governance")
def governance(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    s = p.require("governance.view")
    return governance_data(db, s) | {"can": {"manage": p.has("governance.manage"), "ai": p.has("governance.manage") or p.has("review.manage")}}


@router.post("/governance/ai/cycle-summary")
def ai_cycle_summary(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    s = p.require("governance.view")
    g = governance_data(db, s)
    if not g["cycle"]:
        from app.core.errors import bad_request
        raise bad_request("No review cycle exists")
    return suggestion_out(ai.cycle_summary(db, p, db.get(ReviewCycle, g["cycle"]["id"]), g))


def run_overdue_scan(db: Session) -> dict:
    """Creates in-app notifications + local email-outbox entries (SES stand-in) for overdue items.
    Idempotent per item per day (dedupe_key)."""
    today = date.today()
    created = 0

    def notify(user: User, kind: str, title: str, body: str, link: str, key: str):
        nonlocal created
        try:
            with db.begin_nested():
                db.add(Notification(user_id=user.id, kind=kind, title=title, body=body, link=link, dedupe_key=f"{key}:{today}"))
                db.add(EmailOutbox(to_email=user.email, subject=f"[ALJ Succession POC] {title}", body=body))
            created += 1
        except IntegrityError:
            pass

    for a in db.execute(select(Action3B).where(Action3B.status.in_(("PROPOSED", "APPROVED", "IN_PROGRESS")), Action3B.due_date < today)).scalars():
        r = db.get(CriticalRole, a.critical_role_id)
        notify(db.get(User, a.owner_user_id), "OVERDUE_ACTION", f"Overdue {a.decision_type} action for {r.code}",
               f"The {a.decision_type} action for {r.title} was due on {a.due_date}.", "/actions?overdue=1", f"a3:{a.id}")
    for act in db.execute(select(IDPActivity).where(IDPActivity.status.in_(("NOT_STARTED", "IN_PROGRESS")), IDPActivity.target_date < today)).scalars():
        i = db.get(IDP, act.idp_id)
        if i.status == "CANCELLED":
            continue
        for uid in {i.owner_user_id}:
            if uid:
                notify(db.get(User, uid), "OVERDUE_IDP", f"Overdue IDP activity: {act.title[:80]}",
                       f"Activity '{act.title}' in '{i.title}' was due on {act.target_date}.", f"/idps/{i.id}", f"idp:{act.id}:o")
        emp_user = db.execute(select(User).where(User.employee_id == i.employee_id)).scalar_one_or_none()
        if emp_user:
            notify(emp_user, "OVERDUE_IDP", f"Reminder: {act.title[:80]}", f"Your development activity '{act.title}' was due on {act.target_date}.",
                   "/me", f"idp:{act.id}:e")
    cyc = db.execute(select(ReviewCycle).where(ReviewCycle.status.in_(("OPEN", "CALIBRATION")))).scalars().first()
    if cyc and cyc.end_date - today <= timedelta(days=14) and cyc.owner_user_id:
        notify(db.get(User, cyc.owner_user_id), "CYCLE_DEADLINE", f"{cyc.name} closes on {cyc.end_date}",
               f"{cyc.name} is in status {cyc.status} and ends on {cyc.end_date}.", f"/reviews/{cyc.id}", f"cyc:{cyc.id}")
    db.commit()
    return {"notifications_created": created}


@router.post("/governance/scan")
def scan(request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("governance.manage")
    r = run_overdue_scan(db)
    audit(db, user=p, action="JOB", entity_type="governance", summary=f"Ran overdue scan: {r['notifications_created']} notifications",
          request=request, commit=True)
    return r


async def overdue_scan_loop(interval_s: int = 3600):  # local stand-in for EventBridge schedule + Lambda
    while True:
        await asyncio.sleep(interval_s)
        try:
            with SessionLocal() as db:
                log.info("overdue scan: %s", run_overdue_scan(db))
        except Exception:
            log.exception("overdue scan failed")


@router.get("/notifications")
def notifications(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    rows = db.execute(select(Notification).where(Notification.user_id == p.id).order_by(Notification.id.desc()).limit(50)).scalars()
    return [{"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "link": n.link, "is_read": n.is_read,
             "created_at": iso(n.created_at)} for n in rows]


@router.post("/notifications/{nid}/read")
def mark_read(nid: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    n = get_or_404(db, Notification, nid, "Notification")
    if n.user_id != p.id:
        raise forbidden()
    n.is_read = True
    db.commit()
    return {"ok": True}


@router.get("/governance/outbox")
def outbox(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("governance.manage")
    rows = db.execute(select(EmailOutbox).order_by(EmailOutbox.id.desc()).limit(50)).scalars()
    return [{"id": m.id, "to": m.to_email, "subject": m.subject, "status": m.status, "created_at": iso(m.created_at)} for m in rows]


@router.get("/ai/usage/summary")
def ai_usage(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    if not p.has_any("analytics.view", "audit.view"):
        raise forbidden()
    rows = db.execute(select(AISuggestion.status)).scalars().all()
    c = Counter(rows)
    decided = c["ACCEPTED"] + c["EDITED"] + c["REJECTED"]
    return {"total": len(rows), **c, "useful_rate": round((c["ACCEPTED"] + c["EDITED"]) / decided, 3) if decided else None}
