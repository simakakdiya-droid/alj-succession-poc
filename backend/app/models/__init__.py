"""SQLAlchemy ORM models — single module so Alembic sees everything.

Conventions: integer PKs, created/updated audit columns, string enums guarded by
CHECK constraints, FK indexes. See docs/database/DATABASE_DESIGN.md.
"""
from datetime import date, datetime

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer,
    Numeric, String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN (" + ",".join(f"'{v}'" for v in values) + ")"


class Audited:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_by_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_by_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


# ---------------------------------------------------------------- constants
ROLES = ("ADMIN", "PROG_OWNER", "TALENT_LEAD", "HRBP", "EXEC", "LINE_MGR", "EMPLOYEE", "ASSESSOR")
SCOPES = ("GLOBAL", "ENTITY", "TEAM", "TEAM_SELF", "OWN", "ASSIGNED")
READINESS = ("READY_NOW", "READY_SOON", "READY_LATER")
LMH = ("LOW", "MEDIUM", "HIGH")
ROLE_STATUS = ("DRAFT", "PROPOSED", "APPROVED", "RETURNED", "RETIRED")
SLATE_STATUS = ("DRAFT", "SUBMITTED", "REVIEWED", "APPROVED", "RETURNED")
CYCLE_STATUS = ("DRAFT", "OPEN", "CALIBRATION", "SIGNED_OFF", "CLOSED")
PLACEMENT_STATUS = ("PROPOSED", "CALIBRATED", "FINAL")
B3_TYPES = ("BUILD", "BUY", "BORROW")
B3_STATUS = ("PROPOSED", "APPROVED", "IN_PROGRESS", "DONE", "CANCELLED", "RETURNED")
IDP_STATUS = ("DRAFT", "AGREED", "ACTIVE", "COMPLETED", "CANCELLED")
IDP_CATEGORY = ("EXPERIENCE", "EXPOSURE", "EDUCATION")
ACTIVITY_STATUS = ("NOT_STARTED", "IN_PROGRESS", "DONE", "CANCELLED")
AI_STATUS = ("PENDING", "ACCEPTED", "EDITED", "REJECTED")
EVIDENCE_TYPES = ("PERFORMANCE", "POTENTIAL", "ASSESSMENT", "EXPERIENCE", "NOTE", "FILE", "NINE_BOX")


# ---------------------------------------------------------------- organisation
class Entity(Base, Audited):
    __tablename__ = "entities"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    data_owner_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", use_alter=True), nullable=True)


class Function(Base, Audited):
    __tablename__ = "functions"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)


class JobLevel(Base, Audited):
    __tablename__ = "job_levels"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(10), unique=True)  # L1..L5
    name: Mapped[str] = mapped_column(String(120))
    rank: Mapped[int] = mapped_column(Integer)  # 1 = most senior


class Employee(Base, Audited):
    __tablename__ = "employees"
    __table_args__ = (
        CheckConstraint(_in("retention_risk", LMH), name="ck_emp_retention"),
        CheckConstraint("gender IN ('F','M')", name="ck_emp_gender"),
        Index("ix_emp_name_trgm", "full_name", postgresql_using="gin", postgresql_ops={"full_name": "gin_trgm_ops"}),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_no: Mapped[str] = mapped_column(String(20), unique=True)
    first_name: Mapped[str] = mapped_column(String(80))
    last_name: Mapped[str] = mapped_column(String(80))
    full_name: Mapped[str] = mapped_column(String(170))
    email: Mapped[str] = mapped_column(String(160), unique=True)
    job_title: Mapped[str] = mapped_column(String(160))
    grade: Mapped[str] = mapped_column(String(10))
    entity_id: Mapped[int] = mapped_column(ForeignKey("entities.id"), index=True)
    function_id: Mapped[int] = mapped_column(ForeignKey("functions.id"), index=True)
    level_id: Mapped[int] = mapped_column(ForeignKey("job_levels.id"), index=True)
    manager_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), index=True, nullable=True)
    location: Mapped[str] = mapped_column(String(80))
    hire_date: Mapped[date] = mapped_column(Date)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(1), nullable=True)
    nationality_group: Mapped[str | None] = mapped_column(String(40), nullable=True)
    retention_risk: Mapped[str] = mapped_column(String(10), default="LOW")
    willing_to_relocate: Mapped[bool] = mapped_column(Boolean, default=False)
    mobility_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    career_aspirations: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    entity = relationship("Entity", lazy="joined")
    function = relationship("Function", lazy="joined")
    level = relationship("JobLevel", lazy="joined")
    manager = relationship("Employee", remote_side="Employee.id", lazy="select")


