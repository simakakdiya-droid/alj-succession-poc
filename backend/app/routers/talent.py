"""Capability 3 — Digital talent cards (+ values notes, self-service, PDF export)."""
import io

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai import features as ai
from app.ai.service import suggestion_out
from app.audit.service import audit, audit_view
from app.auth.deps import get_principal
from app.core.db import get_db
from app.core.errors import bad_request, forbidden
from app.models import Employee, EmployeeSkill, Experience, ValuesNote
from app.policy.principal import Principal
from app.services.common import get_or_404
from app.services.scoping import employee_allowed, require_employee
from app.services.settings_service import get_setting
from app.services.talent import build_card, limited_card

router = APIRouter(prefix="/api", tags=["talent cards"])


@router.get("/talent/principles")
def principles(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    if not p.has_any("card.view", "values.edit"):
        raise forbidden()
    return get_setting(db, "leadership_principles")["principles"]


@router.get("/talent/{employee_id}")
def get_card(employee_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    e = get_or_404(db, Employee, employee_id, "Employee")
    require_employee(p, "card.view", e)
    full = employee_allowed(p, "assessment.view", e)
    card = build_card(db, e, assessments_full=full)
    card["can"] = {"edit": employee_allowed(p, "card.edit", e), "values": employee_allowed(p, "values.edit", e),
                   "ai_summary": employee_allowed(p, "card.edit", e) or employee_allowed(p, "card.view", e),
                   "approve_summary": employee_allowed(p, "card.edit", e), "assessments_full": full,
                   "idp_edit": employee_allowed(p, "idp.edit", e)}
    audit_view(db, p, "talent_card", e.id, f"Viewed talent card of {e.employee_no}")
    return card


class ProfileIn(BaseModel):
    career_aspirations: str | None = Field(default=None, max_length=2000)
    willing_to_relocate: bool = False
    mobility_notes: str | None = Field(default=None, max_length=1000)
    retention_risk: str | None = Field(default=None, pattern="^(LOW|MEDIUM|HIGH)$")
    skills: list[dict] | None = Field(default=None, max_length=30)


@router.put("/talent/{employee_id}/profile")
def update_profile(employee_id: int, body: ProfileIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    e = get_or_404(db, Employee, employee_id, "Employee")
    require_employee(p, "card.edit", e)
    e.career_aspirations, e.willing_to_relocate, e.mobility_notes = body.career_aspirations, body.willing_to_relocate, body.mobility_notes
    if body.retention_risk:
        e.retention_risk = body.retention_risk
    if body.skills is not None:
        seen = set()
        for s in body.skills:
            name = str(s.get("skill", "")).strip()
            if not name or not isinstance(s.get("proficiency"), int) or not 1 <= s["proficiency"] <= 5 or name.lower() in seen:
                raise bad_request("Each skill needs a unique name and proficiency 1-5")
            seen.add(name.lower())
        db.execute(delete(EmployeeSkill).where(EmployeeSkill.employee_id == e.id))
        for s in body.skills:
            db.add(EmployeeSkill(employee_id=e.id, skill=s["skill"].strip()[:80], proficiency=s["proficiency"]))
    e.updated_by_id = p.id
    audit(db, user=p, action="UPDATE", entity_type="talent_card", entity_id=e.id, request=request,
          summary=f"Updated talent card profile of {e.employee_no}")
    db.commit()
    return {"ok": True}


class ExperienceIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    organisation: str = Field(min_length=2, max_length=160)
    is_internal: bool = True
    start_date: str
    end_date: str | None = None
    description: str | None = Field(default=None, max_length=2000)


@router.post("/talent/{employee_id}/experience", status_code=201)
def add_experience(employee_id: int, body: ExperienceIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    from datetime import date
    e = get_or_404(db, Employee, employee_id, "Employee")
    require_employee(p, "card.edit", e)
    try:
        sd = date.fromisoformat(body.start_date)
        ed = date.fromisoformat(body.end_date) if body.end_date else None
    except ValueError:
        raise bad_request("Dates must be YYYY-MM-DD")
    if ed and ed < sd:
        raise bad_request("End date is before start date")
    x = Experience(employee_id=e.id, title=body.title, organisation=body.organisation, is_internal=body.is_internal,
                   start_date=sd, end_date=ed, description=body.description, created_by_id=p.id)
    db.add(x)
    audit(db, user=p, action="CREATE", entity_type="talent_card", entity_id=e.id, request=request, summary=f"Added experience to {e.employee_no}")
    db.commit()
    return {"id": x.id}


class ValuesIn(BaseModel):
    principles: list[str] = Field(default_factory=list, max_length=10)
    note: str = Field(min_length=3, max_length=4000)
    cycle_id: int | None = None


@router.post("/talent/{employee_id}/values", status_code=201)
def add_values_note(employee_id: int, body: ValuesIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    """Values / leadership principles — recorded by people, never scored by AI (PDF §1.2, §5.1)."""
    e = get_or_404(db, Employee, employee_id, "Employee")
    require_employee(p, "values.edit", e)
    allowed = set(get_setting(db, "leadership_principles")["principles"])
    bad = [x for x in body.principles if x not in allowed]
    if bad:
        raise bad_request(f"Unknown leadership principles: {bad}")
    v = ValuesNote(employee_id=e.id, author_user_id=p.id, principles=body.principles, note=body.note, cycle_id=body.cycle_id, created_by_id=p.id)
    db.add(v)
    audit(db, user=p, action="CREATE", entity_type="values_note", entity_id=e.id, request=request, summary=f"Recorded values note for {e.employee_no}")
    db.commit()
    return {"id": v.id}


@router.post("/talent/{employee_id}/ai/summary")
def ai_summary(employee_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    e = get_or_404(db, Employee, employee_id, "Employee")
    require_employee(p, "card.view", e)
    return suggestion_out(ai.talent_summary(db, p, e))


@router.get("/talent/{employee_id}/export.pdf")
def export_pdf(employee_id: int, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    e = get_or_404(db, Employee, employee_id, "Employee")
    require_employee(p, "card.view", e)
    card = build_card(db, e, assessments_full=employee_allowed(p, "assessment.view", e))
    pdf = render_card_pdf(card)
    audit(db, user=p, action="EXPORT", entity_type="talent_card", entity_id=e.id, request=request,
          summary=f"Exported talent card of {e.employee_no} to PDF", commit=True)
    return StreamingResponse(io.BytesIO(pdf), media_type="application/pdf",
                             headers={"Content-Disposition": f'attachment; filename="talent_card_{e.employee_no}.pdf"'})


def render_card_pdf(c: dict) -> bytes:
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    st = getSampleStyleSheet()
    P = lambda t, s="Normal": Paragraph(escape(str(t)), st[s])  # noqa: E731 — all record text escaped
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=f"Talent card - {c['full_name']}", leftMargin=40, rightMargin=40)
    parts = [P(f"Talent card — {c['full_name']}", "Title"), P("CONFIDENTIAL · Fictional POC data", "Italic"),
             P(f"{c['job_title']} · {c['entity']['name']} · {c['function']['name']} · {c['level']['code']} · {c['tenure_years']} yrs tenure"),
             Spacer(1, 6)]
    if c.get("talent_summary"):
        parts += [P("Summary (HR-approved)", "Heading2"), P(c["talent_summary"]["content"])]
    parts += [P("Performance & potential", "Heading2"),
              P(", ".join(f"{x['year']}: {x['rating']}/5" for x in c["performance_history"]) or "—"),
              P("Potential: " + (", ".join(f"{x['year']}: {x['potential']}" for x in c["potential_history"]) or "—"))]
    if c["nine_box"]:
        parts.append(P("9-box: " + "; ".join(f"{b['cycle']}: box {b['box']} {b['label']}" for b in c["nine_box"])))
    parts += [P("Skills", "Heading2"), P(", ".join(f"{s['skill']} ({s['proficiency']}/5)" for s in c["skills"]) or "—"),
              P("Experience", "Heading2")]
    rows = [["Role", "Organisation", "From", "To"]] + [[x["title"], x["organisation"], x["start_date"], x["end_date"] or "present"] for x in c["experience"]]
    t = Table(rows, colWidths=[170, 170, 70, 70])
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 8), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)]))
    parts.append(t)
    parts.append(P("Assessments", "Heading2"))
    for a in c["assessments"]:
        parts.append(P(f"{a['assessment_type'].title()} ({a['assessment_date']}, {a['provider']}): strengths — "
                       f"{'; '.join(a['strengths']) or 'not extracted'}; development — {'; '.join(a['development_areas']) or '—'}"))
    parts += [P("Succession", "Heading2"),
              P("; ".join(f"{s['role_title']} — {s['readiness'].replace('_', ' ').title()}" + (" (emergency backup)" if s["is_emergency_backup"] else "")
                          for s in c["succession"]) or "Not currently named on a slate"),
              P("Aspirations & mobility", "Heading2"),
              P(f"{c['career_aspirations'] or 'Not recorded'} · {'Open to relocation' if c['willing_to_relocate'] else 'Not open to relocation'}"
                + (f" · {c['mobility_notes']}" if c["mobility_notes"] else "")),
              P("Development", "Heading2"), P("; ".join(f"{i['title']} ({i['progress']}%)" for i in c["idps"]) or "No active IDP")]
    if c.get("values_notes"):
        parts += [P("Values / leadership principles (recorded by reviewers)", "Heading2")]
        parts += [P(f"{', '.join(v['principles'])}: {v['note']}") for v in c["values_notes"][:5]]
    doc.build(parts)
    return buf.getvalue()


# ---------------------------------------------------------------- employee self-service
@router.get("/me/card")
def my_card(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    if not p.has("card.own") or not p.employee_id:
        raise forbidden()
    e = get_or_404(db, Employee, p.employee_id, "Employee")
    vis = get_setting(db, "employee_visibility")["employee_can_see_succession"]
    return limited_card(db, e, vis)


class SelfIn(BaseModel):
    career_aspirations: str | None = Field(default=None, max_length=2000)
    willing_to_relocate: bool = False
    mobility_notes: str | None = Field(default=None, max_length=1000)


@router.put("/me/profile")
def update_my_profile(body: SelfIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    if not p.has("profile.self_edit") or not p.employee_id:
        raise forbidden()
    e = get_or_404(db, Employee, p.employee_id, "Employee")
    e.career_aspirations, e.willing_to_relocate, e.mobility_notes = body.career_aspirations, body.willing_to_relocate, body.mobility_notes
    audit(db, user=p, action="UPDATE", entity_type="talent_card", entity_id=e.id, request=request,
          summary="Employee updated own aspirations and mobility")
    db.commit()
    return {"ok": True}
