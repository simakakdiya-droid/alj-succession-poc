"""Administration: users, roles, permissions, entities, settings (PDF p3, p13)."""
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.audit.service import audit
from app.auth.deps import get_principal
from app.core.db import get_db
from app.core.errors import bad_request, conflict, not_found
from app.core.security import hash_password
from app.models import (
    SCOPES, AppSetting, AssessorAssignment, Employee, Entity, Role, RolePermission, User, UserEntity, UserRole,
)
from app.policy.matrix import ALL_PERMISSIONS
from app.policy.principal import Principal
from app.services.common import get_or_404
from app.services.settings_service import DEFAULT_SETTINGS

router = APIRouter(prefix="/api/admin", tags=["admin"])


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "is_active": u.is_active,
            "employee_id": u.employee_id, "roles": sorted(r.role_code for r in u.roles),
            "entity_ids": sorted(e.entity_id for e in u.entities),
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None}


class UserIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str | None = Field(default=None, min_length=10, max_length=200)
    roles: list[str] = Field(min_length=1)
    entity_ids: list[int] = []
    employee_id: int | None = None
    is_active: bool = True
    assigned_employee_ids: list[int] = []


def _apply_user(db: Session, u: User, body: UserIn) -> None:
    valid_roles = set(db.execute(select(Role.code)).scalars())
    bad = set(body.roles) - valid_roles
    if bad:
        raise bad_request(f"Unknown roles: {sorted(bad)}")
    if body.entity_ids:
        n = db.scalar(select(func.count()).select_from(Entity).where(Entity.id.in_(body.entity_ids)))
        if n != len(set(body.entity_ids)):
            raise bad_request("Unknown entity id")
    if body.employee_id is not None and db.get(Employee, body.employee_id) is None:
        raise bad_request("Unknown employee id")
    u.email, u.full_name, u.is_active, u.employee_id = body.email.lower(), body.full_name, body.is_active, body.employee_id
    u.roles = [UserRole(role_code=r) for r in sorted(set(body.roles))]
    u.entities = [UserEntity(entity_id=e) for e in sorted(set(body.entity_ids))]


