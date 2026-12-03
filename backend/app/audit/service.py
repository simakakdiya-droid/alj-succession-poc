"""Audit logging — who viewed or changed what, and when (PDF p2, p12).

Writes go through `audit()` in the same transaction as the business change so a
change cannot commit without its audit row. View events commit immediately.
Sensitive values (passwords, tokens) are never included in details.
"""
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import AuditLog

REDACT = {"password", "password_hash", "token", "secret"}


def _clean(details: dict | None) -> dict | None:
    if not details:
        return details
    return {k: ("***" if k.lower() in REDACT else v) for k, v in details.items()}


def audit(db: Session, *, user=None, action: str, entity_type: str, entity_id: Any = None,
          summary: str, details: dict | None = None, request: Request | None = None, commit: bool = False) -> None:
    u = getattr(user, "user", user)  # accept Principal or User
    db.add(AuditLog(
        user_id=getattr(u, "id", None), user_email=getattr(u, "email", None), action=action,
        entity_type=entity_type, entity_id=None if entity_id is None else str(entity_id),
        summary=summary[:300], details=_clean(details),
        ip=(request.client.host if request and request.client else None),
    ))
    if commit:
        db.commit()


def audit_view(db: Session, principal, entity_type: str, entity_id: Any, summary: str) -> None:
    audit(db, user=principal, action="VIEW", entity_type=entity_type, entity_id=entity_id, summary=summary, commit=True)


def diff(before: dict, after: dict) -> dict:
    return {k: {"from": before.get(k), "to": v} for k, v in after.items() if before.get(k) != v}
