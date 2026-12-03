"""Admin-configurable business settings (PDF p3: rating scales, readiness definitions,
review cycles). Defaults implement ASSUMPTIONS A-08, A-11..A-18 and are editable."""
from sqlalchemy.orm import Session

from app.models import AppSetting

DEFAULT_SETTINGS: dict[str, tuple[dict, str]] = {
    "readiness_bands": ({"bands": [
        {"code": "READY_NOW", "label": "Ready Now", "min_years": 0, "max_years": 1},
        {"code": "READY_SOON", "label": "Ready Soon", "min_years": 1, "max_years": 2},
        {"code": "READY_LATER", "label": "Ready Later", "min_years": 3, "max_years": 5},
    ]}, "Readiness bands (PDF p7). 2-3 years undefined — see OPEN_QUESTIONS Q-BUS-01."),
    "performance_scale": ({"min": 1, "max": 5, "labels": {
        "1": "Unsatisfactory", "2": "Partially meets", "3": "Meets", "4": "Exceeds", "5": "Outstanding"},
        "nine_box_bands": {"1": 1, "2": 1, "3": 2, "4": 3, "5": 3}},
        "Annual performance rating scale and mapping to 9-box performance band (A-12)."),
    "potential_scale": ({"values": ["LOW", "MEDIUM", "HIGH"], "nine_box_bands": {"LOW": 1, "MEDIUM": 2, "HIGH": 3}},
                        "Potential rating scale (A-12)."),
    "nine_box_labels": ({"labels": {
        "1": "Talent Risk", "2": "Inconsistent Player", "3": "Rough Diamond",
        "4": "Effective Contributor", "5": "Core Player", "6": "High Potential",
        "7": "Trusted Professional", "8": "High Performer", "9": "Star"},
        "box_formula": "box = (potential-1)*3 + performance  (1..3 each)"},
        "9-box labels (A-11). Box 1 = low perf/low potential, 9 = high/high."),
    "criticality_criteria": ({"criteria": [
        {"key": "strategic_importance", "label": "Strategic importance"},
        {"key": "business_impact", "label": "Business impact"},
        {"key": "vacancy_risk", "label": "Vacancy risk"},
        {"key": "continuity_need", "label": "Continuity need"}], "min": 1, "max": 5},
        "Four critical-role criteria (PDF p7), 1-5 scale (A-13)."),
    "risk_rules": ({
        "points": {"vacancy_risk_high": 2, "continuity_need_high": 1, "no_ready_now": 2, "no_successor": 3,
                   "no_backup": 1, "retirement_window": 1, "holder_retention_high": 2, "successor_overused": 1},
        "high_threshold": 5, "medium_threshold": 3, "criterion_high": 4,
        "retirement_age": 60, "retirement_window_months": 24, "successor_overuse_count": 3},
        "Succession risk scoring rules (A-14..A-16)."),
    "top_roles": ({"level_codes": ["L1", "L2"], "include_high_risk": True},
                  "Roles needing Programme Owner sign-off of 3Bs (A-18)."),
    "leadership_principles": ({"principles": [
        "Integrity", "Customer focus", "Collaboration", "Accountability", "Innovation", "Developing people"]},
        "Placeholder ALJ leadership principles for values notes (A-38, Q-BUS-17)."),
    "employee_visibility": ({"employee_can_see_succession": False},
                            "Employees do not see succession status / 9-box unless ALJ decides (PDF p3)."),
    "evidence_rules": ({"min_items": 1, "ready_now_requires": ["PERFORMANCE", "ASSESSMENT"]},
                       "Minimum readiness evidence (Q-BUS-18 interim)."),
}


def get_setting(db: Session, key: str) -> dict:
    row = db.get(AppSetting, key)
    if row is not None:
        return row.value
    return DEFAULT_SETTINGS[key][0]


def seed_settings(db: Session) -> None:
    for key, (value, desc) in DEFAULT_SETTINGS.items():
        if db.get(AppSetting, key) is None:
            db.add(AppSetting(key=key, value=value, description=desc))
