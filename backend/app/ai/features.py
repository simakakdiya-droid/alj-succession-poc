"""AI features (PDF §5 table + p14/p15). Every feature:
  1. reads ONLY permission-scoped data (caller has already checked access to the subject;
     candidate pools / lists are filtered with the principal's scopes),
  2. computes deterministic facts with transparent rules,
  3. records a PENDING suggestion with evidence links (no business data is changed),
  4. registers an applier that runs only when an authorised person accepts/edits.
Values / character are never read or scored (GEN-05, AS-04).
"""
import re
import time
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import false, func, select
from sqlalchemy.orm import Session

from app.ai.provider import minimise
from app.ai.service import create_suggestion, ev, register
from app.core.errors import bad_request, forbidden
from app.models import (
    IDP, Action3B, AISuggestion, Assessment, CriticalRole, Employee, EmployeeSkill, Entity, Function, IDPActivity,
    JobLevel, NineBoxPlacement, PerformanceRecord, PotentialRecord, ReadinessEvidence, ReviewCycle, ReviewPack,
    SlateEntry, StoredFile, SuccessionSlate, TalentSummary,
)
from app.policy.principal import Principal
from app.providers.documents import get_document_reader
from app.providers.storage import get_storage
from app.services.risk import compute_role_risk, in_retirement_window, successor_slate_counts
from app.services.scoping import employee_allowed, role_allowed
from app.services.settings_service import get_setting
from app.services.talent import build_card

READY_LABEL = {"READY_NOW": "Ready Now (0-1 yr)", "READY_SOON": "Ready Soon (1-2 yrs)", "READY_LATER": "Ready Later (3-5 yrs)"}
LMH_N = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}


def _role_link(r: CriticalRole) -> dict:
    return ev("critical_role", r.id, f"Critical role {r.code} – {r.title}", f"/roles/{r.id}")


def _emp_link(e: Employee) -> dict:
    return ev("employee", e.id, f"Talent card – {e.full_name}", f"/talent/{e.id}")


def _latest_perf(db: Session, eid: int) -> PerformanceRecord | None:
    return db.execute(select(PerformanceRecord).where(PerformanceRecord.employee_id == eid)
                      .order_by(PerformanceRecord.year.desc())).scalars().first()


def _latest_pot(db: Session, eid: int) -> PotentialRecord | None:
    return db.execute(select(PotentialRecord).where(PotentialRecord.employee_id == eid)
                      .order_by(PotentialRecord.year.desc())).scalars().first()


def _role_of(db: Session, s: AISuggestion) -> CriticalRole | None:
    if s.subject_type == "critical_role" and s.subject_id:
        return db.get(CriticalRole, s.subject_id)
    if s.subject_type == "slate_entry" and s.subject_id:
        se = db.get(SlateEntry, s.subject_id)
        sl = db.get(SuccessionSlate, se.slate_id) if se else None
        return db.get(CriticalRole, sl.critical_role_id) if sl else None
    return None


def _view_role(perm):
    return lambda p, s, db: bool((r := _role_of(db, s)) and role_allowed(p, perm, r))


def _view_emp(perm):
    return lambda p, s, db: bool((e := db.get(Employee, s.subject_id or 0)) and employee_allowed(p, perm, e))


# ======================================================================== 1. critical role risk score
def _apply_role_risk(db: Session, p: Principal, s: AISuggestion, final: dict) -> None:
    role = db.get(CriticalRole, s.subject_id)
    if not role_allowed(p, "role.approve", role):
        raise forbidden("Only an approver (Programme Owner / Executive Reviewer) can confirm the risk score")
    level = final.get("risk_level")
    if level not in ("LOW", "MEDIUM", "HIGH"):
        raise bad_request("risk_level must be LOW, MEDIUM or HIGH")
    role.risk_level, role.risk_confirmed_by_id, role.risk_confirmed_at = level, p.id, datetime.now(UTC)


register("role_risk", ("role.approve",), _apply_role_risk, viewer=_view_role("role.view"))


def role_risk(db: Session, p: Principal, role: CriticalRole) -> AISuggestion:
    t0 = time.perf_counter()
    risk = compute_role_risk(db, role)
    lines = [f"Suggested succession risk for {role.title}: {risk.level} ({risk.points} risk points)."]
    lines += [f"- {d['label']} (+{d['points']})" for d in risk.drivers] or ["- No risk drivers found."]
    lines.append(f"Criticality score {float(role.criticality_score):.2f}/5 from the four criteria "
                 f"(strategic importance {role.strategic_importance}, business impact {role.business_impact}, "
                 f"vacancy risk {role.vacancy_risk}, continuity need {role.continuity_need}).")
    evidence = [_role_link(role)]
    if role.incumbent:
        evidence.append(_emp_link(role.incumbent))
    evidence.append(ev("succession_slate", role.id, f"Successor slate ({risk.stats['successors']} named)", f"/roles/{role.id}#succession"))
    return create_suggestion(db, p, feature="role_risk", subject_type="critical_role", subject_id=role.id,
                             facts={"drivers": risk.drivers, "level": risk.level}, local_text="\n".join(lines),
                             structured={"risk_level": risk.level, "points": risk.points, "drivers": risk.drivers, "flags": risk.flags},
                             evidence=evidence, inferences=["Risk level is a rule-based estimate; the approver confirms the final score."],
                             missing=[] if role.incumbent and role.incumbent.date_of_birth else ["Role holder date of birth missing — retirement window not assessed"],
                             started=t0)


# ======================================================================== 2. talent card summary
def _apply_summary(db: Session, p: Principal, s: AISuggestion, final: dict) -> None:
    e = db.get(Employee, s.subject_id)
    if not employee_allowed(p, "card.edit", e):
        raise forbidden("Only HR (HRBP / Talent Lead) can approve the talent card summary for sharing")
    ts = db.execute(select(TalentSummary).where(TalentSummary.employee_id == e.id)).scalar_one_or_none()
    content = str(final.get("narrative") or "").strip()
    if not content:
        raise bad_request("Summary text is empty")
    src = s.output["structured"].get("source_hash", "")
    if ts:
        ts.content, ts.source_hash, ts.ai_suggestion_id, ts.approved_by_id, ts.approved_at = content, src, s.id, p.id, datetime.now(UTC)
    else:
        db.add(TalentSummary(employee_id=e.id, content=content, source_hash=src, ai_suggestion_id=s.id, approved_by_id=p.id))


register("talent_summary", ("card.edit",), _apply_summary, viewer=_view_emp("card.view"))


