"""Authentication provider abstraction.

LocalAuthProvider: email + bcrypt password (POC test logins, PDF p13).
Future: CognitoAuthProvider validating Cognito/ALJ SSO (Entra ID) tokens and mapping
groups/claims to roles + entities. Authorization (policy/) is independent of this.
"""
from datetime import UTC, datetime, timedelta
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models import User

MAX_FAILED = 5
LOCK_MINUTES = 15


class AuthProvider(Protocol):
    name: str

    def authenticate(self, db: Session, username: str, secret: str) -> User | None: ...


class LocalAuthProvider:
    name = "local"

    def authenticate(self, db: Session, username: str, secret: str) -> User | None:
        user = db.execute(select(User).where(func.lower(User.email) == username.lower().strip())).scalar_one_or_none()
        now = datetime.now(UTC)
        if user is None or not user.is_active:
            verify_password(secret, "$2b$12$" + "x" * 53)  # equalise timing
            return None
        if user.locked_until and user.locked_until > now:
            return None
        if not verify_password(secret, user.password_hash):
            user.failed_logins += 1
            if user.failed_logins >= MAX_FAILED:
                user.locked_until = now + timedelta(minutes=LOCK_MINUTES)
                user.failed_logins = 0
            db.commit()
            return None
        user.failed_logins = 0
        user.locked_until = None
        user.last_login_at = now
        db.commit()
        return user


def get_auth_provider() -> AuthProvider:
    return LocalAuthProvider()
