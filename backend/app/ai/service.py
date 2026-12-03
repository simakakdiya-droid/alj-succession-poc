"""AI suggestion lifecycle: create (PENDING) -> human decision (ACCEPTED/EDITED/REJECTED).

* Every suggestion stores the evidence used (record links), the provider/model and timing
  (model invocation log, AI-13) and is written to the audit log (AI-09).
* Accepting/editing triggers a feature-specific *applier* executed with the deciding
  user's permissions — the AI itself has no write path to business tables (AI-03).
"""
import time
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.ai.provider import get_ai_provider
from app.audit.service import audit
from app.core.errors import bad_request, conflict, forbidden
from app.models import AISuggestion
from app.policy.principal import Principal

# feature -> (permission required to decide, applier(db, principal, suggestion, final_output))
Applier = Callable[[Session, Principal, AISuggestion, dict], None]
APPLIERS: dict[str, tuple[tuple[str, ...], Applier | None]] = {}
# feature -> callable(principal, suggestion) -> bool : who may view a suggestion
VIEWERS: dict[str, Callable[[Principal, AISuggestion, Session], bool]] = {}


def register(feature: str, decide_perms: tuple[str, ...], applier: Applier | None = None,
             viewer: Callable[[Principal, AISuggestion, Session], bool] | None = None) -> None:
    APPLIERS[feature] = (decide_perms, applier)
    if viewer:
        VIEWERS[feature] = viewer


def ev(kind: str, ident, label: str, link: str | None = None) -> dict:
    """Evidence reference shown to the user with a link back to the record (AI-04)."""
    return {"type": kind, "id": ident, "label": label, "link": link}


def create_suggestion(db: Session, p: Principal, *, feature: str, subject_type: str, subject_id: int | None,
                      facts: dict, local_text: str, structured: dict, evidence: list[dict],
                      missing: list[str] | None = None, inferences: list[str] | None = None,
                      quick: bool = False, started: float | None = None) -> AISuggestion:
    t0 = started or time.perf_counter()
    nar = get_ai_provider().narrate(feature, facts, local_text, quick=quick)
    output = {
        "narrative": nar.text, "structured": structured, "evidence": evidence,
        "inferences": inferences or [], "missing": missing or [],
        "provider_label": nar.label,
        "human_check": "AI suggests; a named person decides. Accept, edit or reject before this counts.",
    }
    s = AISuggestion(feature=feature, subject_type=subject_type, subject_id=subject_id, provider=nar.provider,
                     model=nar.model, evidence=evidence, output=output, status="PENDING",
                     duration_ms=int((time.perf_counter() - t0) * 1000), created_by_id=p.id)
    db.add(s)
    db.flush()
    audit(db, user=p, action="AI_SUGGEST", entity_type=subject_type, entity_id=subject_id,
          summary=f"AI {feature} suggestion #{s.id} generated ({nar.provider})",
          details={"suggestion_id": s.id, "evidence_count": len(evidence)})
    db.commit()
    return s


def suggestion_out(s: AISuggestion) -> dict:
    return {"id": s.id, "feature": s.feature, "subject_type": s.subject_type, "subject_id": s.subject_id,
            "provider": s.provider, "model": s.model, "status": s.status, "output": s.output,
            "final_output": s.final_output, "decision_comment": s.decision_comment, "duration_ms": s.duration_ms,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "decided_at": s.decided_at.isoformat() if s.decided_at else None,
            "created_by_id": s.created_by_id, "decided_by_id": s.decided_by_id}


def can_view(db: Session, p: Principal, s: AISuggestion) -> bool:
    if s.created_by_id == p.id:
        return True
    viewer = VIEWERS.get(s.feature)
    return bool(viewer and viewer(p, s, db))


def decide(db: Session, p: Principal, s: AISuggestion, decision: str, edited: dict | None, comment: str | None) -> AISuggestion:
    if s.status != "PENDING":
        raise conflict("This suggestion has already been decided")
    perms, applier = APPLIERS.get(s.feature, ((), None))
    if perms and not p.has_any(*perms):
        raise forbidden("You are not allowed to decide on this suggestion")
    if not can_view(db, p, s):
        raise forbidden()
    if decision not in ("ACCEPT", "EDIT", "REJECT"):
        raise bad_request("decision must be ACCEPT, EDIT or REJECT")
    if decision == "EDIT" and not edited:
        raise bad_request("Edited content required for EDIT")
    if decision == "REJECT" and not (comment and comment.strip()):
        raise bad_request("Please give a reason when rejecting a suggestion")
    final = None
    if decision != "REJECT":
        final = edited if decision == "EDIT" else s.output.get("structured", {}) | {"narrative": s.output.get("narrative")}
        if applier:
            applier(db, p, s, final)
    s.status = {"ACCEPT": "ACCEPTED", "EDIT": "EDITED", "REJECT": "REJECTED"}[decision]
    s.final_output, s.decision_comment = final, comment
    s.decided_by_id, s.decided_at = p.id, datetime.now(UTC)
    audit(db, user=p, action="AI_DECISION", entity_type=s.subject_type, entity_id=s.subject_id,
          summary=f"AI {s.feature} suggestion #{s.id} {s.status.lower()}", details={"comment": comment})
    db.commit()
    return s
