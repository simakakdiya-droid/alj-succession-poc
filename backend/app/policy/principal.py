"""Authenticated principal with permission scopes resolved from role_permissions.

Every data-access path calls `principal.scope(perm)` and applies the returned
ScopeSet as a SQL filter — this is the single enforcement point for role- and
entity-based access (PDF §2, Brief §2). The AI context builder uses the same path.
"""
from dataclasses import dataclass, field
from functools import cached_property

from sqlalchemy import ColumnElement, false, or_, select, text, true
from sqlalchemy.orm import Session

from app.core.errors import forbidden
from app.models import AssessorAssignment, RolePermission, User


@dataclass(frozen=True)
class ScopeSet:
    all: bool = False
    entity_ids: frozenset[int] = frozenset()
    employee_ids: frozenset[int] = frozenset()

    def allows(self, entity_id: int | None, employee_id: int | None = None) -> bool:
        if self.all:
            return True
        if entity_id is not None and entity_id in self.entity_ids:
            return True
        return employee_id is not None and employee_id in self.employee_ids

    def filter(self, entity_col, employee_col=None) -> ColumnElement[bool]:
        """SQL condition restricting rows to this scope."""
        if self.all:
            return true()
        conds = []
        if self.entity_ids:
            conds.append(entity_col.in_(self.entity_ids))
        if employee_col is not None and self.employee_ids:
            conds.append(employee_col.in_(self.employee_ids))
        return or_(*conds) if conds else false()

    def merge(self, other: "ScopeSet") -> "ScopeSet":
        return ScopeSet(self.all or other.all, self.entity_ids | other.entity_ids, self.employee_ids | other.employee_ids)


@dataclass
class Principal:
    user: User
    db: Session
    _perm_scopes: dict[str, set[str]] = field(default_factory=dict)

    @classmethod
    def load(cls, db: Session, user: User) -> "Principal":
        role_codes = [r.role_code for r in user.roles]
        rows = db.execute(select(RolePermission).where(RolePermission.role_code.in_(role_codes))).scalars().all()
        perm_scopes: dict[str, set[str]] = {}
        for r in rows:
            perm_scopes.setdefault(r.permission, set()).add(r.scope)
        return cls(user=user, db=db, _perm_scopes=perm_scopes)

    # ---- identity
    @property
    def id(self) -> int:
        return self.user.id

    @property
    def roles(self) -> list[str]:
        return sorted(r.role_code for r in self.user.roles)

    @property
    def employee_id(self) -> int | None:
        return self.user.employee_id

    @cached_property
    def entity_ids(self) -> frozenset[int]:
        return frozenset(e.entity_id for e in self.user.entities)

    @cached_property
    def team_ids(self) -> frozenset[int]:
        if not self.employee_id:
            return frozenset()
        rows = self.db.execute(text("""
            WITH RECURSIVE team AS (
              SELECT id FROM employees WHERE manager_id = :me
              UNION SELECT e.id FROM employees e JOIN team t ON e.manager_id = t.id
            ) SELECT id FROM team"""), {"me": self.employee_id}).scalars().all()
        return frozenset(rows)

    @cached_property
    def assigned_ids(self) -> frozenset[int]:
        rows = self.db.execute(select(AssessorAssignment.employee_id).where(AssessorAssignment.user_id == self.id)).scalars().all()
        return frozenset(rows)

    # ---- permissions
    @property
    def permissions(self) -> list[str]:
        return sorted(self._perm_scopes)

    def has(self, perm: str) -> bool:
        return perm in self._perm_scopes

    def has_any(self, *perms: str) -> bool:
        return any(p in self._perm_scopes for p in perms)

    def require(self, perm: str) -> "ScopeSet":
        s = self.scope(perm)
        if s is None:
            raise forbidden()
        return s

    def scope(self, perm: str) -> ScopeSet | None:
        scopes = self._perm_scopes.get(perm)
        if not scopes:
            return None
        result = ScopeSet()
        for sc in scopes:
            result = result.merge(self._resolve(sc))
        return result

    def scope_any(self, *perms: str) -> ScopeSet | None:
        result: ScopeSet | None = None
        for p in perms:
            s = self.scope(p)
            if s is not None:
                result = s if result is None else result.merge(s)
        return result

    def _resolve(self, sc: str) -> ScopeSet:
        own = frozenset([self.employee_id]) if self.employee_id else frozenset()
        match sc:
            case "GLOBAL":
                return ScopeSet(all=True)
            case "ENTITY":
                return ScopeSet(entity_ids=self.entity_ids)
            case "TEAM":
                return ScopeSet(employee_ids=self.team_ids)
            case "TEAM_SELF":
                return ScopeSet(employee_ids=self.team_ids | own)
            case "OWN":
                return ScopeSet(employee_ids=own)
            case "ASSIGNED":
                return ScopeSet(employee_ids=self.assigned_ids)
        return ScopeSet()
