"""Generic AI suggestion endpoints: view and decide (Accept / Edit / Reject)."""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.provider import get_ai_provider
from app.ai.service import can_view, decide, suggestion_out
from app.auth.deps import get_principal
from app.core.db import get_db
from app.core.errors import forbidden
from app.models import AISuggestion
from app.policy.principal import Principal
from app.services.common import get_or_404

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.get("/provider")
def provider_info(p: Principal = Depends(get_principal)):
    prov = get_ai_provider()
    return {"provider": prov.name, "is_llm": prov.name != "local-deterministic",
            "label": "Local demo AI — rule-based, not an LLM" if prov.name == "local-deterministic" else "Amazon Bedrock"}


@router.get("/suggestions/{sid}")
def get_suggestion(sid: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    s = get_or_404(db, AISuggestion, sid, "Suggestion")
    if not can_view(db, p, s):
        raise forbidden()
    return suggestion_out(s)


@router.get("/suggestions")
def list_suggestions(p: Principal = Depends(get_principal), db: Session = Depends(get_db),
                     subject_type: str | None = None, subject_id: int | None = None, feature: str | None = None,
                     limit: int = Query(20, ge=1, le=100)):
    stmt = select(AISuggestion)
    if subject_type:
        stmt = stmt.where(AISuggestion.subject_type == subject_type)
    if subject_id is not None:
        stmt = stmt.where(AISuggestion.subject_id == subject_id)
    if feature:
        stmt = stmt.where(AISuggestion.feature == feature)
    rows = db.execute(stmt.order_by(AISuggestion.id.desc()).limit(limit * 3)).scalars().all()
    return [suggestion_out(s) for s in rows if can_view(db, p, s)][:limit]


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(ACCEPT|EDIT|REJECT)$")
    edited_output: dict | None = None
    comment: str | None = Field(default=None, max_length=2000)


@router.post("/suggestions/{sid}/decision")
def decide_suggestion(sid: int, body: DecisionIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    s = get_or_404(db, AISuggestion, sid, "Suggestion")
    return suggestion_out(decide(db, p, s, body.decision, body.edited_output, body.comment))


@router.get("/usage")
def usage(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    """AI usefulness metric (PDF §9): share of suggestions accepted or edited."""
    if not p.has_any("analytics.view", "audit.view"):
        raise forbidden()
    rows = db.execute(select(AISuggestion.feature, AISuggestion.status, func.count(), func.avg(AISuggestion.duration_ms))
                      .group_by(AISuggestion.feature, AISuggestion.status)).all()
    by: dict[str, dict] = {}
    for feature, status, n, avg_ms in rows:
        d = by.setdefault(feature, {"feature": feature, "PENDING": 0, "ACCEPTED": 0, "EDITED": 0, "REJECTED": 0, "avg_ms": 0})
        d[status] = n
        d["avg_ms"] = max(d["avg_ms"], int(avg_ms or 0))
    for d in by.values():
        decided = d["ACCEPTED"] + d["EDITED"] + d["REJECTED"]
        d["decided"] = decided
        d["useful_rate"] = round((d["ACCEPTED"] + d["EDITED"]) / decided, 3) if decided else None
    return sorted(by.values(), key=lambda d: d["feature"])