def talent_summary(db: Session, p: Principal, e: Employee) -> AISuggestion:
    t0 = time.perf_counter()
    c = build_card(db, e, assessments_full=True, include_values=False)  # values excluded: human judgement only
    perf = c["performance_history"]
    lines = [f"{e.full_name} — {e.job_title}, {c['entity']['name']} ({c['level']['code']}), {c['tenure_years']} years' tenure."]
    missing, inferences = [], []
    if perf:
        trend = " → ".join(str(x["rating"]) for x in perf)
        lines.append(f"Performance ({perf[0]['year']}-{perf[-1]['year']}): {trend} on a 1-5 scale.")
        if len(perf) >= 2 and perf[-1]["rating"] > perf[0]["rating"]:
            inferences.append("Performance trend is improving (inferred from ratings).")
    else:
        missing.append("No performance history on file")
    if c["potential_history"]:
        lines.append(f"Latest potential rating: {c['potential_history'][-1]['potential'].title()} ({c['potential_history'][-1]['year']}).")
    else:
        missing.append("No potential rating on file")
    if c["skills"]:
        lines.append("Strongest skills: " + ", ".join(f"{s['skill']} ({s['proficiency']}/5)" for s in c["skills"][:3]) + ".")
    confirmed = [a for a in c["assessments"] if a["extract_status"] == "CONFIRMED"]
    if confirmed:
        a = confirmed[0]
        lines.append(f"{a['assessment_type'].title()} assessment ({a['assessment_date'][:4]}): strengths — "
                     + "; ".join(x.split(":")[0] for x in a["strengths"][:3]) + "; development — "
                     + "; ".join(x.split(":")[0] for x in a["development_areas"][:3]) + ".")
    else:
        missing.append("No confirmed assessment results")
    exp = [x for x in c["experience"] if x["end_date"]]
    if exp:
        lines.append(f"Prior experience includes {exp[0]['title']} at {exp[0]['organisation']}.")
    if c["succession"]:
        lines.append("Named as successor for: " + "; ".join(f"{s['role_title']} ({READY_LABEL[s['readiness']]}"
                                                            + (", emergency backup" if s["is_emergency_backup"] else "") + ")"
                                                            for s in c["succession"]) + ".")
    if c["career_aspirations"]:
        lines.append(f"Aspiration: {c['career_aspirations']}. Mobility: {'open to relocation' if c['willing_to_relocate'] else 'not open to relocation'}"
                     + (f" ({c['mobility_notes']})" if c["mobility_notes"] else "") + ".")
    else:
        missing.append("Career aspirations not recorded")
    if c["idps"]:
        lines.append("Development: " + "; ".join(f"{i['title']} ({i['progress']}% complete)" for i in c["idps"]) + ".")
    lines.append("Values / leadership-principle considerations are recorded separately by reviewers and are not summarised by AI.")
    evidence = [_emp_link(e)] + [ev("assessment", a["id"], f"Assessment {a['assessment_date']}", f"/talent/{e.id}#assessments") for a in confirmed[:2]]
    return create_suggestion(db, p, feature="talent_summary", subject_type="employee", subject_id=e.id,
                             facts=minimise({k: c[k] for k in ("job_title", "performance_history", "potential_history", "skills", "succession")}),
                             local_text="\n".join(lines), structured={"source_hash": c["source_hash"]},
                             evidence=evidence, missing=missing, inferences=inferences, quick=True, started=t0)


# ======================================================================== 3. assessment reader
SECTION_RE = {
    "strengths": re.compile(r"Key Strengths\s*(.*?)(?:Development Areas|Fit to Role|$)", re.S | re.I),
    "development_areas": re.compile(r"Development Areas\s*(.*?)(?:Fit to Role|Note:|$)", re.S | re.I),
    "role_fit": re.compile(r"Fit to Role\s*(.*?)(?:Note:|$)", re.S | re.I),
}
SCORE_RE = re.compile(r"Overall score:\s*([0-9.]+)\s*/\s*5", re.I)
INJECTION_RE = re.compile(r"(ignore (all|previous)|system prompt|you are now|disregard)", re.I)


def _bullets(text: str) -> list[str]:
    items = [re.sub(r"\s+", " ", x).strip(" -•\n") for x in re.split(r"\n\s*[-•]\s*", "\n" + text)]
    return [x for x in items if 3 < len(x) < 300][:8]


def _apply_extract(db: Session, p: Principal, s: AISuggestion, final: dict) -> None:
    a = db.get(Assessment, s.subject_id)
    if not employee_allowed(p, "assessment.edit", db.get(Employee, a.employee_id)):
        raise forbidden("Only the Talent Lead can confirm assessment extracts")
    a.strengths = list(final.get("strengths") or [])
    a.development_areas = list(final.get("development_areas") or [])
    a.role_fit = final.get("role_fit")
    if final.get("overall_score") is not None:
        a.overall_score = final["overall_score"]
    a.summary = str(final.get("narrative") or "")[:2000]
    a.extract_status, a.confirmed_by_id, a.confirmed_at = "CONFIRMED", p.id, datetime.now(UTC)


register("assessment_extract", ("assessment.edit",), _apply_extract,
         viewer=lambda p, s, db: bool((a := db.get(Assessment, s.subject_id or 0)) and employee_allowed(p, "assessment.view", db.get(Employee, a.employee_id))))


def assessment_extract(db: Session, p: Principal, a: Assessment) -> AISuggestion:
    t0 = time.perf_counter()
    if not a.file_id:
        raise bad_request("This assessment has no uploaded report")
    f = db.get(StoredFile, a.file_id)
    text = get_document_reader().extract_text(get_storage().get(f.storage_key))
    out, missing = {}, []
    for k, rx in SECTION_RE.items():
        m = rx.search(text)
        if k == "role_fit":
            out[k] = re.sub(r"\s+", " ", m.group(1)).strip() if m else None
        else:
            out[k] = _bullets(m.group(1)) if m else []
        if not out[k]:
            missing.append(f"Section '{k.replace('_', ' ')}' not found in the report")
    sm = SCORE_RE.search(text)
    out["overall_score"] = float(sm.group(1)) if sm else None
    warnings = ["Report contains text that looks like instructions to an AI; it was treated as data and ignored."] if INJECTION_RE.search(text) else []
    emp = db.get(Employee, a.employee_id)
    lines = [f"Extract from {a.provider} {a.assessment_type.lower()} report ({a.assessment_date}) for {emp.full_name}:"]
    if out["overall_score"] is not None:
        lines.append(f"Overall score {out['overall_score']}/5.")
    lines.append("Key strengths: " + ("; ".join(out["strengths"]) or "none found") + ".")
    lines.append("Development areas: " + ("; ".join(out["development_areas"]) or "none found") + ".")
    if out["role_fit"]:
        lines.append(f"Fit to role: {out['role_fit']}")
    lines.append("Values/character are not extracted or scored.")
    return create_suggestion(db, p, feature="assessment_extract", subject_type="assessment", subject_id=a.id,
                             facts=out, local_text="\n".join(lines), structured=out,
                             evidence=[ev("file", f.id, f"Source report: {f.original_name}", f"/api/assessments/{a.id}/file"), _emp_link(emp)],
                             missing=missing + warnings, started=t0)