@router.get("/users")
def list_users(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("users.view")
    users = db.execute(select(User).order_by(User.full_name)).scalars().all()
    return [user_out(u) for u in users]


@router.post("/users", status_code=201)
def create_user(body: UserIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("users.manage")
    if not body.password:
        raise bad_request("Password required for new local user")
    if db.scalar(select(User.id).where(func.lower(User.email) == body.email.lower())):
        raise conflict("A user with this email already exists")
    u = User(password_hash=hash_password(body.password), created_by_id=p.id)
    _apply_user(db, u, body)
    db.add(u)
    db.flush()
    _sync_assignments(db, u, body.assigned_employee_ids)
    audit(db, user=p, action="CREATE", entity_type="user", entity_id=u.id, request=request,
          summary=f"Created user {u.email}", details={"roles": body.roles, "entity_ids": body.entity_ids})
    db.commit()
    return user_out(u)


@router.put("/users/{user_id}")
def update_user(user_id: int, body: UserIn, request: Request, p: Principal = Depends(get_principal),
                db: Session = Depends(get_db)):
    p.require("users.manage")
    u = get_or_404(db, User, user_id, "User")
    clash = db.scalar(select(User.id).where(func.lower(User.email) == body.email.lower(), User.id != user_id))
    if clash:
        raise conflict("A user with this email already exists")
    before = user_out(u)
    _apply_user(db, u, body)
    if body.password:
        u.password_hash = hash_password(body.password)
        u.token_version += 1
    if not body.is_active:
        u.token_version += 1
    u.updated_by_id = p.id
    _sync_assignments(db, u, body.assigned_employee_ids)
    db.flush()
    audit(db, user=p, action="UPDATE", entity_type="user", entity_id=u.id, request=request,
          summary=f"Updated user {u.email}", details={"before": before, "after": user_out(u),
                                                     "password_changed": bool(body.password)})
    db.commit()
    return user_out(u)


def _sync_assignments(db: Session, u: User, employee_ids: list[int]) -> None:
    if not any(r.role_code == "ASSESSOR" for r in u.roles):
        employee_ids = []
    db.execute(delete(AssessorAssignment).where(AssessorAssignment.user_id == u.id))
    for eid in sorted(set(employee_ids)):
        db.add(AssessorAssignment(user_id=u.id, employee_id=eid))


@router.get("/users/{user_id}/assignments")
def user_assignments(user_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("users.view")
    return db.execute(select(AssessorAssignment.employee_id).where(AssessorAssignment.user_id == user_id)).scalars().all()


@router.get("/roles")
def list_roles(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("users.view")
    roles = db.execute(select(Role)).scalars().all()
    perms = db.execute(select(RolePermission)).scalars().all()
    by_role: dict[str, dict[str, str]] = {}
    for rp in perms:
        by_role.setdefault(rp.role_code, {})[rp.permission] = rp.scope
    return {"roles": [{"code": r.code, "name": r.name, "description": r.description, "default_scope": r.default_scope,
                       "permissions": by_role.get(r.code, {})} for r in roles],
            "all_permissions": ALL_PERMISSIONS, "scopes": list(SCOPES)}


class PermIn(BaseModel):
    scope: str | None  # None = revoke


@router.put("/roles/{role_code}/permissions/{permission}")
def set_permission(role_code: str, permission: str, body: PermIn, request: Request,
                   p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("users.manage")
    if db.get(Role, role_code) is None:
        raise not_found("Role")
    if permission not in ALL_PERMISSIONS:
        raise bad_request("Unknown permission")
    if role_code == "ADMIN" and permission in ("users.manage", "users.view") and body.scope is None:
        raise bad_request("Cannot remove user management from the Administrator role (lock-out protection)")
    row = db.get(RolePermission, (role_code, permission))
    before = row.scope if row else None
    if body.scope is None:
        if row:
            db.delete(row)
    else:
        if body.scope not in SCOPES:
            raise bad_request("Unknown scope")
        if row:
            row.scope = body.scope
        else:
            db.add(RolePermission(role_code=role_code, permission=permission, scope=body.scope))
    audit(db, user=p, action="UPDATE", entity_type="role_permission", entity_id=f"{role_code}:{permission}",
          request=request, summary=f"Permission {permission} for {role_code}: {before} -> {body.scope}")
    db.commit()
    return {"role": role_code, "permission": permission, "scope": body.scope}


# ---------------------------------------------------------------- settings
@router.get("/settings")
def list_settings(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("settings.view")
    rows = {r.key: r for r in db.execute(select(AppSetting)).scalars()}
    out = []
    for key, (default, desc) in DEFAULT_SETTINGS.items():
        r = rows.get(key)
        out.append({"key": key, "value": r.value if r else default, "description": desc,
                    "updated_at": r.updated_at.isoformat() if r else None})
    return out


class SettingIn(BaseModel):
    value: dict


@router.put("/settings/{key}")
def update_setting(key: str, body: SettingIn, request: Request, p: Principal = Depends(get_principal),
                   db: Session = Depends(get_db)):
    p.require("settings.manage")
    if key not in DEFAULT_SETTINGS:
        raise not_found("Setting")
    default = DEFAULT_SETTINGS[key][0]
    missing = set(default) - set(body.value)
    if missing:
        raise bad_request(f"Setting is missing keys: {sorted(missing)}")
    row = db.get(AppSetting, key)
    before = row.value if row else default
    if row:
        row.value, row.updated_by_id = body.value, p.id
    else:
        db.add(AppSetting(key=key, value=body.value, description=DEFAULT_SETTINGS[key][1], created_by_id=p.id))
    audit(db, user=p, action="UPDATE", entity_type="setting", entity_id=key, request=request,
          summary=f"Updated setting {key}", details={"before": before, "after": body.value})
    db.commit()
    return {"key": key, "value": body.value}


# ---------------------------------------------------------------- entities
class EntityIn(BaseModel):
    code: str = Field(min_length=2, max_length=20)
    name: str = Field(min_length=2, max_length=120)
    data_owner_user_id: int | None = None


@router.post("/entities", status_code=201)
def create_entity(body: EntityIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    p.require("settings.manage")
    if db.scalar(select(Entity.id).where((Entity.code == body.code) | (Entity.name == body.name))):
        raise conflict("Entity code or name already exists")
    e = Entity(code=body.code.upper(), name=body.name, data_owner_user_id=body.data_owner_user_id, created_by_id=p.id)
    db.add(e)
    db.flush()
    audit(db, user=p, action="CREATE", entity_type="entity", entity_id=e.id, request=request, summary=f"Created entity {e.name}")
    db.commit()
    return {"id": e.id, "code": e.code, "name": e.name, "data_owner_user_id": e.data_owner_user_id}


@router.put("/entities/{entity_id}")
def update_entity(entity_id: int, body: EntityIn, request: Request, p: Principal = Depends(get_principal),
                  db: Session = Depends(get_db)):
    p.require("settings.manage")
    e = db.get(Entity, entity_id)
    if e is None:
        raise not_found("Entity")
    e.code, e.name, e.data_owner_user_id, e.updated_by_id = body.code.upper(), body.name, body.data_owner_user_id, p.id
    audit(db, user=p, action="UPDATE", entity_type="entity", entity_id=e.id, request=request, summary=f"Updated entity {e.name}")
    db.commit()
    return {"id": e.id, "code": e.code, "name": e.name, "data_owner_user_id": e.data_owner_user_id}
