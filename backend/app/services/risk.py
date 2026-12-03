"""Succession risk rules (ASSUMPTIONS A-14..A-16, configurable via settings 'risk_rules').

Pure computation over persisted data; used by the role risk view, risk flags,
dashboards and the AI risk explanation. The *confirmed* risk level on a critical role
is set only by a human approving the AI suggestion (CR-04).
"""
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CriticalRole, Employee, SlateEntry, SuccessionSlate
from app.services.settings_service import get_setting


@dataclass
class RiskResult:
    level: str
    points: int
    drivers: list[dict] = field(default_factory=list)  # {"code","label","points"}
    flags: list[str] = field(default_factory=list)
    stats: dict = field(default_factory=dict)


def criticality(role: CriticalRole) -> float:
    return round((role.strategic_importance + role.business_impact + role.vacancy_risk + role.continuity_need) / 4, 2)


def in_retirement_window(dob: date | None, rules: dict, today: date | None = None) -> bool:
    if dob is None:
        return False
    today = today or date.today()
    retire_year = dob.year + int(rules["retirement_age"])
    try:
        retire = dob.replace(year=retire_year)
    except ValueError:  # 29 Feb
        retire = date(retire_year, 3, 1)
    months = (retire.year - today.year) * 12 + (retire.month - today.month)
    return months <= int(rules["retirement_window_months"])


def successor_slate_counts(db: Session) -> dict[int, int]:
    rows = db.execute(
        select(SlateEntry.employee_id, func.count(func.distinct(SlateEntry.slate_id)))
        .join(SuccessionSlate, SuccessionSlate.id == SlateEntry.slate_id)
        .join(CriticalRole, CriticalRole.id == SuccessionSlate.critical_role_id)
        .where(SlateEntry.status != "REMOVED", CriticalRole.status != "RETIRED")
        .group_by(SlateEntry.employee_id)).all()
    return {eid: n for eid, n in rows}


def compute_role_risk(db: Session, role: CriticalRole, counts: dict[int, int] | None = None,
                      rules: dict | None = None) -> RiskResult:
    rules = rules or get_setting(db, "risk_rules")
    pts = rules["points"]
    hi = int(rules["criterion_high"])
    counts = counts if counts is not None else successor_slate_counts(db)
    slate = db.execute(select(SuccessionSlate).where(SuccessionSlate.critical_role_id == role.id)).scalar_one_or_none()
    entries = [e for e in (slate.entries if slate else []) if e.status != "REMOVED"]
    ready_now = [e for e in entries if e.readiness == "READY_NOW"]
    ready_soon = [e for e in entries if e.readiness == "READY_SOON"]
    backup = [e for e in entries if e.is_emergency_backup]
    drivers: list[dict] = []
    flags: list[str] = []

    def add(code: str, label: str):
        drivers.append({"code": code, "label": label, "points": int(pts[code])})

    if role.vacancy_risk >= hi:
        add("vacancy_risk_high", f"Vacancy risk scored {role.vacancy_risk}/5")
    if role.continuity_need >= hi:
        add("continuity_need_high", f"Continuity need scored {role.continuity_need}/5")
    if not entries:
        add("no_successor", "No successor named")
        flags.append("NO_SUCCESSOR")
    elif not ready_now:
        add("no_ready_now", "No Ready Now successor")
    if entries and not (ready_now or ready_soon):
        flags.append("NO_CREDIBLE_SUCCESSOR")
    if not backup:
        add("no_backup", "No emergency backup named")
    holder: Employee | None = role.incumbent
    if holder is not None:
        if in_retirement_window(holder.date_of_birth, rules):
            add("retirement_window", f"Role holder within {rules['retirement_window_months']} months of retirement age")
        if holder.retention_risk == "HIGH":
            add("holder_retention_high", "Role holder has high retention (flight) risk")
            flags.append("RETENTION_RISK")
    overused = [e for e in entries if counts.get(e.employee_id, 0) >= int(rules["successor_overuse_count"])]
    if overused and len(overused) == len(entries):
        add("successor_overused", "All named successors are also named on several other roles")
    if overused:
        flags.append("SUCCESSOR_OVERUSED")
    total = sum(d["points"] for d in drivers)
    level = "HIGH" if total >= int(rules["high_threshold"]) else "MEDIUM" if total >= int(rules["medium_threshold"]) else "LOW"
    if level == "HIGH" and role.continuity_need >= hi:
        flags.append("HIGH_CONTINUITY_RISK")
    return RiskResult(level=level, points=total, drivers=drivers, flags=sorted(set(flags)), stats={
        "successors": len(entries), "ready_now": len(ready_now), "ready_soon": len(ready_soon),
        "ready_later": len([e for e in entries if e.readiness == "READY_LATER"]), "has_backup": bool(backup),
        "overused_successor_ids": [e.employee_id for e in overused]})