class EmployeeSkill(Base):
    __tablename__ = "employee_skills"
    __table_args__ = (UniqueConstraint("employee_id", "skill"), CheckConstraint("proficiency BETWEEN 1 AND 5"))
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), index=True)
    skill: Mapped[str] = mapped_column(String(80), index=True)
    proficiency: Mapped[int] = mapped_column(Integer)


class Experience(Base, Audited):
    __tablename__ = "experiences"
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    organisation: Mapped[str] = mapped_column(String(160))
    is_internal: Mapped[bool] = mapped_column(Boolean, default=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class PerformanceRecord(Base, Audited):
    __tablename__ = "performance_records"
    __table_args__ = (UniqueConstraint("employee_id", "year"), CheckConstraint("rating BETWEEN 1 AND 5"))
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), index=True)
    year: Mapped[int] = mapped_column(Integer)
    rating: Mapped[int] = mapped_column(Integer)
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)


class PotentialRecord(Base, Audited):
    __tablename__ = "potential_records"
    __table_args__ = (UniqueConstraint("employee_id", "year"), CheckConstraint(_in("potential", LMH)))
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), index=True)
    year: Mapped[int] = mapped_column(Integer)
    potential: Mapped[str] = mapped_column(String(10))
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)


# ---------------------------------------------------------------- identity & access
class User(Base, Audited):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(160), unique=True)
    full_name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), nullable=True, unique=True)
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    roles = relationship("UserRole", cascade="all, delete-orphan", lazy="selectin")
    entities = relationship("UserEntity", cascade="all, delete-orphan", lazy="selectin")


class Role(Base):
    __tablename__ = "roles"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text)
    default_scope: Mapped[str] = mapped_column(String(12))


class UserRole(Base):
    __tablename__ = "user_roles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role_code: Mapped[str] = mapped_column(ForeignKey("roles.code"), primary_key=True)


class UserEntity(Base):
    __tablename__ = "user_entities"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    entity_id: Mapped[int] = mapped_column(ForeignKey("entities.id"), primary_key=True)


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (CheckConstraint(_in("scope", SCOPES)),)
    role_code: Mapped[str] = mapped_column(ForeignKey("roles.code", ondelete="CASCADE"), primary_key=True)
    permission: Mapped[str] = mapped_column(String(60), primary_key=True)
    scope: Mapped[str] = mapped_column(String(12))


