from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.audit.service import audit
from app.auth.deps import get_principal
from app.auth.provider import get_auth_provider
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import create_access_token
from app.policy.principal import Principal

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=1, max_length=200)


def me_payload(p: Principal) -> dict:
    u = p.user
    return {
        "id": u.id, "email": u.email, "full_name": u.full_name, "employee_id": u.employee_id,
        "roles": p.roles, "entity_ids": sorted(p.entity_ids), "permissions": p.permissions,
    }


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = get_auth_provider().authenticate(db, body.email, body.password)
    if user is None:
        audit(db, action="LOGIN_FAILED", entity_type="auth", summary=f"Failed login for {body.email[:80]}",
              request=request, commit=True)
        raise AppError(401, "invalid_credentials", "Invalid email or password")
    token, exp = create_access_token(user.id, user.token_version)
    s = get_settings()
    response.set_cookie(s.cookie_name, token, httponly=True, secure=s.cookie_secure, samesite="lax",
                        max_age=s.jwt_expire_minutes * 60, path="/")
    audit(db, user=user, action="LOGIN", entity_type="auth", entity_id=user.id, summary="User logged in",
          request=request, commit=True)
    p = Principal.load(db, user)
    return {"access_token": token, "token_type": "bearer", "expires_at": exp.isoformat(), "user": me_payload(p)}


@router.post("/logout")
def logout(request: Request, response: Response, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.user.token_version += 1  # revokes all outstanding tokens for this user
    audit(db, user=p, action="LOGOUT", entity_type="auth", entity_id=p.id, summary="User logged out", request=request)
    db.commit()
    response.delete_cookie(get_settings().cookie_name, path="/")
    return {"ok": True}


@router.get("/me")
def me(p: Principal = Depends(get_principal)):
    return me_payload(p)
