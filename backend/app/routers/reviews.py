"""Capability 4 — Talent review cycles, 9-box placements, calibration, sign-off (PDF p7, p14-15)."""
from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.ai import features as ai
from app.ai.service import suggestion_out
from app.audit.service import audit, audit_view
from app.auth.deps import get_principal
from app.core.db import get_db
from app.core.errors import bad_request, conflict, forbidden
from app.models import (
    ApprovalRecord, CalibrationChange, CycleParticipant, Employee, Entity, JobLevel, NineBoxPlacement, PerformanceRecord,
    PotentialRecord, ReviewCycle, ReviewPack, SlateEntry, User,
)
from app.policy.principal import Principal
from app.services.common import get_or_404, iso
from app.services.scoping import employee_allowed
from app.services.settings_service import get_setting

router = APIRouter(prefix="/api/reviews", tags=["talent review"])

TRANSITIONS = {  # from -> {to: permission}
    "DRAFT": {"OPEN": "review.manage"},
    "OPEN": {"CALIBRATION": "review.manage", "DRAFT": "review.manage"},
    "CALIBRATION": {"SIGNED_OFF": "review.signoff", "OPEN": "review.manage"},
    "SIGNED_OFF": {"CLOSED": "review.manage"},
    "CLOSED": {},
}


def cycle_out(c: ReviewCycle, db: Session) -> dict:
    n = dict(db.execute(select(NineBoxPlacement.status, func.count()).where(NineBoxPlacement.cycle_id == c.id)
                        .group_by(NineBoxPlacement.status)).all())
    return {"id": c.id, "name": c.name, "year": c.year, "status": c.status, "start_date": iso(c.start_date), "end_date": iso(c.end_date),
            "calibration_date": iso(c.calibration_date), "scope_entity_ids": c.scope_entity_ids, "description": c.description,
            "owner_user_id": c.owner_user_id, "signed_off_at": iso(c.signed_off_at), "placements": n,
            "locked": c.status in ("SIGNED_OFF", "CLOSED")}