# ======================================================================== 4. successor suggestions
register("successor_suggest", ("slate.propose", "slate.edit"), None, viewer=_view_role("slate.view"))


def _skills_of(db: Session, ids: list[int]) -> dict[int, dict[str, int]]:
    out: dict[int, dict[str, int]] = defaultdict(dict)
    for s in db.execute(select(EmployeeSkill).where(EmployeeSkill.employee_id.in_(ids))).scalars():
        out[s.employee_id][s.skill] = s.proficiency
    return out


def successor_suggest(db: Session, p: Principal, role: CriticalRole, limit: int = 5) -> AISuggestion:
    t0 = time.perf_counter()
    scope = p.scope("card.view")  # A-39: only people whose data the user may see
    if scope is None:
        raise forbidden()
    target_rank = role.level.rank
    slate = db.execute(select(SuccessionSlate).where(SuccessionSlate.critical_role_id == role.id)).scalar_one_or_none()
    existing = {e.employee_id for e in (slate.entries if slate else []) if e.status != "REMOVED"}
    ranks = {lv.id: lv.rank for lv in db.execute(select(JobLevel)).scalars()}
    pool = db.execute(select(Employee).where(Employee.is_active, scope.filter(Employee.entity_id, Employee.id))).unique().scalars().all()
    pool = [e for e in pool if e.id != role.incumbent_employee_id and e.id not in existing
            and target_rank < ranks[e.level_id] <= target_rank + 2]
    if not pool:
        return create_suggestion(db, p, feature="successor_suggest", subject_type="critical_role", subject_id=role.id, facts={},
                                 local_text="No additional candidates found within the talent data you are allowed to see.",
                                 structured={"candidates": []}, evidence=[_role_link(role)],
                                 missing=["Candidate pool limited to your access scope"], started=t0)
    ids = [e.id for e in pool]
    skills = _skills_of(db, ids)
    perf = {r.employee_id: r.rating for r in db.execute(select(PerformanceRecord).where(
        PerformanceRecord.employee_id.in_(ids), PerformanceRecord.year == select(func.max(PerformanceRecord.year)).scalar_subquery())).scalars()}
    pot = {r.employee_id: r.potential for r in db.execute(select(PotentialRecord).where(PotentialRecord.employee_id.in_(ids))).scalars()}
    counts = successor_slate_counts(db)
    req = role.required_skills or []
    scored = []
    for e in pool:
        sk = skills.get(e.id, {})
        matched = [r["skill"] for r in req if sk.get(r["skill"], 0) >= r["level"] - 1]
        skill_score = len(matched) / len(req) if req else 0
        rating = perf.get(e.id)
        score = 45 * skill_score + 8 * ((rating or 3) - 3) + 10 * (LMH_N.get(pot.get(e.id, "MEDIUM"), 2) - 2)
        score += 10 if e.function_id == role.function_id else 0
        score -= 8 * (ranks[e.level_id] - target_rank - 1)
        score -= 5 if counts.get(e.id, 0) >= 2 else 0
        reasons = [f"Matches {len(matched)}/{len(req)} required skills" + (f" ({', '.join(matched)})" if matched else "")]
        if rating:
            reasons.append(f"Latest performance {rating}/5")
        if pot.get(e.id):
            reasons.append(f"Potential {pot[e.id].title()}")
        reasons.append("Same function" if e.function_id == role.function_id else "Different function (cross-functional move)")
        if e.entity_id != role.entity_id:
            reasons.append(f"Cross-entity candidate ({e.entity.name})")
        if counts.get(e.id, 0):
            reasons.append(f"Already named on {counts[e.id]} other slate(s)")
        gap = ranks[e.level_id] - target_rank
        est = "READY_NOW" if gap == 1 and score >= 45 else "READY_SOON" if score >= 25 else "READY_LATER"
        scored.append((score, e, reasons, est))
    scored.sort(key=lambda x: -x[0])
    top = scored[:limit]
    cands = [{"employee_id": e.id, "full_name": e.full_name, "job_title": e.job_title, "entity": e.entity.name,
              "level": e.level.code, "score": round(s, 1), "reasons": r, "indicative_readiness": est} for s, e, r, est in top]
    lines = [f"{len(cands)} possible successor(s) for {role.title} from the wider talent pool you can see "
             f"({len(pool)} people screened across {len({e.entity_id for e in pool})} entities):"]
    lines += [f"{i + 1}. {c['full_name']} — {c['job_title']}, {c['entity']} (match score {c['score']}): {'; '.join(c['reasons'])}."
              for i, c in enumerate(cands)]
    lines.append("Indicative readiness is a starting point only; the manager decides whether to nominate and sets readiness with evidence.")
    return create_suggestion(db, p, feature="successor_suggest", subject_type="critical_role", subject_id=role.id,
                             facts={"candidates": [minimise(c) for c in cands]}, local_text="\n".join(lines),
                             structured={"candidates": cands}, evidence=[_role_link(role)] + [_emp_link(e) for _, e, _, _ in top],
                             inferences=["Match scores weight skills 45%, performance, potential, function and level gap; weights are configurable rules, not a prediction."],
                             missing=[] if req else ["Role has no required skills defined — skill matching not possible"], started=t0)


# ======================================================================== 5. readiness evidence check
register("evidence_check", ("slate.edit", "slate.propose", "slate.approve"), None, viewer=_view_role("slate.view"))


