"""Talent card aggregation (PDF p7 cap. 3, p12): one profile per person.

`build_card` returns the full card; `limited_card` is the Employee 'Own (limited)'
projection (ASSUMPTIONS A-22). Assessment detail is projected per permission
(full vs summary, ACC-08)."""
import hashlib
import json
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    IDP, Assessment, CriticalRole, Employee, EmployeeSkill, Experience, NineBoxPlacement, PerformanceRecord,
    PotentialRecord, ReviewCycle, SlateEntry, SuccessionSlate, TalentSummary, ValuesNote,
)
from app.services.common import iso
from app.services.settings_service import get_setting


def _age(dob: date | None) -> int | None:
    if not dob:
        return None
    t = date.today()
    return t.year - dob.year - ((t.month, t.day) < (dob.month, dob.day))


def assessment_out(a: Assessment, full: bool) -> dict:
    d = {"id": a.id, "assessment_type": a.assessment_type, "provider": a.provider, "assessment_date": iso(a.assessment_date),
         "summary": a.summary, "strengths": a.strengths, "development_areas": a.development_areas,
         "extract_status": a.extract_status}
    if full:
        d |= {"overall_score": float(a.overall_score) if a.overall_score is not None else None, "role_fit": a.role_fit,
              "file_id": a.file_id, "confirmed_at": iso(a.confirmed_at)}
    return d


def core(e: Employee) -> dict:
    return {
        "id": e.id, "employee_no": e.employee_no, "full_name": e.full_name, "job_title": e.job_title, "grade": e.grade,
        "entity": {"id": e.entity_id, "name": e.entity.name}, "function": {"id": e.function_id, "name": e.function.name},
        "level": {"id": e.level_id, "code": e.level.code, "name": e.level.name}, "location": e.location,
        "manager": {"id": e.manager.id, "full_name": e.manager.full_name} if e.manager else None,
        "hire_date": iso(e.hire_date), "tenure_years": round((date.today() - e.hire_date).days / 365.25, 1),
        "willing_to_relocate": e.willing_to_relocate, "mobility_notes": e.mobility_notes,
        "career_aspirations": e.career_aspirations,
    }


def build_card(db: Session, e: Employee, *, assessments_full: bool, include_values: bool = True) -> dict:
    perf = db.execute(select(PerformanceRecord).where(PerformanceRecord.employee_id == e.id).order_by(PerformanceRecord.year)).scalars().all()
    pot = db.execute(select(PotentialRecord).where(PotentialRecord.employee_id == e.id).order_by(PotentialRecord.year)).scalars().all()
    skills = db.execute(select(EmployeeSkill).where(EmployeeSkill.employee_id == e.id).order_by(EmployeeSkill.proficiency.desc())).scalars().all()
    exp = db.execute(select(Experience).where(Experience.employee_id == e.id).order_by(Experience.start_date.desc())).scalars().all()
    ass = db.execute(select(Assessment).where(Assessment.employee_id == e.id).order_by(Assessment.assessment_date.desc())).scalars().all()
    values = db.execute(select(ValuesNote).where(ValuesNote.employee_id == e.id).order_by(ValuesNote.id.desc())).scalars().all() if include_values else []
    slates = db.execute(
        select(SlateEntry, CriticalRole).join(SuccessionSlate, SuccessionSlate.id == SlateEntry.slate_id)
        .join(CriticalRole, CriticalRole.id == SuccessionSlate.critical_role_id)
        .where(SlateEntry.employee_id == e.id, SlateEntry.status != "REMOVED")).all()
    holds = db.execute(select(CriticalRole).where(CriticalRole.incumbent_employee_id == e.id, CriticalRole.status != "RETIRED")).scalars().all()
    boxes = db.execute(select(NineBoxPlacement, ReviewCycle).join(ReviewCycle).where(NineBoxPlacement.employee_id == e.id)
                       .order_by(ReviewCycle.year.desc())).all()
    idps = db.execute(select(IDP).where(IDP.employee_id == e.id, IDP.status != "CANCELLED")).scalars().all()
    summ = db.execute(select(TalentSummary).where(TalentSummary.employee_id == e.id)).scalar_one_or_none()
    labels = get_setting(db, "nine_box_labels")["labels"]
    card = core(e) | {
        "age": _age(e.date_of_birth), "gender": e.gender, "nationality_group": e.nationality_group,
        "retention_risk": e.retention_risk,
        "performance_history": [{"year": p.year, "rating": p.rating, "comments": p.comments} for p in perf],
        "potential_history": [{"year": p.year, "potential": p.potential} for p in pot],
        "skills": [{"skill": s.skill, "proficiency": s.proficiency} for s in skills],
        "experience": [{"id": x.id, "title": x.title, "organisation": x.organisation, "is_internal": x.is_internal,
                        "start_date": iso(x.start_date), "end_date": iso(x.end_date), "description": x.description} for x in exp],
        "assessments": [assessment_out(a, assessments_full) for a in ass],
        "values_notes": [{"id": v.id, "principles": v.principles, "note": v.note, "author_user_id": v.author_user_id,
                          "created_at": iso(v.created_at)} for v in values],
        "succession": [{"entry_id": se.id, "role_id": r.id, "role_title": r.title, "role_code": r.code,
                        "readiness": se.readiness, "is_emergency_backup": se.is_emergency_backup, "status": se.status}
                       for se, r in slates],
        "holds_critical_roles": [{"id": r.id, "code": r.code, "title": r.title, "status": r.status} for r in holds],
        "nine_box": [{"cycle_id": c.id, "cycle": c.name, "cycle_status": c.status, "performance": p.performance,
                      "potential": p.potential, "box": (p.potential - 1) * 3 + p.performance,
                      "label": labels.get(str((p.potential - 1) * 3 + p.performance)), "status": p.status} for p, c in boxes],
        "idps": [{"id": i.id, "title": i.title, "status": i.status, "target_date": iso(i.target_date),
                  "progress": round(sum(a.progress_pct for a in i.activities) / len(i.activities)) if i.activities else 0} for i in idps],
    }
    src = source_hash(card)
    card["talent_summary"] = ({"content": summ.content, "approved_at": iso(summ.approved_at), "approved_by_id": summ.approved_by_id,
                               "is_stale": summ.source_hash != src} if summ else None)
    card["source_hash"] = src
    return card


def source_hash(card: dict) -> str:
    """Hash of the facts used by the AI summary, to flag a stale accepted summary ('kept up to date')."""
    keys = ("job_title", "performance_history", "potential_history", "skills", "experience", "assessments",
            "succession", "career_aspirations", "willing_to_relocate", "idps")
    blob = json.dumps({k: card.get(k) for k in keys}, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


def limited_card(db: Session, e: Employee, can_see_succession: bool) -> dict:
    """Employee's own limited view (no readiness, 9-box, values, risk, or AI summary unless ALJ enables)."""
    full = build_card(db, e, assessments_full=False, include_values=False)
    out = {k: full[k] for k in ("id", "employee_no", "full_name", "job_title", "grade", "entity", "function", "level",
                                "location", "manager", "hire_date", "tenure_years", "willing_to_relocate", "mobility_notes",
                                "career_aspirations", "performance_history", "skills", "experience", "idps")}
    out["assessments"] = [{k: a[k] for k in ("id", "assessment_type", "assessment_date", "summary", "strengths", "development_areas")}
                          for a in full["assessments"] if a["extract_status"] == "CONFIRMED"]
    if can_see_succession:
        out["succession"] = full["succession"]
        out["nine_box"] = full["nine_box"]
    return out
