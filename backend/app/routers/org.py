"""Organisation structure + employee directory/management (PDF p13 Module 2)."""
from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.audit.service import audit, diff
from app.auth.deps import get_principal
from app.core.db import get_db
from app.core.errors import bad_request, conflict, forbidden
from app.models import Employee, Entity, Function, JobLevel
from app.policy.principal import Principal
from app.services.common import get_or_404, iso

router = APIRouter(prefix="/api", tags=["organisation"])


@router.get("/org/entities")
def entities(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    if not p.has_any("org.view", "card.own", "assessment.upload"):
        raise forbidden()
    rows = db.execute(select(Entity).order_by(Entity.name)).scalars()
    return [{"id": e.id, "code": e.code, "name": e.name, "data_owner_user_id": e.data_owner_user_id} for e in rows]


@router.get("/org/functions")
def functions(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    if not p.has_any("org.view", "card.own", "assessment.upload"):
        raise forbidden()
    return [{"id": f.id, "code": f.code, "name": f.name} for f in db.execute(select(Function).order_by(Function.name)).scalars()]


@router.get("/org/levels")
def levels(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    if not p.has_any("org.view", "card.own", "assessment.upload"):
        raise forbidden()
    return [{"id": lv.id, "code": lv.code, "name": lv.name, "rank": lv.rank}
            for lv in db.execute(select(JobLevel).order_by(JobLevel.rank)).scalars()]


def directory_row(e: Employee, can_card: bool) -> dict:
    return {
        "id": e.id, "employee_no": e.employee_no, "full_name": e.full_name, "job_title": e.job_title,
        "grade": e.grade, "entity": {"id": e.entity_id, "name": e.entity.name},
        "function": {"id": e.function_id, "name": e.function.name},
        "level": {"id": e.level_id, "code": e.level.code, "name": e.level.name},
        "location": e.location, "manager_id": e.manager_id, "is_active": e.is_active, "can_view_card": can_card,
    }


@router.get("/employees")
def list_employees(
    p: Principal = Depends(get_principal), db: Session = Depends(get_db),
    q: str | None = Query(None, max_length=100), entity_id: int | None = None, function_id: int | None = None,
    level_id: int | None = None, manager_id: int | None = None, scope: str = Query("directory", pattern="^(directory|cards)$"),
    include_inactive: bool = False, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=200),
):
    """Directory = basic, non-sensitive fields for anyone with directory.view.
    scope=cards restricts to employees whose talent card the caller may open."""
    card_scope = p.scope("card.view")
    if scope == "cards":
        if card_scope is None:
            raise forbidden()
    elif not p.has("directory.view"):
        raise forbidden()
    stmt = select(Employee)
    if scope == "cards":
        stmt = stmt.where(card_scope.filter(Employee.entity_id, Employee.id))
    if not include_inactive:
        stmt = stmt.where(Employee.is_active.is_(True))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Employee.full_name.ilike(like), Employee.job_title.ilike(like), Employee.employee_no.ilike(like)))
    for col, val in ((Employee.entity_id, entity_id), (Employee.function_id, function_id),
                     (Employee.level_id, level_id), (Employee.manager_id, manager_id)):
        if val is not None:
            stmt = stmt.where(col == val)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(Employee.full_name).offset((page - 1) * page_size).limit(page_size)).unique().scalars().all()
    return {"total": total, "page": page, "page_size": page_size,
            "items": [directory_row(e, bool(card_scope and card_scope.allows(e.entity_id, e.id))) for e in rows]}


class EmployeeIn(BaseModel):
    employee_no: str = Field(min_length=2, max_length=20)
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    job_title: str = Field(min_length=2, max_length=160)
    grade: str = Field(min_length=1, max_length=10)
    entity_id: int
    function_id: int
    level_id: int
    manager_id: int | None = None
    location: str = Field(min_length=2, max_length=80)
    hire_date: date
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, pattern="^(F|M)$")
    nationality_group: str | None = Field(default=None, max_length=40)
    retention_risk: str = Field(default="LOW", pattern="^(LOW|MEDIUM|HIGH)$")
    is_active: bool = True


def employee_master(e: Employee) -> dict:
    return directory_row(e, True) | {
        "first_name": e.first_name, "last_name": e.last_name, "email": e.email, "hire_date": iso(e.hire_date),
        "date_of_birth": iso(e.date_of_birth), "gender": e.gender, "nationality_group": e.nationality_group,
        "retention_risk": e.retention_risk}


def _validate_refs(db: Session, body: EmployeeIn, self_id: int | None = None) -> None:
    for model, val, name in ((Entity, body.entity_id, "entity"), (Function, body.function_id, "function"),
                             (JobLevel, body.level_id, "level")):
        if db.get(model, val) is None:
            raise bad_request(f"Unknown {name}")
    if body.manager_id is not None:
        if body.manager_id == self_id:
            raise bad_request("Employee cannot be their own manager")
        if db.get(Employee, body.manager_id) is None:
            raise bad_request("Unknown manager")
    if body.hire_date > date.today():
        raise bad_request("Hire date cannot be in the future")


@router.post("/employees", status_code=201)
def create_employee(body: EmployeeIn, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    s = p.require("import.run")  # HR master data maintenance = HR data import permission (PDF p4)
    if not s.allows(body.entity_id):
        raise forbidden("You can only add employees to your own entity")
    _validate_refs(db, body)
    if db.scalar(select(Employee.id).where(or_(Employee.employee_no == body.employee_no,
                                               func.lower(Employee.email) == body.email.lower()))):
        raise conflict("Employee number or email already exists")
    e = Employee(**body.model_dump(), full_name=f"{body.first_name} {body.last_name}", created_by_id=p.id)
    e.email = body.email.lower()
    db.add(e)
    db.flush()
    audit(db, user=p, action="CREATE", entity_type="employee", entity_id=e.id, request=request,
          summary=f"Created employee {e.employee_no}")
    db.commit()
    db.refresh(e)
    return employee_master(e)


@router.get("/employees/{employee_id}/master")
def get_employee_master(employee_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    e = get_or_404(db, Employee, employee_id, "Employee")
    s = p.scope_any("import.run", "card.view")
    if s is None or not s.allows(e.entity_id, e.id):
        raise forbidden()
    return employee_master(e)


@router.put("/employees/{employee_id}")
def update_employee(employee_id: int, body: EmployeeIn, request: Request, p: Principal = Depends(get_principal),
                    db: Session = Depends(get_db)):
    s = p.require("import.run")
    e = get_or_404(db, Employee, employee_id, "Employee")
    if not (s.allows(e.entity_id) and s.allows(body.entity_id)):
        raise forbidden("Employee is outside your entity")
    _validate_refs(db, body, self_id=e.id)
    clash = db.scalar(select(Employee.id).where(Employee.id != e.id, or_(
        Employee.employee_no == body.employee_no, func.lower(Employee.email) == body.email.lower())))
    if clash:
        raise conflict("Employee number or email already exists")
    before = employee_master(e)
    for k, v in body.model_dump().items():
        setattr(e, k, v)
    e.email, e.full_name, e.updated_by_id = body.email.lower(), f"{body.first_name} {body.last_name}", p.id
    db.flush()
    db.refresh(e)
    after = employee_master(e)
    audit(db, user=p, action="UPDATE", entity_type="employee", entity_id=e.id, request=request,
          summary=f"Updated employee {e.employee_no}",
          details={k: v for k, v in diff(before, after).items() if k not in ("entity", "function", "level")})
    db.commit()
    return after
