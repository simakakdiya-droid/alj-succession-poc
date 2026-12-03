"""Small helpers that apply principal scopes to individual records."""
from app.core.errors import forbidden
from app.models import CriticalRole, Employee
from app.policy.principal import Principal


def role_allowed(p: Principal, perm: str, role: CriticalRole) -> bool:
    s = p.scope(perm)
    return bool(s and s.allows(role.entity_id, role.incumbent_employee_id))


def require_role(p: Principal, perm: str, role: CriticalRole) -> None:
    if not role_allowed(p, perm, role):
        raise forbidden()


def employee_allowed(p: Principal, perm: str, e: Employee) -> bool:
    s = p.scope(perm)
    return bool(s and s.allows(e.entity_id, e.id))


def require_employee(p: Principal, perm: str, e: Employee) -> None:
    if not employee_allowed(p, perm, e):
        raise forbidden()


def any_role_perm(p: Principal, role: CriticalRole, *perms: str) -> str | None:
    for perm in perms:
        if role_allowed(p, perm, role):
            return perm
    return None
