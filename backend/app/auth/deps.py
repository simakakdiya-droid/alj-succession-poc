"""Request dependencies: current principal, CSRF guard."""
import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import decode_access_token
from app.models import User
from app.policy.principal import Principal

UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


def _unauth(msg: str = "Not authenticated") -> HTTPException:
    return HTTPException(status_code=401, detail=msg, headers={"WWW-Authenticate": "Bearer"})


def get_principal(request: Request, db: Session = Depends(get_db)) -> Principal:
    s = get_settings()
    token, via_cookie = None, False
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        token = auth[7:].strip()
    elif request.cookies.get(s.cookie_name):
        token, via_cookie = request.cookies[s.cookie_name], True
    if not token:
        raise _unauth()
    # CSRF: cookie-authenticated state changes must carry a custom header that
    # cross-site forms cannot set (cookie is also SameSite=Lax).
    if via_cookie and request.method in UNSAFE and request.headers.get("x-requested-with") != "fetch":
        raise HTTPException(status_code=403, detail="Missing CSRF header")
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise _unauth("Session expired")
    except jwt.PyJWTError:
        raise _unauth("Invalid token")
    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active or payload.get("tv") != user.token_version:
        raise _unauth("Session no longer valid")
    principal = Principal.load(db, user)
    request.state.principal = principal
    return principal