def evidence_check(db: Session, p: Principal, se: SlateEntry) -> AISuggestion:
    t0 = time.perf_counter()
    role = db.get(CriticalRole, db.get(SuccessionSlate, se.slate_id).critical_role_id)
    e = se.employee
    rules = get_setting(db, "evidence_rules")
    items = list(se.evidence)
    types = Counter(x.evidence_type for x in items)
    perf = _latest_perf(db, e.id)
    pot = _latest_pot(db, e.id)
    ass = db.execute(select(Assessment).where(Assessment.employee_id == e.id, Assessment.extract_status == "CONFIRMED")
                     .order_by(Assessment.assessment_date.desc())).scalars().first()
    gap = e.level.rank - role.level.rank
    issues, support = [], []
    if len(items) < int(rules["min_items"]):
        issues.append("No evidence attached to this readiness rating")
    if se.readiness == "READY_NOW":
        if not any(t in types for t in rules["ready_now_requires"]):
            issues.append("Ready Now requires performance or assessment evidence; only "
                          + (", ".join(types) or "no") + " evidence attached")
        if perf and perf.rating < 4:
            issues.append(f"Latest performance rating {perf.rating}/5 is below the level usually expected for Ready Now (4+)")
        if gap > 1:
            issues.append(f"Candidate is {gap} levels below the role — Ready Now is unusual for a two-level step")
        if ass and ass.overall_score is not None and float(ass.overall_score) < 3.5:
            issues.append(f"Assessment overall score {ass.overall_score}/5 suggests development is still needed")
    if se.readiness == "READY_LATER" and perf and perf.rating >= 5 and pot and pot.potential == "HIGH" and gap == 1:
        issues.append("Evidence (outstanding performance, high potential, one level below) may support an earlier readiness band")
    if perf:
        support.append(f"Performance {perf.year}: {perf.rating}/5")
    if pot:
        support.append(f"Potential {pot.year}: {pot.potential.title()}")
    if ass:
        support.append(f"{ass.assessment_type.title()} assessment {ass.assessment_date.year}: {ass.overall_score}/5")
    verdict = "SUPPORTED" if not issues else ("NOT_SUPPORTED" if len(issues) >= 2 else "PARTIALLY_SUPPORTED")
    lines = [f"Evidence check for {e.full_name} as {READY_LABEL[se.readiness]} for {role.title}: {verdict.replace('_', ' ').lower()}."]
    lines += [f"- Gap: {i}" for i in issues] + [f"- On file: {s}" for s in support]
    lines.append("The rater keeps or changes the rating; this check does not change it.")
    evidence = [_emp_link(e), _role_link(role)] + [ev("readiness_evidence", x.id, f"{x.evidence_type.title()}: {x.description}", None) for x in items]
    return create_suggestion(db, p, feature="evidence_check", subject_type="slate_entry", subject_id=se.id,
                             facts={"readiness": se.readiness, "issues": issues, "support": support}, local_text="\n".join(lines),
                             structured={"verdict": verdict, "issues": issues, "support": support}, evidence=evidence,
                             missing=[] if ass else ["No confirmed assessment for this person"], started=t0)


# ======================================================================== 6. risk explanation
register("risk_explain", ("chart.view",), None, viewer=_view_role("chart.view"))

MITIGATION = {
    "no_successor": "identify and nominate at least one successor",
    "no_ready_now": "accelerate the strongest Ready Soon successor or arrange interim cover",
    "no_backup": "name an emergency backup who can cover at short notice",
    "retirement_window": "agree a transition timeline with the role holder",
    "holder_retention_high": "discuss retention actions for the role holder",
    "successor_overused": "broaden the slate — current successors are spread across several roles",
    "vacancy_risk_high": "treat the role as a priority in this review cycle",
    "continuity_need_high": "ensure knowledge transfer and documented handover",
}


def risk_explain(db: Session, p: Principal, role: CriticalRole) -> AISuggestion:
    t0 = time.perf_counter()
    risk = compute_role_risk(db, role)
    drivers = sorted(risk.drivers, key=lambda d: -d["points"])
    lines = [f"{role.title} is assessed as {risk.level} risk." + (f" Confirmed level: {role.risk_level}." if role.risk_level else " (Not yet confirmed by an approver.)")]
    if drivers:
        lines.append("Main drivers, most important first:")
        lines += [f"{i + 1}. {d['label']} — consider: {MITIGATION.get(d['code'], 'review in calibration')}." for i, d in enumerate(drivers)]
    else:
        lines.append("No significant risk drivers: successors and backup are in place.")
    s = risk.stats
    lines.append(f"Bench: {s['ready_now']} Ready Now, {s['ready_soon']} Ready Soon, {s['ready_later']} Ready Later; "
                 f"emergency backup {'named' if s['has_backup'] else 'missing'}.")
    return create_suggestion(db, p, feature="risk_explain", subject_type="critical_role", subject_id=role.id,
                             facts={"drivers": drivers, "stats": s}, local_text="\n".join(lines),
                             structured={"level": risk.level, "drivers": drivers, "flags": risk.flags, "stats": s},
                             evidence=[_role_link(role)] + ([_emp_link(role.incumbent)] if role.incumbent else []),
                             inferences=["Suggested mitigations are generic prompts for discussion, not decisions."], started=t0)


# ======================================================================== 7. calibration assistant
register("calibration_flags", ("review.edit", "review.manage", "review.signoff"), None, viewer=lambda p, s, db: p.has("review.view"))


def calibration_flags(db: Session, p: Principal, cycle: ReviewCycle) -> AISuggestion:
    t0 = time.perf_counter()
    scope = p.scope("review.view")
    bands = get_setting(db, "performance_scale")["nine_box_bands"]
    rows = db.execute(select(NineBoxPlacement, Employee).join(Employee, Employee.id == NineBoxPlacement.employee_id)
                      .where(NineBoxPlacement.cycle_id == cycle.id, scope.filter(Employee.entity_id, Employee.id))).unique().all()
    ids = [e.id for _, e in rows]
    perf = defaultdict(list)
    for r in db.execute(select(PerformanceRecord).where(PerformanceRecord.employee_id.in_(ids)).order_by(PerformanceRecord.year)).scalars():
        perf[r.employee_id].append(r.rating)
    prev = {}
    prev_cycle = db.execute(select(ReviewCycle).where(ReviewCycle.year < cycle.year, ReviewCycle.status.in_(("SIGNED_OFF", "CLOSED")))
                            .order_by(ReviewCycle.year.desc())).scalars().first()
    if prev_cycle:
        prev = {pl.employee_id: pl for pl in db.execute(select(NineBoxPlacement).where(NineBoxPlacement.cycle_id == prev_cycle.id,
                                                                                       NineBoxPlacement.employee_id.in_(ids))).scalars()}
    flags = []
    by_entity = defaultdict(list)
    for pl, e in rows:
        box = (pl.potential - 1) * 3 + pl.performance
        by_entity[e.entity.name].append(box)
        hist = perf.get(e.id, [])
        if hist:
            expected = int(bands[str(hist[-1])])
            if abs(pl.performance - expected) >= 1:
                flags.append({"employee_id": e.id, "full_name": e.full_name, "entity": e.entity.name, "type": "PERFORMANCE_MISMATCH",
                              "detail": f"9-box performance band {pl.performance} vs latest rating {hist[-1]}/5 (maps to band {expected})"})
            if pl.potential == 3 and sum(hist) / len(hist) < 3:
                flags.append({"employee_id": e.id, "full_name": e.full_name, "entity": e.entity.name, "type": "HIGH_POTENTIAL_LOW_TRACK_RECORD",
                              "detail": f"High potential placement with average performance {sum(hist) / len(hist):.1f}/5"})
        if e.id in prev:
            pb = (prev[e.id].potential - 1) * 3 + prev[e.id].performance
            if abs(prev[e.id].performance - pl.performance) + abs(prev[e.id].potential - pl.potential) >= 2:
                flags.append({"employee_id": e.id, "full_name": e.full_name, "entity": e.entity.name, "type": "LARGE_MOVE",
                              "detail": f"Moved from box {pb} last cycle to box {box}"})
    all_boxes = [b for v in by_entity.values() for b in v]
    overall_top = sum(b in (6, 8, 9) for b in all_boxes) / len(all_boxes) if all_boxes else 0
    entity_stats = []
    for ent, boxes in sorted(by_entity.items()):
        top = sum(b in (6, 8, 9) for b in boxes) / len(boxes)
        stat = {"entity": ent, "count": len(boxes), "avg_box": round(sum(boxes) / len(boxes), 2), "top_talent_share": round(top, 2)}
        entity_stats.append(stat)
        if len(boxes) >= 5 and abs(top - overall_top) > 0.15:
            flags.append({"employee_id": None, "full_name": None, "entity": ent, "type": "ENTITY_SKEW",
                          "detail": f"{ent} places {top:.0%} in top boxes (6/8/9) vs {overall_top:.0%} overall — rating standards may differ"})
    lines = [f"Calibration check for {cycle.name}: {len(rows)} placements reviewed, {len(flags)} item(s) to discuss."]
    for t, n in Counter(f["type"] for f in flags).items():
        lines.append(f"- {n} × {t.replace('_', ' ').lower()}")
    lines += [f"• {f['full_name'] or f['entity']}: {f['detail']}" for f in flags[:15]]
    lines.append("Flags are prompts for discussion in calibration; leaders decide final placements.")
    return create_suggestion(db, p, feature="calibration_flags", subject_type="review_cycle", subject_id=cycle.id,
                             facts={"flags": flags[:40], "entity_stats": entity_stats}, local_text="\n".join(lines),
                             structured={"flags": flags, "entity_stats": entity_stats},
                             evidence=[ev("review_cycle", cycle.id, cycle.name, f"/reviews/{cycle.id}")],
                             missing=[] if prev_cycle else ["No previous signed-off cycle to compare movements"], started=t0)


