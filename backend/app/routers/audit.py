from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.deps import get_principal
from app.core.db import get_db
from app.models import AuditLog
from app.policy.principal import Principal

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("")
def list_audit(p: Principal = Depends(get_principal), db: Session = Depends(get_db),
               action: str | None = None, entity_type: str | None = None, entity_id: str | None = None,
               user_id: int | None = None, since: datetime | None = None, q: str | None = Query(None, max_length=100),
               page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200)):
    p.require("audit.view")
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if user_id:
        stmt = stmt.where(AuditLog.user_id == user_id)
    if since:
        stmt = stmt.where(AuditLog.at >= since)
    if q:
        stmt = stmt.where(AuditLog.summary.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size)).scalars()
    return {"total": total, "page": page, "page_size": page_size, "items": [
        {"id": r.id, "at": r.at.isoformat(), "user_id": r.user_id, "user_email": r.user_email, "action": r.action,
         "entity_type": r.entity_type, "entity_id": r.entity_id, "summary": r.summary, "details": r.details}
        for r in rows]}