class AssessorAssignment(Base, Audited):
    __tablename__ = "assessor_assignments"
    __table_args__ = (UniqueConstraint("user_id", "employee_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), index=True)


class AppSetting(Base, Audited):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONB)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


# ---------------------------------------------------------------- critical roles & succession
class CriticalRole(Base, Audited):
    __tablename__ = "critical_roles"
    __table_args__ = (
        CheckConstraint(_in("status", ROLE_STATUS), name="ck_role_status"),
        CheckConstraint("strategic_importance BETWEEN 1 AND 5 AND business_impact BETWEEN 1 AND 5 "
                        "AND vacancy_risk BETWEEN 1 AND 5 AND continuity_need BETWEEN 1 AND 5", name="ck_role_scores"),
        CheckConstraint("risk_level IS NULL OR " + _in("risk_level", LMH), name="ck_role_risk"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    title: Mapped[str] = mapped_column(String(160))
    entity_id: Mapped[int] = mapped_column(ForeignKey("entities.id"), index=True)
    function_id: Mapped[int] = mapped_column(ForeignKey("functions.id"), index=True)
    level_id: Mapped[int] = mapped_column(ForeignKey("job_levels.id"), index=True)
    incumbent_employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), index=True, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    required_skills: Mapped[list] = mapped_column(JSONB, default=list)  # [{"skill":..., "level":1-5}]
    strategic_importance: Mapped[int] = mapped_column(Integer)
    business_impact: Mapped[int] = mapped_column(Integer)
    vacancy_risk: Mapped[int] = mapped_column(Integer)
    continuity_need: Mapped[int] = mapped_column(Integer)
    criticality_score: Mapped[float] = mapped_column(Numeric(3, 2))
    risk_level: Mapped[str | None] = mapped_column(String(10), nullable=True)  # human-confirmed
    risk_confirmed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    risk_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="DRAFT")
    proposed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    entity = relationship("Entity", lazy="joined")
    function = relationship("Function", lazy="joined")
    level = relationship("JobLevel", lazy="joined")
    incumbent = relationship("Employee", lazy="joined", foreign_keys=[incumbent_employee_id])


class SuccessionSlate(Base, Audited):
    __tablename__ = "succession_slates"
    __table_args__ = (CheckConstraint(_in("status", SLATE_STATUS)),)
    id: Mapped[int] = mapped_column(primary_key=True)
    critical_role_id: Mapped[int] = mapped_column(ForeignKey("critical_roles.id", ondelete="CASCADE"), unique=True)
    status: Mapped[str] = mapped_column(String(12), default="DRAFT")
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    entries = relationship("SlateEntry", cascade="all, delete-orphan", lazy="selectin", order_by="SlateEntry.rank")


class SlateEntry(Base, Audited):
    __tablename__ = "slate_entries"
    __table_args__ = (
        UniqueConstraint("slate_id", "employee_id"),
        CheckConstraint(_in("readiness", READINESS)),
        CheckConstraint("status IN ('PROPOSED','ACTIVE','REMOVED')"),
        Index("uq_one_backup_per_slate", "slate_id", unique=True,
              postgresql_where="is_emergency_backup AND status <> 'REMOVED'"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    slate_id: Mapped[int] = mapped_column(ForeignKey("succession_slates.id", ondelete="CASCADE"), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    readiness: Mapped[str] = mapped_column(String(12))
    is_emergency_backup: Mapped[bool] = mapped_column(Boolean, default=False)
    rank: Mapped[int] = mapped_column(Integer, default=1)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(10), default="PROPOSED")
    nominated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    employee = relationship("Employee", lazy="joined")
    evidence = relationship("ReadinessEvidence", cascade="all, delete-orphan", lazy="selectin")


class ReadinessEvidence(Base, Audited):
    __tablename__ = "readiness_evidence"
    __table_args__ = (CheckConstraint(_in("evidence_type", EVIDENCE_TYPES)),)
    id: Mapped[int] = mapped_column(primary_key=True)
    slate_entry_id: Mapped[int] = mapped_column(ForeignKey("slate_entries.id", ondelete="CASCADE"), index=True)
    evidence_type: Mapped[str] = mapped_column(String(12))
    ref_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # id in the referenced table
    description: Mapped[str] = mapped_column(Text)


# ---------------------------------------------------------------- assessments, values, files
class StoredFile(Base, Audited):
    __tablename__ = "files"
    id: Mapped[int] = mapped_column(primary_key=True)
    storage_key: Mapped[str] = mapped_column(String(255), unique=True)
    original_name: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))


class Assessment(Base, Audited):
    __tablename__ = "assessments"
    __table_args__ = (
        CheckConstraint("assessment_type IN ('COMPETENCY','PSYCHOMETRIC','LEADERSHIP_360')"),
        CheckConstraint("extract_status IN ('NONE','PENDING_REVIEW','CONFIRMED')"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), index=True)
    assessment_type: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str] = mapped_column(String(120))
    assessment_date: Mapped[date] = mapped_column(Date)
    file_id: Mapped[int | None] = mapped_column(ForeignKey("files.id"), nullable=True)
    overall_score: Mapped[float | None] = mapped_column(Numeric(4, 2), nullable=True)
    strengths: Mapped[list] = mapped_column(JSONB, default=list)
    development_areas: Mapped[list] = mapped_column(JSONB, default=list)
    role_fit: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    extract_status: Mapped[str] = mapped_column(String(16), default="NONE")
    confirmed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ValuesNote(Base, Audited):
    """Human-recorded values / leadership-principle considerations. Never AI-scored."""
    __tablename__ = "values_notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), index=True)
    author_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    principles: Mapped[list] = mapped_column(JSONB, default=list)
    note: Mapped[str] = mapped_column(Text)
    cycle_id: Mapped[int | None] = mapped_column(ForeignKey("review_cycles.id"), nullable=True)