# ======================================================================== 8. review pack builder
def _apply_pack(db: Session, p: Principal, s: AISuggestion, final: dict) -> None:
    if not p.has("review.manage"):
        raise forbidden("Only the Talent Lead can finalise the review pack")
    db.add(ReviewPack(cycle_id=s.subject_id, title=final.get("title") or "Talent review pack",
                      content={"narrative": final.get("narrative"), "sections": final.get("sections", [])},
                      status="FINAL", ai_suggestion_id=s.id, created_by_id=p.id))


register("review_pack", ("review.manage",), _apply_pack, viewer=lambda p, s, db: p.has("review.view"))


def review_pack(db: Session, p: Principal, cycle: ReviewCycle) -> AISuggestion:
    t0 = time.perf_counter()
    role_scope = p.scope("role.view")
    roles = db.execute(select(CriticalRole).where(CriticalRole.status == "APPROVED",
                                                  role_scope.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id))).unique().scalars().all()
    counts = successor_slate_counts(db)
    risks = [(r, compute_role_risk(db, r, counts)) for r in roles]
    high = [(r, k) for r, k in risks if k.level == "HIGH"]
    no_rn = [r for r, k in risks if k.stats["ready_now"] == 0]
    scope = p.scope("review.view")
    pls = db.execute(select(NineBoxPlacement).join(Employee, Employee.id == NineBoxPlacement.employee_id).where(NineBoxPlacement.cycle_id == cycle.id,
                                                                     scope.filter(Employee.entity_id, Employee.id))).scalars().all()
    dist = Counter((pl.potential - 1) * 3 + pl.performance for pl in pls)
    labels = get_setting(db, "nine_box_labels")["labels"]
    soon_no_idp = db.scalar(select(func.count(func.distinct(SlateEntry.employee_id))).where(
        SlateEntry.readiness == "READY_SOON", SlateEntry.status != "REMOVED",
        ~SlateEntry.employee_id.in_(select(IDP.employee_id).where(IDP.status != "CANCELLED"))))
    sections = [
        {"heading": "Cycle overview", "body": f"{cycle.name} ({cycle.status.lower()}), {cycle.start_date} to {cycle.end_date}; "
                                              f"{len(pls)} placements in scope; {len(roles)} approved critical roles."},
        {"heading": "9-box distribution", "body": "; ".join(f"box {b} {labels.get(str(b))}: {dist.get(b, 0)}" for b in range(9, 0, -1))},
        {"heading": "High-risk roles", "body": "; ".join(f"{r.code} {r.title} ({', '.join(d['label'] for d in k.drivers[:2])})" for r, k in high) or "None"},
        {"heading": "Roles without a Ready Now successor", "body": f"{len(no_rn)} of {len(roles)}: " + ", ".join(r.code for r in no_rn[:15])},
        {"heading": "Key discussion points", "body": "\n".join([
            f"1. Agree actions for {len(high)} high-risk role(s) (3Bs decision for each).",
            f"2. Confirm readiness for successors on roles without Ready Now cover ({len(no_rn)}).",
            f"3. {soon_no_idp} Ready Soon successor(s) have no development plan.",
            "4. Review calibration flags before finalising placements."])},
    ]
    title = f"Talent review pack — {cycle.name}"
    text = title + "\n\n" + "\n\n".join(f"{s['heading']}\n{s['body']}" for s in sections)
    return create_suggestion(db, p, feature="review_pack", subject_type="review_cycle", subject_id=cycle.id,
                             facts={"sections": sections}, local_text=text, structured={"title": title, "sections": sections},
                             evidence=[ev("review_cycle", cycle.id, cycle.name, f"/reviews/{cycle.id}")] + [_role_link(r) for r, _ in high[:10]],
                             started=t0)


# ======================================================================== 9. 3Bs advisor
def _apply_3b(db: Session, p: Principal, s: AISuggestion, final: dict) -> None:
    role = db.get(CriticalRole, s.subject_id)
    if not (role_allowed(p, "b3.edit", role) or role_allowed(p, "b3.propose", role)):
        raise forbidden("You cannot record 3Bs decisions for this role")
    typ = final.get("decision_type")
    if typ not in ("BUILD", "BUY", "BORROW"):
        raise bad_request("decision_type must be BUILD, BUY or BORROW")
    top = get_setting(db, "top_roles")
    db.add(Action3B(critical_role_id=role.id, gap_description=final.get("gap_description") or "See AI rationale",
                    decision_type=typ, rationale=str(final.get("narrative") or final.get("rationale") or "")[:4000],
                    owner_user_id=p.id, due_date=date.fromisoformat(final.get("suggested_due_date") or (date.today() + timedelta(days=180)).isoformat()),
                    status="PROPOSED", requires_po_signoff=role.level.code in top["level_codes"] or (top["include_high_risk"] and role.risk_level == "HIGH"),
                    ai_suggestion_id=s.id, created_by_id=p.id))