@router.get("")
def list_cycles(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("review.view")
    return [cycle_out(c, db) for c in db.execute(select(ReviewCycle).order_by(ReviewCycle.year.desc())).scalars()]


class CycleIn(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    year: int = Field(ge=2020, le=2100)
    start_date: date
    end_date: date
    calibration_date: date | None = None
    scope_entity_ids: list[int] = Field(min_length=1)
    description: str | None = Field(default=None, max_length=2000)
    participant_user_ids: list[int] = []


@router.post("", status_code=201)
def create_cycle(body: CycleIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("review.manage")
    if body.end_date <= body.start_date:
        raise bad_request("End date must be after start date")
    if body.calibration_date and not body.start_date <= body.calibration_date <= body.end_date:
        raise bad_request("Calibration date must fall within the cycle")
    if db.scalar(select(func.count()).select_from(Entity).where(Entity.id.in_(body.scope_entity_ids))) != len(set(body.scope_entity_ids)):
        raise bad_request("Unknown entity in scope")
    if db.scalar(select(ReviewCycle.id).where(ReviewCycle.name == body.name)):
        raise conflict("A cycle with this name already exists")
    c = ReviewCycle(**body.model_dump(exclude={"participant_user_ids"}), status="DRAFT", owner_user_id=p.id, created_by_id=p.id)
    db.add(c)
    db.flush()
    for uid in set(body.participant_user_ids):
        if db.get(User, uid):
            db.add(CycleParticipant(cycle_id=c.id, user_id=uid))
    audit(db, user=p, action="CREATE", entity_type="review_cycle", entity_id=c.id, request=request, summary=f"Created review cycle {c.name}")
    db.commit()
    return cycle_out(c, db)


class StatusIn(BaseModel):
    to: str
    comment: str | None = Field(default=None, max_length=2000)


@router.post("/{cycle_id}/status")
def change_status(cycle_id: int, body: StatusIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    c = get_or_404(db, ReviewCycle, cycle_id, "Review cycle")
    perm = TRANSITIONS.get(c.status, {}).get(body.to)
    if not perm:
        raise conflict(f"Cannot move cycle from {c.status} to {body.to}")
    p.require(perm)
    if body.to == "OPEN" and c.status == "DRAFT":
        other = db.scalar(select(ReviewCycle.id).where(ReviewCycle.status.in_(("OPEN", "CALIBRATION")), ReviewCycle.id != c.id))
        if other:
            raise conflict("Another review cycle is already open")
    if body.to == "SIGNED_OFF":
        n = db.scalar(select(func.count()).select_from(NineBoxPlacement).where(NineBoxPlacement.cycle_id == c.id))
        if not n:
            raise conflict("No placements to sign off")
        for pl in db.execute(select(NineBoxPlacement).where(NineBoxPlacement.cycle_id == c.id)).scalars():
            pl.status = "FINAL"
        c.signed_off_by_id, c.signed_off_at = p.id, datetime.now(UTC)
    frm, c.status = c.status, body.to
    action = "SIGN_OFF" if body.to == "SIGNED_OFF" else "STATUS"
    db.add(ApprovalRecord(subject_type="review_cycle", subject_id=c.id, action=action, from_status=frm, to_status=c.status,
                          comment=body.comment, user_id=p.id))
    audit(db, user=p, action=action, entity_type="review_cycle", entity_id=c.id, request=request,
          summary=f"Review cycle {c.name}: {frm} -> {c.status}", details={"comment": body.comment})
    db.commit()
    return cycle_out(c, db)


@router.get("/{cycle_id}")
def get_cycle(cycle_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db), entity_id: int | None = None):
    """9-box grid for the cycle: placements in the caller's scope + people still to place."""
    s = p.require("review.view")
    c = get_or_404(db, ReviewCycle, cycle_id, "Review cycle")
    labels = get_setting(db, "nine_box_labels")["labels"]
    bands = get_setting(db, "performance_scale")["nine_box_bands"]
    stmt = (select(NineBoxPlacement, Employee).join(Employee, Employee.id == NineBoxPlacement.employee_id)
            .where(NineBoxPlacement.cycle_id == c.id, s.filter(Employee.entity_id, Employee.id)))
    if entity_id:
        stmt = stmt.where(Employee.entity_id == entity_id)
    rows = db.execute(stmt).unique().all()
    ids = [e.id for _, e in rows]
    perf = {}
    for r in db.execute(select(PerformanceRecord).where(PerformanceRecord.employee_id.in_(ids)).order_by(PerformanceRecord.year)).scalars():
        perf[r.employee_id] = r.rating
    changes = dict(db.execute(select(CalibrationChange.placement_id, func.count()).where(
        CalibrationChange.placement_id.in_([pl.id for pl, _ in rows])).group_by(CalibrationChange.placement_id)).all())
    placed = {e.id for _, e in rows}
    # candidates to place: L1-L4 + named successors in scope (and in cycle scope entities)
    cand_stmt = (select(Employee).join(JobLevel, JobLevel.id == Employee.level_id)
                 .where(Employee.is_active, s.filter(Employee.entity_id, Employee.id),
                        Employee.entity_id.in_(c.scope_entity_ids or [0]),
                        or_(JobLevel.rank <= 4, Employee.id.in_(select(SlateEntry.employee_id).where(SlateEntry.status != "REMOVED")))))
    if entity_id:
        cand_stmt = cand_stmt.where(Employee.entity_id == entity_id)
    unplaced = [e for e in db.execute(cand_stmt.order_by(Employee.full_name)).unique().scalars() if e.id not in placed]
    lperf = {r.employee_id: r.rating for r in db.execute(select(PerformanceRecord).where(
        PerformanceRecord.employee_id.in_([e.id for e in unplaced]), PerformanceRecord.year == select(func.max(PerformanceRecord.year)).scalar_subquery())).scalars()}
    lpot = {r.employee_id: r.potential for r in db.execute(select(PotentialRecord).where(PotentialRecord.employee_id.in_([e.id for e in unplaced]))).scalars()}
    audit_view(db, p, "review_cycle", c.id, f"Viewed 9-box for {c.name}")
    edit_s, prop_s = p.scope("review.edit"), p.scope("review.propose")
    locked = c.status in ("SIGNED_OFF", "CLOSED")
    packs = db.execute(select(ReviewPack).where(ReviewPack.cycle_id == c.id).order_by(ReviewPack.id.desc())).scalars().all()
    return cycle_out(c, db) | {
        "labels": labels,
        "placements": [{"id": pl.id, "employee": {"id": e.id, "full_name": e.full_name, "job_title": e.job_title,
                                                  "entity": {"id": e.entity_id, "name": e.entity.name}, "level": e.level.code},
                        "performance": pl.performance, "potential": pl.potential, "box": (pl.potential - 1) * 3 + pl.performance,
                        "status": pl.status, "rationale": pl.rationale, "latest_rating": perf.get(e.id),
                        "rating_band": int(bands[str(perf[e.id])]) if e.id in perf else None, "changes": changes.get(pl.id, 0),
                        "can_edit": not locked and bool((edit_s and edit_s.allows(e.entity_id, e.id)) or
                                                        (prop_s and prop_s.allows(e.entity_id, e.id) and pl.status == "PROPOSED"))}
                       for pl, e in rows],
        "unplaced": [{"id": e.id, "full_name": e.full_name, "job_title": e.job_title, "entity": {"id": e.entity_id, "name": e.entity.name},
                      "level": e.level.code, "latest_rating": lperf.get(e.id), "potential": lpot.get(e.id)} for e in unplaced[:200]],
        "packs": [{"id": k.id, "title": k.title, "status": k.status, "content": k.content, "created_at": iso(k.created_at)} for k in packs],
        "can": {"manage": p.has("review.manage"), "signoff": p.has("review.signoff"), "edit": bool(edit_s) and not locked,
                "propose": bool(prop_s) and not locked, "ai": p.has_any("review.edit", "review.manage", "review.signoff")},
    }


class PlacementIn(BaseModel):
    employee_id: int
    performance: int = Field(ge=1, le=3)
    potential: int = Field(ge=1, le=3)
    rationale: str | None = Field(default=None, max_length=2000)
    reason: str | None = Field(default=None, max_length=2000)  # required for calibration changes


@router.post("/{cycle_id}/placements")
def upsert_placement(cycle_id: int, body: PlacementIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    c = get_or_404(db, ReviewCycle, cycle_id, "Review cycle")
    if c.status in ("SIGNED_OFF", "CLOSED"):
        raise conflict("This cycle is signed off; results are locked")
    if c.status == "DRAFT":
        raise conflict("Cycle is not open yet")
    e = get_or_404(db, Employee, body.employee_id, "Employee")
    if e.entity_id not in (c.scope_entity_ids or []):
        raise bad_request("Employee is outside this cycle's scope")
    can_edit = employee_allowed(p, "review.edit", e)
    can_prop = employee_allowed(p, "review.propose", e)
    if not (can_edit or can_prop):
        raise forbidden()
    pl = db.execute(select(NineBoxPlacement).where(NineBoxPlacement.cycle_id == c.id, NineBoxPlacement.employee_id == e.id)).scalar_one_or_none()
    if pl and not can_edit and pl.status != "PROPOSED":
        raise forbidden("Only HR can change a calibrated placement")
    if pl and (pl.performance, pl.potential) != (body.performance, body.potential):
        if c.status == "CALIBRATION" and not (body.reason and body.reason.strip()):
            raise bad_request("A reason is required for every change during calibration")
        db.add(CalibrationChange(placement_id=pl.id, changed_by_id=p.id, from_performance=pl.performance, from_potential=pl.potential,
                                 to_performance=body.performance, to_potential=body.potential,
                                 reason=(body.reason or "Updated before calibration").strip()))
    frm = (pl.performance, pl.potential) if pl else None
    if pl is None:
        pl = NineBoxPlacement(cycle_id=c.id, employee_id=e.id, proposed_by_id=p.id, created_by_id=p.id, performance=body.performance,
                              potential=body.potential)
        db.add(pl)
        db.flush()
        if c.status == "CALIBRATION":
            db.add(CalibrationChange(placement_id=pl.id, changed_by_id=p.id, to_performance=body.performance, to_potential=body.potential,
                                     reason=(body.reason or "Placed during calibration").strip()))
    pl.performance, pl.potential = body.performance, body.potential
    if body.rationale is not None:
        pl.rationale = body.rationale
    pl.status = "CALIBRATED" if (can_edit and c.status == "CALIBRATION") else ("PROPOSED" if not can_edit else pl.status or "PROPOSED")
    pl.updated_by_id = p.id
    audit(db, user=p, action="CALIBRATE" if c.status == "CALIBRATION" else "UPDATE", entity_type="nine_box_placement", entity_id=pl.id,
          request=request, summary=f"9-box for {e.employee_no} in {c.name}: {frm} -> {(body.performance, body.potential)}",
          details={"reason": body.reason})
    db.commit()
    return {"id": pl.id, "performance": pl.performance, "potential": pl.potential, "status": pl.status}


@router.get("/placements/{placement_id}/history")
def placement_history(placement_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    pl = get_or_404(db, NineBoxPlacement, placement_id, "Placement")
    if not employee_allowed(p, "review.view", db.get(Employee, pl.employee_id)):
        raise forbidden()
    rows = db.execute(select(CalibrationChange, User.full_name).join(User, User.id == CalibrationChange.changed_by_id)
                      .where(CalibrationChange.placement_id == pl.id).order_by(CalibrationChange.id)).all()
    return [{"from": [x.from_performance, x.from_potential], "to": [x.to_performance, x.to_potential], "reason": x.reason,
             "by": n, "at": iso(x.created_at)} for x, n in rows]


@router.post("/{cycle_id}/ai/calibration-flags")
def ai_flags(cycle_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    if not p.has_any("review.edit", "review.manage", "review.signoff"):
        raise forbidden()
    return suggestion_out(ai.calibration_flags(db, p, get_or_404(db, ReviewCycle, cycle_id, "Review cycle")))


@router.post("/{cycle_id}/ai/review-pack")
def ai_pack(cycle_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("review.manage")
    return suggestion_out(ai.review_pack(db, p, get_or_404(db, ReviewCycle, cycle_id, "Review cycle")))