class TalentSummary(Base, Audited):
    """Accepted (human-reviewed) one-page talent card summary."""
    __tablename__ = "talent_summaries"
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), unique=True)
    content: Mapped[str] = mapped_column(Text)
    source_hash: Mapped[str] = mapped_column(String(64))
    ai_suggestion_id: Mapped[int | None] = mapped_column(ForeignKey("ai_suggestions.id"), nullable=True)
    approved_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------- talent review
class ReviewCycle(Base, Audited):
    __tablename__ = "review_cycles"
    __table_args__ = (CheckConstraint(_in("status", CYCLE_STATUS)),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    year: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(12), default="DRAFT")
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    calibration_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    scope_entity_ids: Mapped[list] = mapped_column(JSONB, default=list)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    signed_off_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    signed_off_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CycleParticipant(Base):
    __tablename__ = "cycle_participants"
    cycle_id: Mapped[int] = mapped_column(ForeignKey("review_cycles.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    participant_role: Mapped[str] = mapped_column(String(30), default="REVIEWER")


class NineBoxPlacement(Base, Audited):
    __tablename__ = "nine_box_placements"
    __table_args__ = (
        UniqueConstraint("cycle_id", "employee_id"),
        CheckConstraint("performance BETWEEN 1 AND 3 AND potential BETWEEN 1 AND 3"),
        CheckConstraint(_in("status", PLACEMENT_STATUS)),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    cycle_id: Mapped[int] = mapped_column(ForeignKey("review_cycles.id", ondelete="CASCADE"), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    performance: Mapped[int] = mapped_column(Integer)  # 1 low .. 3 high
    potential: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(12), default="PROPOSED")
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    proposed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    employee = relationship("Employee", lazy="joined")


class CalibrationChange(Base):
    __tablename__ = "calibration_changes"
    id: Mapped[int] = mapped_column(primary_key=True)
    placement_id: Mapped[int] = mapped_column(ForeignKey("nine_box_placements.id", ondelete="CASCADE"), index=True)
    changed_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    from_performance: Mapped[int | None] = mapped_column(Integer, nullable=True)
    from_potential: Mapped[int | None] = mapped_column(Integer, nullable=True)
    to_performance: Mapped[int] = mapped_column(Integer)
    to_potential: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ReviewPack(Base, Audited):
    __tablename__ = "review_packs"
    id: Mapped[int] = mapped_column(primary_key=True)
    cycle_id: Mapped[int] = mapped_column(ForeignKey("review_cycles.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    content: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(10), default="DRAFT")
    ai_suggestion_id: Mapped[int | None] = mapped_column(ForeignKey("ai_suggestions.id"), nullable=True)


# ---------------------------------------------------------------- actions
class Action3B(Base, Audited):
    __tablename__ = "actions_3b"
    __table_args__ = (CheckConstraint(_in("decision_type", B3_TYPES)), CheckConstraint(_in("status", B3_STATUS)))
    id: Mapped[int] = mapped_column(primary_key=True)
    critical_role_id: Mapped[int] = mapped_column(ForeignKey("critical_roles.id", ondelete="CASCADE"), index=True)
    slate_entry_id: Mapped[int | None] = mapped_column(ForeignKey("slate_entries.id", ondelete="SET NULL"), nullable=True)
    gap_description: Mapped[str] = mapped_column(Text)
    decision_type: Mapped[str] = mapped_column(String(8))
    rationale: Mapped[str] = mapped_column(Text)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    due_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(12), default="PROPOSED")
    requires_po_signoff: Mapped[bool] = mapped_column(Boolean, default=False)
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    idp_id: Mapped[int | None] = mapped_column(ForeignKey("idps.id", ondelete="SET NULL"), nullable=True)
    ai_suggestion_id: Mapped[int | None] = mapped_column(ForeignKey("ai_suggestions.id"), nullable=True)


class IDP(Base, Audited):
    __tablename__ = "idps"
    __table_args__ = (CheckConstraint(_in("status", IDP_STATUS)),)
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), index=True)
    target_role_id: Mapped[int | None] = mapped_column(ForeignKey("critical_roles.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(160))
    objective: Mapped[str | None] = mapped_column(Text, nullable=True)
    gaps: Mapped[list] = mapped_column(JSONB, default=list)  # [{"skill","current","required"}]
    status: Mapped[str] = mapped_column(String(10), default="DRAFT")
    manager_agreed: Mapped[bool] = mapped_column(Boolean, default=False)
    employee_agreed: Mapped[bool] = mapped_column(Boolean, default=False)
    owner_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    start_date: Mapped[date] = mapped_column(Date)
    target_date: Mapped[date] = mapped_column(Date)
    ai_suggestion_id: Mapped[int | None] = mapped_column(ForeignKey("ai_suggestions.id"), nullable=True)

    employee = relationship("Employee", lazy="joined")
    activities = relationship("IDPActivity", cascade="all, delete-orphan", lazy="selectin", order_by="IDPActivity.id")


class IDPActivity(Base, Audited):
    __tablename__ = "idp_activities"
    __table_args__ = (
        CheckConstraint(_in("category", IDP_CATEGORY)), CheckConstraint(_in("status", ACTIVITY_STATUS)),
        CheckConstraint("progress_pct BETWEEN 0 AND 100"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    idp_id: Mapped[int] = mapped_column(ForeignKey("idps.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(10))
    activity_type: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    gap_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    owner_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    milestone: Mapped[str | None] = mapped_column(String(200), nullable=True)
    target_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(12), default="NOT_STARTED")
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    progress_note: Mapped[str | None] = mapped_column(Text, nullable=True)


# ---------------------------------------------------------------- AI, governance, audit
class AISuggestion(Base):
    __tablename__ = "ai_suggestions"
    __table_args__ = (CheckConstraint(_in("status", AI_STATUS)), Index("ix_ai_subject", "subject_type", "subject_id"))
    id: Mapped[int] = mapped_column(primary_key=True)
    feature: Mapped[str] = mapped_column(String(40), index=True)
    subject_type: Mapped[str] = mapped_column(String(40))
    subject_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(80))
    evidence: Mapped[list] = mapped_column(JSONB, default=list)  # data used, with record links
    output: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(10), default="PENDING")
    final_output: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    decision_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ApprovalRecord(Base):
    __tablename__ = "approval_records"
    __table_args__ = (Index("ix_approval_subject", "subject_type", "subject_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    subject_type: Mapped[str] = mapped_column(String(40))
    subject_id: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(20))  # SUBMIT / APPROVE / RETURN / SIGN_OFF / REOPEN / REVIEW
    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str] = mapped_column(String(20))
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EmailOutbox(Base):
    """Local stand-in for Amazon SES — emails are recorded, never sent."""
    __tablename__ = "email_outbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    to_email: Mapped[str] = mapped_column(String(160))
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="NOT_SENT_LOCAL")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ImportBatch(Base, Audited):
    __tablename__ = "import_batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))  # employees | performance
    filename: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(12))  # VALIDATED | COMMITTED | REJECTED
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    valid_rows: Mapped[int] = mapped_column(Integer, default=0)
    error_rows: Mapped[int] = mapped_column(Integer, default=0)
    issues: Mapped[list] = mapped_column(JSONB, default=list)
    rows: Mapped[list] = mapped_column(JSONB, default=list)  # normalised rows held until commit
    ai_suggestion_id: Mapped[int | None] = mapped_column(ForeignKey("ai_suggestions.id"), nullable=True)
    entity_scope: Mapped[list] = mapped_column(JSONB, default=list)


class AuditLog(Base):
    """Append-only; UPDATE/DELETE blocked by DB trigger (see migration)."""
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_entity", "entity_type", "entity_id"), Index("ix_audit_at", "at"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    user_email: Mapped[str | None] = mapped_column(String(160), nullable=True)
    action: Mapped[str] = mapped_column(String(20))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    summary: Mapped[str] = mapped_column(String(300))
    details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