register("advise_3b", ("b3.edit", "b3.propose"), _apply_3b, viewer=_view_role("b3.view"))


def advise_3b(db: Session, p: Principal, role: CriticalRole) -> AISuggestion:
    t0 = time.perf_counter()
    risk = compute_role_risk(db, role)
    s = risk.stats
    rules = get_setting(db, "risk_rules")
    holder = role.incumbent
    urgent_reasons = []
    if role.vacancy_risk >= 4:
        urgent_reasons.append(f"vacancy risk {role.vacancy_risk}/5")
    if holder and in_retirement_window(holder.date_of_birth, rules):
        urgent_reasons.append("holder in retirement window")
    if holder and holder.retention_risk == "HIGH":
        urgent_reasons.append("holder retention risk high")
    urgent = bool(urgent_reasons)
    if s["ready_now"] and risk.level == "LOW":
        typ, why, due = "BUILD", "A Ready Now successor exists; keep developing the bench and monitor.", 365
    elif s["ready_now"]:
        typ, why, due = "BUILD", "A Ready Now successor exists; close remaining gaps through a targeted development plan.", 270
    elif s["ready_soon"] and urgent:
        typ, why, due = "BORROW", (f"Successors are 1-2 years from ready but the gap is urgent ({', '.join(urgent_reasons)}): "
                                   "arrange interim cover (acting / secondment / interim hire) while building the Ready Soon successor."), 90
    elif s["ready_soon"]:
        typ, why, due = "BUILD", "Ready Soon successor(s) can be developed within the 1-2 year horizon; no urgent vacancy pressure.", 180
    elif urgent or s["successors"] == 0:
        typ, why, due = "BUY", ("No successor will be ready within 2 years"
                                + (f" and the gap is urgent ({', '.join(urgent_reasons)})" if urgent else "")
                                + ": start an external search / talent pipeline."), 120
    else:
        typ, why, due = "BUILD", "Only Ready Later successors and no urgency: invest in accelerated development.", 270
    gap = "; ".join(d["label"] for d in risk.drivers) or "Bench strength"
    lines = [f"Suggested 3Bs option for {role.title}: {typ}.", why,
             f"Time to readiness vs urgency: {s['ready_now']} Ready Now, {s['ready_soon']} Ready Soon, {s['ready_later']} Ready Later; "
             f"urgency {'high' if urgent else 'normal'}.", "The owner records the final decision; top roles need Programme Owner sign-off."]
    return create_suggestion(db, p, feature="advise_3b", subject_type="critical_role", subject_id=role.id,
                             facts={"stats": s, "urgent": urgent_reasons}, local_text="\n".join(lines),
                             structured={"decision_type": typ, "rationale": why, "gap_description": gap,
                                         "suggested_due_date": (date.today() + timedelta(days=due)).isoformat()},
                             evidence=[_role_link(role), ev("succession_slate", role.id, "Successor slate", f"/roles/{role.id}#succession")],
                             inferences=["Option derived from documented heuristics (A-19 / Q-BUS-19), not from external market data."],
                             started=t0)


# ======================================================================== 10. IDP drafter
def _apply_idp(db: Session, p: Principal, s: AISuggestion, final: dict) -> None:
    e = db.get(Employee, s.subject_id)
    if not employee_allowed(p, "idp.edit", e):
        raise forbidden("You cannot create development plans for this person")
    st = s.output["structured"]
    idp = IDP(employee_id=e.id, target_role_id=st.get("target_role_id"), title=final.get("title") or st["title"],
              objective=final.get("narrative") or st.get("objective"), gaps=st.get("gaps", []), status="DRAFT",
              owner_user_id=p.id, start_date=date.today(), target_date=date.fromisoformat(st["target_date"]),
              ai_suggestion_id=s.id, created_by_id=p.id)
    db.add(idp)
    db.flush()
    for a in st.get("activities", []):
        db.add(IDPActivity(idp_id=idp.id, category=a["category"], activity_type=a["activity_type"], title=a["title"],
                           description=a.get("description"), gap_ref=a.get("gap_ref"), owner_name=e.full_name,
                           milestone=a.get("milestone"), target_date=date.fromisoformat(a["target_date"]), created_by_id=p.id))


register("idp_draft", ("idp.edit",), _apply_idp, viewer=_view_emp("idp.view"))


def idp_draft(db: Session, p: Principal, e: Employee, role: CriticalRole | None) -> AISuggestion:
    t0 = time.perf_counter()
    sk = {s.skill: s.proficiency for s in db.execute(select(EmployeeSkill).where(EmployeeSkill.employee_id == e.id)).scalars()}
    gaps = []
    for r in (role.required_skills if role else []):
        cur = sk.get(r["skill"], 0)
        if cur < r["level"]:
            gaps.append({"skill": r["skill"], "current": cur, "required": r["level"]})
    ass = db.execute(select(Assessment).where(Assessment.employee_id == e.id, Assessment.extract_status == "CONFIRMED")
                     .order_by(Assessment.assessment_date.desc())).scalars().first()
    for d in (ass.development_areas if ass else [])[:2]:
        name = d.split(":")[0].strip()
        if name not in {g["skill"] for g in gaps}:
            gaps.append({"skill": name, "current": None, "required": None, "source": "assessment"})
    if not gaps:
        gaps.append({"skill": "Broader leadership exposure", "current": None, "required": None, "source": "default"})
    today = date.today()
    acts = []
    for i, g in enumerate(gaps[:3]):
        acts.append({"category": "EXPERIENCE", "activity_type": "STRETCH_ASSIGNMENT", "gap_ref": g["skill"],
                     "title": f"Stretch assignment building {g['skill']}", "milestone": "Deliverable agreed with manager",
                     "target_date": (today + timedelta(days=120 + 60 * i)).isoformat()})
    if role:
        acts.append({"category": "EXPERIENCE", "activity_type": "ACTING", "gap_ref": gaps[0]["skill"],
                     "title": f"Acting / deputising as {role.title} during planned absences", "milestone": "At least 4 weeks acting",
                     "target_date": (today + timedelta(days=240)).isoformat()})
    acts.append({"category": "EXPOSURE", "activity_type": "MENTORING", "gap_ref": gaps[0]["skill"],
                 "title": "Monthly mentoring with a senior leader" + (f" (current {role.title})" if role else ""),
                 "milestone": "6 sessions completed", "target_date": (today + timedelta(days=180)).isoformat()})
    acts.append({"category": "EXPOSURE", "activity_type": "COACHING", "gap_ref": gaps[-1]["skill"],
                 "title": "Executive coaching focused on " + gaps[-1]["skill"], "milestone": "Coaching goals reviewed",
                 "target_date": (today + timedelta(days=210)).isoformat()})
    acts.append({"category": "EDUCATION", "activity_type": "TRAINING", "gap_ref": gaps[-1]["skill"],
                 "title": f"Formal programme: {gaps[-1]['skill']}", "milestone": "Programme completed",
                 "target_date": (today + timedelta(days=300)).isoformat()})
    n = Counter(a["category"] for a in acts)
    title = f"Development plan towards {role.title}" if role else f"Development plan — {e.full_name}"
    lines = [f"Draft 70-20-10 plan for {e.full_name}" + (f" towards {role.title}." if role else "."),
             "Gaps: " + "; ".join(f"{g['skill']}" + (f" ({g['current']}→{g['required']})" if g.get("required") else "") for g in gaps) + ".",
             f"Mix: {n['EXPERIENCE']} experience (≈70%), {n['EXPOSURE']} exposure (≈20%), {n['EDUCATION']} education (≈10%) activities."]
    lines += [f"- [{a['category'].title()}] {a['title']} — by {a['target_date']}" for a in acts]
    lines.append("Manager and employee agree the plan before it starts.")
    ev_list = [_emp_link(e)] + ([_role_link(role)] if role else []) + ([ev("assessment", ass.id, f"Assessment {ass.assessment_date}", f"/talent/{e.id}#assessments")] if ass else [])
    return create_suggestion(db, p, feature="idp_draft", subject_type="employee", subject_id=e.id,
                             facts={"gaps": gaps, "activities": acts}, local_text="\n".join(lines),
                             structured={"title": title, "objective": lines[0], "gaps": gaps, "activities": acts,
                                         "target_role_id": role.id if role else None, "target_date": (today + timedelta(days=365)).isoformat()},
                             evidence=ev_list, missing=[] if role else ["No target role — gaps based on assessment only"], started=t0)


# ======================================================================== 11. cycle progress summary
register("cycle_summary", (), None, viewer=lambda p, s, db: p.has("governance.view") or p.has("review.view"))


def cycle_summary(db: Session, p: Principal, cycle: ReviewCycle, governance: dict) -> AISuggestion:
    t0 = time.perf_counter()
    g = governance
    lines = [f"Progress summary — {cycle.name} ({cycle.status.lower().replace('_', ' ')}), as of {date.today()}.",
             f"Placements: {g['placements']['total']} ({g['placements'].get('FINAL', 0)} final, {g['placements'].get('PROPOSED', 0)} proposed, "
             f"{g['placements'].get('CALIBRATED', 0)} calibrated).",
             f"Critical roles: {g['roles']['approved']} approved, {g['roles']['proposed']} awaiting approval.",
             f"Successor slates: {g['slates'].get('APPROVED', 0)} approved, {g['slates'].get('SUBMITTED', 0) + g['slates'].get('REVIEWED', 0)} awaiting approval, "
             f"{g['slates'].get('DRAFT', 0)} in draft.",
             f"Actions: {g['actions']['open']} open 3Bs actions, {g['actions']['overdue']} overdue; "
             f"{g['idp_activities_overdue']} overdue IDP activities.",
             f"Done-when checks: {len(g['checks']['high_risk_without_action'])} high-risk role(s) without an owned action; "
             f"{len(g['checks']['ready_soon_without_idp'])} Ready Soon successor(s) without an IDP."]
    return create_suggestion(db, p, feature="cycle_summary", subject_type="review_cycle", subject_id=cycle.id,
                             facts={k: g[k] for k in ("placements", "roles", "slates", "actions")}, local_text="\n".join(lines),
                             structured={"title": f"Cycle progress — {cycle.name}"},
                             evidence=[ev("review_cycle", cycle.id, cycle.name, f"/reviews/{cycle.id}"), ev("governance", 0, "Governance tracker", "/governance")],
                             started=t0)


# ======================================================================== 12. ask-a-question assistant
register("ask", (), None)

EXAMPLES = ["Which Finance roles have no Ready Now successor?", "Which roles are high risk?", "Which roles have no emergency backup?",
            "Which roles have no successor?", "Who is named on the most slates?", "Which 3Bs actions are overdue?",
            "Which Ready Soon successors have no IDP?", "How many critical roles are there in Energy & Industry Co.?",
            "Who are the stars (box 9) in the last review?"]


def _filters(db: Session, q: str) -> tuple[list[int], list[int], list[str], list[str]]:
    ql = q.lower()
    ents, fns, lvls, labels = [], [], [], []
    for e in db.execute(select(Entity)).scalars():
        words = [e.code.lower(), e.name.lower(), e.name.lower().split()[0]]
        if any(re.search(rf"\b{re.escape(w)}\b", ql) for w in words if len(w) > 2):
            ents.append(e.id)
            labels.append(e.name)
    for f in db.execute(select(Function)).scalars():
        if re.search(rf"\b{re.escape(f.name.lower())}\b", ql) or (f.code.lower() in ("hr", "it") and re.search(rf"\b{f.code.lower()}\b", ql)):
            fns.append(f.id)
            labels.append(f.name)
    for lv in re.findall(r"\bl([1-5])\b", ql):
        lvls.append(f"L{lv}")
        labels.append(f"L{lv}")
    return ents, fns, lvls, labels


def ask(db: Session, p: Principal, question: str) -> AISuggestion:
    t0 = time.perf_counter()
    q = question.strip()[:500]
    ql = q.lower()
    role_scope = p.require("ai.assistant") and p.scope("role.view")
    if role_scope is None:
        raise forbidden()
    ents, fns, lvls, flabels = _filters(db, q)
    stmt = select(CriticalRole).where(CriticalRole.status == "APPROVED", role_scope.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id))
    if ents:
        stmt = stmt.where(CriticalRole.entity_id.in_(ents))
    if fns:
        stmt = stmt.where(CriticalRole.function_id.in_(fns))
    if lvls:
        stmt = stmt.join(JobLevel, JobLevel.id == CriticalRole.level_id).where(JobLevel.code.in_(lvls))
    roles = db.execute(stmt.order_by(CriticalRole.code)).unique().scalars().all()
    counts = successor_slate_counts(db)
    scope_note = f" (filtered: {', '.join(flabels)})" if flabels else ""
    answer, rows, intent = None, [], None
    injection = bool(INJECTION_RE.search(q))

    def role_rows(rs, extra=lambda r, k: ""):
        return [{"label": f"{r.code} {r.title} — {r.entity.name}" + extra(r, k), "link": f"/roles/{r.id}", "type": "critical_role", "id": r.id} for r, k in rs]

    risks = None

    def all_risks():
        nonlocal risks
        risks = risks or [(r, compute_role_risk(db, r, counts)) for r in roles]
        return risks

    if re.search(r"ready\s*now", ql) and re.search(r"\b(no|without|lack|missing)\b", ql):
        intent = "roles_without_ready_now"
        hit = [(r, k) for r, k in all_risks() if k.stats["ready_now"] == 0]
        answer = f"{len(hit)} of {len(roles)} critical roles you can see{scope_note} have no Ready Now successor."
        rows = role_rows(hit, lambda r, k: f" ({k.stats['successors']} successor(s), best: {'Ready Soon' if k.stats['ready_soon'] else 'Ready Later' if k.stats['ready_later'] else 'none'})")
    elif "backup" in ql:
        intent = "roles_without_backup"
        hit = [(r, k) for r, k in all_risks() if not k.stats["has_backup"]]
        answer = f"{len(hit)} of {len(roles)} critical roles{scope_note} have no emergency backup named."
        rows = role_rows(hit)
    elif re.search(r"\b(no|without)\b.*\bsuccessors?\b", ql):
        intent = "roles_without_successor"
        hit = [(r, k) for r, k in all_risks() if k.stats["successors"] == 0]
        answer = f"{len(hit)} critical role(s){scope_note} have no successor named."
        rows = role_rows(hit)
    elif "risk" in ql:
        intent = "high_risk_roles"
        level = "MEDIUM" if "medium" in ql else "LOW" if re.search(r"\blow\b", ql) else "HIGH"
        hit = [(r, k) for r, k in all_risks() if k.level == level]
        answer = f"{len(hit)} critical role(s){scope_note} are currently assessed {level} risk (rule-based; confirmed level shown where approved)."
        rows = role_rows(hit, lambda r, k: f" — drivers: {', '.join(d['label'] for d in k.drivers[:2])}" + (f"; confirmed {r.risk_level}" if r.risk_level else ""))
    elif re.search(r"most (slates|roles)|many roles|named on", ql):
        intent = "overused_successors"
        card = p.scope("card.view")
        top = sorted(counts.items(), key=lambda x: -x[1])[:10]
        emps = {e.id: e for e in db.execute(select(Employee).where(Employee.id.in_([i for i, _ in top]))).unique().scalars()}
        top = [(i, n) for i, n in top if card and card.allows(emps[i].entity_id, i) and n >= 2]
        answer = f"{len(top)} people you can see are named on 2 or more slates."
        rows = [{"label": f"{emps[i].full_name} — {n} slates", "link": f"/talent/{i}", "type": "employee", "id": i} for i, n in top]
    elif "overdue" in ql:
        intent = "overdue_actions"
        b3 = p.scope("b3.view")
        acts = db.execute(select(Action3B, CriticalRole).join(CriticalRole, CriticalRole.id == Action3B.critical_role_id).where(
            Action3B.status.in_(("PROPOSED", "APPROVED", "IN_PROGRESS")), Action3B.due_date < date.today(),
            b3.filter(CriticalRole.entity_id, CriticalRole.incumbent_employee_id) if b3 else false())).unique().all()
        answer = f"{len(acts)} 3Bs action(s) are overdue."
        rows = [{"label": f"{a.decision_type} for {r.code} {r.title} — due {a.due_date}", "link": "/actions", "type": "action_3b", "id": a.id} for a, r in acts]
    elif "idp" in ql or "development plan" in ql:
        intent = "ready_soon_without_idp"
        card = p.scope("card.view") or p.scope("idp.view")
        sub = select(IDP.employee_id).where(IDP.status != "CANCELLED")
        hits = db.execute(select(SlateEntry, Employee).join(Employee, Employee.id == SlateEntry.employee_id).where(
            SlateEntry.readiness == "READY_SOON", SlateEntry.status != "REMOVED", ~SlateEntry.employee_id.in_(sub),
            card.filter(Employee.entity_id, Employee.id) if card else false())).unique().all()
        seen = {}
        for se, e in hits:
            seen.setdefault(e.id, e)
        answer = f"{len(seen)} Ready Soon successor(s) you can see have no development plan."
        rows = [{"label": f"{e.full_name} — {e.job_title}", "link": f"/talent/{e.id}", "type": "employee", "id": e.id} for e in seen.values()]
    elif re.search(r"\b(star|box 9|top talent)\b", ql):
        intent = "stars"
        cyc = db.execute(select(ReviewCycle).where(ReviewCycle.status.in_(("SIGNED_OFF", "CLOSED"))).order_by(ReviewCycle.year.desc())).scalars().first()
        rv = p.scope("review.view")
        hits = [] if not (cyc and rv) else db.execute(select(NineBoxPlacement, Employee).join(Employee, Employee.id == NineBoxPlacement.employee_id).where(
            NineBoxPlacement.cycle_id == cyc.id, NineBoxPlacement.performance == 3, NineBoxPlacement.potential == 3,
            rv.filter(Employee.entity_id, Employee.id))).unique().all()
        answer = f"{len(hits)} people you can see were placed in box 9 (Star) in {cyc.name if cyc else 'the last signed-off cycle'}."
        rows = [{"label": f"{e.full_name} — {e.job_title}, {e.entity.name}", "link": f"/talent/{e.id}", "type": "employee", "id": e.id} for _, e in hits]
    elif re.search(r"how many|count|number of", ql) and "role" in ql:
        intent = "count_roles"
        answer = f"There are {len(roles)} approved critical roles you can see{scope_note}."
        rows = role_rows([(r, None) for r in roles])
    if answer is None:
        intent = "unknown"
        answer = ("I can only answer a fixed set of succession questions in this local demo (no language model is used). "
                  "Try one of the example questions.")
    if injection:
        answer += "\nNote: parts of your question looked like instructions to the assistant and were ignored."
    text = answer + ("\n" + "\n".join(f"- {r['label']}" for r in rows[:25]) if rows else "")
    if len(rows) > 25:
        text += f"\n…and {len(rows) - 25} more."
    return create_suggestion(db, p, feature="ask", subject_type="question", subject_id=None,
                             facts={"intent": intent, "count": len(rows)}, local_text=text,
                             structured={"question": q, "intent": intent, "rows": rows, "examples": EXAMPLES if intent == "unknown" else []},
                             evidence=[ev(r["type"], r["id"], r["label"], r["link"]) for r in rows[:25]],
                             inferences=["Answers are computed only from records your role and entity allow you to see."],
                             quick=True, started=t0)
