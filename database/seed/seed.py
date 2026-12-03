"""Deterministic FICTIONAL sample data for the ALJ Succession POC (PDF §7.1).

Shape: 4 entities, ~200 employees, ~30 critical roles across Group / Finance / HR,
performance history 2023-2025, assessments (with generated PDF reports), one completed
(signed-off) review cycle and one open cycle, demo users for all 8 roles.

No real people or real employee data. Run:
    cd backend && .venv\\Scripts\\python.exe ..\\database\\seed\\seed.py --reset
--reset TRUNCATES all POC tables in the configured database (POC data only).
"""
import argparse
import random
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from sqlalchemy import text  # noqa: E402

from app.core.db import Base, SessionLocal, get_engine, init_engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import (  # noqa: E402
    IDP, Action3B, ApprovalRecord, Assessment, AssessorAssignment, CalibrationChange, CriticalRole,
    CycleParticipant, Employee, EmployeeSkill, Entity, Experience, Function, IDPActivity, JobLevel,
    NineBoxPlacement, PerformanceRecord, PotentialRecord, ReadinessEvidence, ReviewCycle, Role,
    RolePermission, SlateEntry, StoredFile, SuccessionSlate, User, UserEntity, UserRole, ValuesNote,
)
from app.policy.matrix import MATRIX, ROLE_META  # noqa: E402
from app.providers.documents import render_assessment_pdf  # noqa: E402
from app.providers.storage import LocalStorage  # noqa: E402
from app.services.risk import compute_role_risk, criticality, successor_slate_counts  # noqa: E402
from app.services.settings_service import seed_settings  # noqa: E402

DEMO_PASSWORD = "Demo@2026!"  # LOCAL DEMO ONLY — fictional accounts
DOMAIN = "sample-alj.example.com"
TODAY = date(2026, 11, 30)
R = random.Random(20261130)

ENTITIES = [("GRP", "Group Corporate", "Jeddah"), ("ADC", "Automotive Distribution Co.", "Riyadh"),
            ("EIC", "Energy & Industry Co.", "Dammam"), ("FSC", "Financial Services Co.", "Dubai")]
FUNCTIONS = [("EXE", "Executive"), ("FIN", "Finance"), ("HR", "Human Resources"), ("OPS", "Operations"),
             ("SAL", "Sales & Marketing"), ("IT", "Technology")]
LEVELS = [("L1", "Group ExCo", 1), ("L2", "Entity President / CEO", 2), ("L3", "Director", 3),
          ("L4", "Senior Manager", 4), ("L5", "Manager / Professional", 5)]
GRADES = {"L1": "G18", "L2": "G17", "L3": "G15", "L4": "G13", "L5": "G11"}
AGE = {"L1": (50, 63), "L2": (47, 60), "L3": (40, 58), "L4": (33, 52), "L5": (25, 45)}

TITLES = {
    "FIN": {"L1": ["Group Chief Financial Officer"], "G3": ["Group Financial Controller", "Group Treasury Director"],
            "L3": ["Finance Director"], "L4": ["Financial Controller", "Treasury Manager", "FP&A Manager", "Tax Manager"],
            "L5": ["Senior Accountant", "Financial Analyst", "Treasury Analyst"]},
    "HR": {"L1": ["Group Chief Human Resources Officer"], "G3": ["Group Head of Talent", "Group Head of Reward"],
           "L3": ["HR Director"], "L4": ["Talent Manager", "HR Business Partner", "Reward Manager", "L&D Manager"],
           "L5": ["HR Specialist", "Talent Specialist", "Recruiter"]},
    "OPS": {"L1": ["Group Chief Operating Officer"], "G3": ["Group Head of Operational Excellence", "Group Head of Procurement"],
            "L3": ["Operations Director"], "L4": ["Operations Manager", "Supply Chain Manager", "Plant Manager"],
            "L5": ["Operations Supervisor", "Supply Chain Analyst", "Logistics Specialist"]},
    "SAL": {"L1": ["Group Chief Marketing Officer"], "G3": ["Group Head of Brand", "Group Head of Customer Experience"],
            "L3": ["Sales & Marketing Director"], "L4": ["Regional Sales Manager", "Marketing Manager", "Key Account Manager"],
            "L5": ["Sales Executive", "Marketing Specialist", "Account Executive"]},
    "IT": {"L1": ["Group Chief Information Officer"], "G3": ["Group Head of Digital", "Group Head of Cyber Security"],
           "L3": ["IT Director"], "L4": ["IT Infrastructure Manager", "Applications Manager", "Data Manager"],
           "L5": ["Systems Analyst", "Data Analyst", "IT Engineer"]},
}
SKILLS = {
    "FIN": ["Financial planning & analysis", "Treasury management", "IFRS reporting", "Tax", "Financial risk management", "M&A"],
    "HR": ["Talent management", "Reward & benefits", "Organisation design", "Employee relations", "Learning & development", "HR analytics"],
    "OPS": ["Supply chain", "Lean operations", "Procurement", "Health & safety", "Asset management", "Project management"],
    "SAL": ["Commercial strategy", "Brand management", "Key account management", "Digital marketing", "Pricing", "Customer experience"],
    "IT": ["Enterprise architecture", "Cyber security", "Data & analytics", "ERP systems", "Cloud platforms", "Digital transformation"],
    "EXE": ["Strategy", "P&L ownership", "Board relations", "Mergers & acquisitions", "Government relations", "Transformation"],
}
LEADERSHIP = ["Strategic leadership", "People leadership", "Stakeholder management", "Change management",
              "Commercial acumen", "Governance & compliance"]
FIRST_M = ["Omar", "Khalid", "Faisal", "Ahmed", "Yousef", "Tariq", "Hassan", "Sami", "Rami", "Nabil", "Ziad", "Karim",
           "Majed", "Adel", "Fahad", "Saeed", "Walid", "Imran", "Daniel", "Marco", "Rahul", "Arjun", "James", "Thomas",
           "Luca", "Hamza", "Bilal", "Anas", "Nasser", "Ibrahim", "Mazen", "Talal"]
FIRST_F = ["Layla", "Noura", "Sara", "Huda", "Reem", "Dana", "Lina", "Maha", "Rania", "Aisha", "Hala", "Mariam",
           "Yara", "Salma", "Nada", "Priya", "Anna", "Sofia", "Elena", "Hana", "Lama", "Joud", "Rana", "Dina", "Amira"]
LAST = ["Qasimi", "Haddad", "Nasser", "Farouk", "Saleh", "Mansour", "Rahman", "Karimi", "Darwish", "Amin", "Khoury",
        "Bakr", "Hamdan", "Zahid", "Rashed", "Sultan", "Fayed", "Aziz", "Mehta", "Pereira", "Rossi", "Novak",
        "Fischer", "Silva", "Okafor", "Tan", "Kapoor", "Jaber", "Shami", "Lutfi", "Barakat", "Sabbagh"]
NATIONALITY = [("Saudi", 50), ("Other GCC", 10), ("Arab (non-GCC)", 15), ("South Asian", 12), ("European", 8), ("Other", 5)]
PROVIDERS = ["Northstar Leadership Insights (fictional)", "Meridian Assessment Partners (fictional)"]


def wchoice(pairs):
    return R.choices([p[0] for p in pairs], weights=[p[1] for p in pairs])[0]


class Gen:
    def __init__(self, db):
        self.db = db
        self.emp_seq = 1000
        self.used_names: set[str] = set()
        self.latent: dict[int, float] = {}

    # ------------------------------------------------------------------ reference data
    def reference(self):
        db = self.db
        self.entities = {}
        for code, name, _ in ENTITIES:
            e = Entity(code=code, name=name)
            db.add(e)
            self.entities[code] = e
        self.functions = {c: Function(code=c, name=n) for c, n in FUNCTIONS}
        self.levels = {c: JobLevel(code=c, name=n, rank=r) for c, n, r in LEVELS}
        db.add_all([*self.functions.values(), *self.levels.values()])
        for code, (name, desc, scope) in ROLE_META.items():
            db.add(Role(code=code, name=name, description=desc, default_scope=scope))
        db.flush()
        for role, perms in MATRIX.items():
            for perm, scope in perms.items():
                db.add(RolePermission(role_code=role, permission=perm, scope=scope))
        seed_settings(db)
        db.flush()

    # ------------------------------------------------------------------ people
    def person(self, ent: str, fn: str, lvl: str, title: str, manager: Employee | None, *, female_bias=0.3,
               age: int | None = None) -> Employee:
        female = R.random() < (female_bias * (0.6 if lvl in ("L1", "L2") else 1.0))
        while True:
            first = R.choice(FIRST_F if female else FIRST_M)
            last = R.choice(LAST)
            if f"{first} {last}" not in self.used_names:
                break
            last = f"{last}-{R.choice(LAST)}"
            if f"{first} {last}" not in self.used_names:
                break
        self.used_names.add(f"{first} {last}")
        lo, hi = AGE[lvl]
        age = age or R.randint(lo, hi)
        dob = date(TODAY.year - age, R.randint(1, 12), R.randint(1, 28))
        tenure = R.randint(1, max(2, min(22, age - 24)))
        loc = dict((c, l) for c, _, l in ENTITIES)[ent] if R.random() < 0.75 else R.choice(["Jeddah", "Riyadh", "Dubai", "Dammam"])
        self.emp_seq += 1
        e = Employee(
            employee_no=f"E{self.emp_seq}", first_name=first, last_name=last, full_name=f"{first} {last}",
            email=f"{first}.{last}.{self.emp_seq}@{DOMAIN}".lower().replace(" ", ""), job_title=title,
            grade=GRADES[lvl], entity_id=self.entities[ent].id, function_id=self.functions[fn].id,
            level_id=self.levels[lvl].id, manager_id=manager.id if manager else None, location=loc,
            hire_date=TODAY - timedelta(days=365 * tenure + R.randint(0, 300)), date_of_birth=dob,
            gender="F" if female else "M", nationality_group=wchoice(NATIONALITY),
            retention_risk=wchoice([("LOW", 70), ("MEDIUM", 22), ("HIGH", 8)]),
            willing_to_relocate=R.random() < 0.45,
            mobility_notes=R.choice([None, "Open to GCC moves", "Prefers to remain in current city", "Open to international assignment"]),
            career_aspirations=R.choice([None, f"Progress to a broader {dict(FUNCTIONS)[fn]} leadership role",
                                         "Gain P&L responsibility within 3 years", "Move into a group-level role",
                                         "Deepen specialist expertise"]),
        )
        self.db.add(e)
        self.db.flush()
        self.latent[e.id] = R.gauss(0.25 if lvl in ("L1", "L2", "L3") else 0, 0.9)
        e._fn, e._lvl, e._ent = fn, lvl, ent  # transient helpers
        return e

    def org(self):
        self.by_key: dict[str, Employee] = {}
        ceo = self.person("GRP", "EXE", "L1", "Group Chief Executive Officer", None, age=61)
        self.by_key["GRP.CEO"] = ceo
        self.all: list[Employee] = [ceo]
        self.l4_pool: list[Employee] = []
        # Group corporate functions
        for fn in ("FIN", "HR", "OPS", "SAL", "IT"):
            head = self.person("GRP", fn, "L1", TITLES[fn]["L1"][0], ceo, age=R.choice([52, 55, 59, 60]) if fn != "HR" else 54)
            self.by_key[f"GRP.{fn}.L1"] = head
            self.all.append(head)
            for i, t3 in enumerate(TITLES[fn]["G3"]):
                d = self.person("GRP", fn, "L3", t3, head)
                self.by_key[f"GRP.{fn}.L3.{i}"] = d
                self.all.append(d)
                t4 = TITLES[fn]["L4"][i % len(TITLES[fn]["L4"])]
                m = self.person("GRP", fn, "L4", f"Group {t4}", d)
                self.by_key[f"GRP.{fn}.L4.{i}"] = m
                self.all.append(m)
                self.l4_pool.append(m)
                for _ in range(2):
                    self.all.append(self.person("GRP", fn, "L5", R.choice(TITLES[fn]["L5"]), m))
        # Subsidiaries
        for ent in ("ADC", "EIC", "FSC"):
            pres = self.person(ent, "EXE", "L2", f"President & CEO, {self.entities[ent].name}", ceo)
            self.by_key[f"{ent}.PRES"] = pres
            self.all.append(pres)
            for fn in ("FIN", "HR", "OPS", "SAL", "IT"):
                d = self.person(ent, fn, "L3", TITLES[fn]["L3"][0], pres)
                self.by_key[f"{ent}.{fn}.L3"] = d
                self.all.append(d)
                for i in range(2):
                    m = self.person(ent, fn, "L4", TITLES[fn]["L4"][i], d)
                    self.by_key[f"{ent}.{fn}.L4.{i}"] = m
                    self.all.append(m)
                    self.l4_pool.append(m)
                    for _ in range(3 if fn in ("OPS", "SAL") else 2):
                        self.all.append(self.person(ent, fn, "L5", R.choice(TITLES[fn]["L5"]), m))
        while len(self.all) < 200:
            m = R.choice(self.l4_pool)
            self.all.append(self.person(m._ent, m._fn, "L5", R.choice(TITLES[m._fn]["L5"]), m))
        # deliberate risk signals for demos
        self.by_key["GRP.CEO"].retention_risk = "LOW"
        self.by_key["EIC.OPS.L3"].retention_risk = "HIGH"
        self.by_key["FSC.FIN.L3"].retention_risk = "HIGH"

    def history(self):
        db = self.db
        for e in self.all:
            t = self.latent[e.id]
            for yr in (2023, 2024, 2025):
                rating = max(1, min(5, round(3 + 0.85 * t + R.gauss(0, 0.55) + (yr - 2024) * 0.1)))
                db.add(PerformanceRecord(employee_id=e.id, year=yr, rating=rating,
                                         comments=R.choice([None, "Delivered key objectives", "Strong year", "Mixed delivery against plan"])))
            pot_score = t + (0.4 if e._lvl in ("L4", "L5") else 0) - (0.5 if e._lvl == "L1" else 0) + R.gauss(0, 0.4)
            pot = "HIGH" if pot_score > 0.7 else "MEDIUM" if pot_score > -0.4 else "LOW"
            db.add(PotentialRecord(employee_id=e.id, year=2025, potential=pot))
            e._pot = pot
            fn_skills = SKILLS[e._fn]
            base = {"L1": 4, "L2": 4, "L3": 4, "L4": 3, "L5": 2}[e._lvl]
            for sk in R.sample(fn_skills, 3) + R.sample(LEADERSHIP, 2):
                db.add(EmployeeSkill(employee_id=e.id, skill=sk, proficiency=max(1, min(5, base + round(0.6 * t + R.gauss(0, 0.6))))))
            start = e.hire_date
            prior_years = R.randint(2, 8)
            db.add(Experience(employee_id=e.id, title=R.choice(TITLES[e._fn]["L5"] if e._fn != "EXE" else ["General Manager"]),
                              organisation=R.choice(["Gulf Trading Group (fictional)", "Peninsula Industries (fictional)",
                                                     "Coastline Bank (fictional)", "Desert Logistics (fictional)"]),
                              is_internal=False, start_date=start - timedelta(days=365 * prior_years), end_date=start - timedelta(days=15),
                              description="Prior external role (fictional)"))
            mid = start + (TODAY - start) / 2
            if (TODAY - start).days > 4 * 365:
                db.add(Experience(employee_id=e.id, title=f"Previous internal role — {dict(FUNCTIONS)[e._fn]}",
                                  organisation=self.entities[e._ent].name, is_internal=True, start_date=start,
                                  end_date=mid, description="Internal role (fictional)"))
                start = mid + timedelta(days=1)
            db.add(Experience(employee_id=e.id, title=e.job_title, organisation=self.entities[e._ent].name,
                              is_internal=True, start_date=start, end_date=None, description="Current role"))
        db.flush()

    # ------------------------------------------------------------------ users
    def users(self):
        db = self.db
        pw = hash_password(DEMO_PASSWORD)
        ent = self.entities
        k = self.by_key

        def mk(email, name, roles, ents=(), emp=None):
            u = User(email=f"{email}@{DOMAIN}", full_name=name, password_hash=pw, employee_id=emp.id if emp else None)
            u.roles = [UserRole(role_code=r) for r in roles]
            u.entities = [UserEntity(entity_id=ent[c].id) for c in ents]
            db.add(u)
            db.flush()
            return u

        all_ents = [c for c, _, _ in ENTITIES]
        self.u = {
            "admin": mk("admin", "System Administrator (demo)", ["ADMIN"]),
            "po": mk("programme.owner", k["GRP.HR.L1"].full_name, ["PROG_OWNER", "EMPLOYEE"], all_ents, k["GRP.HR.L1"]),
            "tl": mk("talent.lead", k["GRP.HR.L3.0"].full_name, ["TALENT_LEAD", "EMPLOYEE"], all_ents, k["GRP.HR.L3.0"]),
            "hrbp_eic": mk("hrbp.energy", k["EIC.HR.L3"].full_name, ["HRBP", "EMPLOYEE"], ["EIC"], k["EIC.HR.L3"]),
            "hrbp_fsc": mk("hrbp.finserv", k["FSC.HR.L3"].full_name, ["HRBP", "EMPLOYEE"], ["FSC"], k["FSC.HR.L3"]),
            "exec_grp": mk("exec.group", k["GRP.CEO"].full_name, ["EXEC", "LINE_MGR", "EMPLOYEE"], all_ents, k["GRP.CEO"]),
            "exec_adc": mk("exec.automotive", k["ADC.PRES"].full_name, ["EXEC", "LINE_MGR", "EMPLOYEE"], ["ADC"], k["ADC.PRES"]),
            "lm": mk("line.manager", k["EIC.FIN.L3"].full_name, ["LINE_MGR", "EMPLOYEE"], ["EIC"], k["EIC.FIN.L3"]),
            "emp": mk("employee", k["EIC.FIN.L4.0"].full_name, ["EMPLOYEE"], ["EIC"], k["EIC.FIN.L4.0"]),
            "assessor": mk("assessor", "Assessment Partner (demo, fictional provider)", ["ASSESSOR"]),
        }
        ent["GRP"].data_owner_user_id = self.u["tl"].id
        ent["ADC"].data_owner_user_id = self.u["tl"].id
        ent["EIC"].data_owner_user_id = self.u["hrbp_eic"].id
        ent["FSC"].data_owner_user_id = self.u["hrbp_fsc"].id
        db.flush()

    # ------------------------------------------------------------------ critical roles
    def roles(self):
        db, k = self.db, self.by_key
        specs = [("GRP.CEO", 5, 5), *[(f"GRP.{f}.L1", 5, 4) for f in ("FIN", "HR", "OPS", "IT")],
                 ("GRP.FIN.L3.0", 4, 4), ("GRP.FIN.L3.1", 4, 4), ("GRP.HR.L3.0", 4, 3), ("GRP.HR.L3.1", 3, 3)]
        for ent in ("ADC", "EIC", "FSC"):
            specs += [(f"{ent}.PRES", 5, 5), (f"{ent}.FIN.L3", 4, 4), (f"{ent}.HR.L3", 4, 3), (f"{ent}.OPS.L3", 4, 4),
                      (f"{ent}.FIN.L4.0", 3, 3), (f"{ent}.FIN.L4.1", 3, 3), (f"{ent}.HR.L4.0", 3, 3)]
        self.crit: list[CriticalRole] = []
        statuses = ["APPROVED"] * 26 + ["PROPOSED", "PROPOSED", "DRAFT", "RETURNED"]
        order = list(range(len(specs)))
        non_approved_idx = {order[-1], order[-2], order[-5], order[-9]}  # some FIN/HR L4 roles remain in workflow
        s_iter = iter(["PROPOSED", "PROPOSED", "DRAFT", "RETURNED"])
        for i, (key, si, bi) in enumerate(specs):
            inc = k[key]
            skills_pool = SKILLS[inc._fn]
            req = [{"skill": s, "level": 4 if inc._lvl in ("L1", "L2", "L3") else 3} for s in R.sample(skills_pool, 3)]
            req += [{"skill": s, "level": 4} for s in R.sample(LEADERSHIP, 2)]
            vr = R.choice([2, 3, 3, 4, 4, 5]) if key not in ("EIC.OPS.L3", "FSC.FIN.L3") else 5
            cn = R.choice([3, 4, 4, 5])
            status = next(s_iter) if i in non_approved_idx else "APPROVED"
            role = CriticalRole(
                code=f"CR-{i + 1:03d}", title=inc.job_title, entity_id=inc.entity_id, function_id=inc.function_id,
                level_id=inc.level_id, incumbent_employee_id=inc.id,
                description=f"Critical role: {inc.job_title} — {self.entities[inc._ent].name}.",
                requirements="Proven leadership at the next level down; track record of delivery; relevant functional depth.",
                required_skills=req, strategic_importance=si, business_impact=bi, vacancy_risk=vr, continuity_need=cn,
                criticality_score=0, status=status,
                proposed_by_id=(self.u["hrbp_eic"] if inc._ent == "EIC" else self.u["hrbp_fsc"] if inc._ent == "FSC" else self.u["tl"]).id,
                created_by_id=self.u["tl"].id)
            role.criticality_score = criticality(role)
            if status == "APPROVED":
                role.approved_by_id = self.u["po"].id
                role.approved_at = datetime(2025, 10, 15, 10, tzinfo=UTC)
            db.add(role)
            db.flush()
            role._key, role._inc = key, inc
            self.crit.append(role)
            db.add(ApprovalRecord(subject_type="critical_role", subject_id=role.id, action="SUBMIT", from_status="DRAFT",
                                  to_status="PROPOSED", user_id=role.proposed_by_id, comment="Proposed for critical role list")
                   if status != "DRAFT" else ApprovalRecord(subject_type="critical_role", subject_id=role.id, action="CREATE",
                                                            from_status=None, to_status="DRAFT", user_id=role.proposed_by_id))
            if status == "APPROVED":
                db.add(ApprovalRecord(subject_type="critical_role", subject_id=role.id, action="APPROVE", from_status="PROPOSED",
                                      to_status="APPROVED", user_id=self.u["po"].id, comment="Approved in 2025 cycle"))
            if status == "RETURNED":
                db.add(ApprovalRecord(subject_type="critical_role", subject_id=role.id, action="RETURN", from_status="PROPOSED",
                                      to_status="RETURNED", user_id=self.u["po"].id,
                                      comment="Please revisit the vacancy-risk score and add role requirements."))
        db.flush()

    # ------------------------------------------------------------------ slates
    def slates(self):
        db, k = self.db, self.by_key
        level_rank = {"L1": 1, "L2": 2, "L3": 3, "L4": 4, "L5": 5}
        perf = {pr.employee_id: pr.rating for pr in db.query(PerformanceRecord).filter(PerformanceRecord.year == 2025)}
        star = k["ADC.FIN.L3"]  # deliberately named on many slates ("same successor for many roles" flag)
        self.entries: list[SlateEntry] = []
        no_successor_keys = {"GRP.HR.L3.1", "FSC.OPS.L3"}
        for role in self.crit:
            if role.status != "APPROVED":
                continue
            inc = role._inc
            slate = SuccessionSlate(critical_role_id=role.id, status="APPROVED", created_by_id=self.u["tl"].id)
            db.add(slate)
            db.flush()
            if role._key in no_successor_keys:
                slate.status = "DRAFT"
                continue
            target = level_rank[inc._lvl]
            fn_match = (lambda e: e._fn == inc._fn) if inc._fn != "EXE" else (lambda e: True)
            pool = [e for e in self.all if e.id != inc.id and fn_match(e) and target < level_rank[e._lvl] <= target + 2
                    and (inc._ent == "GRP" or e._ent == inc._ent or R.random() < 0.15)]
            if inc._fn == "EXE":
                pool = [e for e in self.all if e.id != inc.id and level_rank[e._lvl] in (target + 1, target + 2)
                        and (inc._ent == "GRP" or e._ent == inc._ent)]
            pool.sort(key=lambda e: -(self.latent[e.id] + R.gauss(0, 0.3)))
            n = R.choice([1, 2, 2, 3, 3, 4])
            chosen = pool[:n]
            if role._key in ("GRP.FIN.L1", "GRP.FIN.L3.0", "GRP.FIN.L3.1", "ADC.PRES") and star not in chosen and star.id != inc.id:
                chosen = [star] + chosen[: max(0, n - 1)]
            backup_done = False
            for rank, cand in enumerate(chosen, start=1):
                gap = level_rank[cand._lvl] - target
                score = self.latent[cand.id] - (gap - 1) * 0.9 + R.gauss(0, 0.3)
                readiness = "READY_NOW" if score > 0.8 else "READY_SOON" if score > -0.2 else "READY_LATER"
                if cand is star:
                    readiness = "READY_NOW" if role._key != "GRP.FIN.L1" else "READY_SOON"
                if role._key in ("EIC.FIN.L3",) and cand is k["EIC.FIN.L4.0"]:
                    readiness = "READY_SOON"
                is_backup = not backup_done and readiness in ("READY_NOW", "READY_SOON") and R.random() < 0.85
                backup_done = backup_done or is_backup
                se = SlateEntry(slate_id=slate.id, employee_id=cand.id, readiness=readiness, is_emergency_backup=is_backup,
                                rank=rank, status="ACTIVE", nominated_by_id=self.u["lm"].id if inc._ent == "EIC" else self.u["tl"].id,
                                rationale=f"{cand.job_title} with relevant experience in {dict(FUNCTIONS)[cand._fn]}.",
                                created_by_id=self.u["tl"].id)
                db.add(se)
                db.flush()
                se._cand, se._role = cand, role
                self.entries.append(se)
                weak_evidence = role._key in ("EIC.OPS.L3", "GRP.IT.L1") and readiness == "READY_NOW"
                if weak_evidence:
                    db.add(ReadinessEvidence(slate_entry_id=se.id, evidence_type="NOTE",
                                             description="Manager view: ready to step up now."))
                else:
                    db.add(ReadinessEvidence(slate_entry_id=se.id, evidence_type="PERFORMANCE", ref_id=2025,
                                             description=f"2025 performance rating {perf.get(cand.id)}/5"))
                    db.add(ReadinessEvidence(slate_entry_id=se.id, evidence_type="EXPERIENCE",
                                             description=f"Current role: {cand.job_title}"))
            # ensure EIC Finance Director slate contains the demo employee
            if role._key == "EIC.FIN.L3" and k["EIC.FIN.L4.0"] not in chosen:
                cand = k["EIC.FIN.L4.0"]
                se = SlateEntry(slate_id=slate.id, employee_id=cand.id, readiness="READY_SOON", is_emergency_backup=not backup_done,
                                rank=len(chosen) + 1, status="ACTIVE", nominated_by_id=self.u["lm"].id,
                                rationale="Strong financial control background; needs broader leadership exposure.",
                                created_by_id=self.u["lm"].id)
                db.add(se)
                db.flush()
                se._cand, se._role = cand, role
                self.entries.append(se)
                db.add(ReadinessEvidence(slate_entry_id=se.id, evidence_type="PERFORMANCE", ref_id=2025,
                                         description=f"2025 performance rating {perf.get(cand.id)}/5"))
            if role._key in ("EIC.OPS.L3", "FSC.HR.L3", "GRP.IT.L1"):
                slate.status = "SUBMITTED"
        db.flush()

    # ------------------------------------------------------------------ assessments
    def assessments(self):
        db = self.db
        store = LocalStorage()
        subjects = {se._cand.id: se._cand for se in self.entries}
        for r in self.crit:
            if r._inc._lvl in ("L1", "L2"):
                subjects[r._inc.id] = r._inc
        skills = {}
        for s in db.query(EmployeeSkill):
            skills.setdefault(s.employee_id, []).append(s)
        self.assessments_by_emp: dict[int, Assessment] = {}
        for i, (eid, e) in enumerate(sorted(subjects.items())):
            sk = sorted(skills.get(eid, []), key=lambda s: -s.proficiency)
            strengths = [f"{s.skill}: consistently demonstrated at a high level" for s in sk[:3]]
            gaps = [f"{s.skill}: needs broader exposure" for s in sk[-2:]] + [R.choice([
                "Enterprise-level stakeholder management", "Leading large-scale change", "Group-wide strategic perspective"])]
            overall = round(max(1.5, min(4.9, 3.2 + 0.6 * self.latent[eid] + R.gauss(0, 0.3))), 1)
            fit = ("Strong fit for the next-level role with targeted development." if overall >= 3.8 else
                   "Partial fit; development needed in the areas noted before stepping up." if overall >= 3.0 else
                   "Limited current fit for a step-up role.")
            atype = "PSYCHOMETRIC" if i % 3 == 0 else "COMPETENCY"
            provider = PROVIDERS[i % 2]
            on = date(2025, R.randint(3, 9), R.randint(1, 28))
            pdf = render_assessment_pdf(person=e.full_name, role=e.job_title, provider=provider, assessment_type=atype,
                                        assessed_on=on.isoformat(), overall=overall, strengths=strengths, gaps=gaps, fit=fit)
            key, sha = store.put(pdf, ".pdf")
            f = StoredFile(storage_key=key, original_name=f"assessment_{e.employee_no}_{on.year}.pdf",
                           content_type="application/pdf", size_bytes=len(pdf), sha256=sha, created_by_id=self.u["assessor"].id)
            db.add(f)
            db.flush()
            confirmed = i % 4 != 0  # 25% left un-extracted to demo the AI assessment reader
            a = Assessment(employee_id=eid, assessment_type=atype, provider=provider, assessment_date=on, file_id=f.id,
                           overall_score=overall, strengths=strengths if confirmed else [],
                           development_areas=gaps if confirmed else [], role_fit=fit if confirmed else None,
                           summary=(f"Overall {overall}/5. " + fit) if confirmed else None,
                           extract_status="CONFIRMED" if confirmed else "NONE",
                           confirmed_by_id=self.u["tl"].id if confirmed else None,
                           confirmed_at=datetime(2025, 10, 1, tzinfo=UTC) if confirmed else None,
                           created_by_id=self.u["assessor"].id)
            db.add(a)
            db.flush()
            self.assessments_by_emp[eid] = a
        # assessment evidence on slates
        for se in self.entries:
            a = self.assessments_by_emp.get(se._cand.id)
            if a and a.extract_status == "CONFIRMED" and se._role._key not in ("EIC.OPS.L3", "GRP.IT.L1"):
                db.add(ReadinessEvidence(slate_entry_id=se.id, evidence_type="ASSESSMENT", ref_id=a.id,
                                         description=f"{a.assessment_type.title()} assessment {a.assessment_date.year}: {a.overall_score}/5"))
        # assessor assignments: 6 people (some with un-extracted reports)
        for eid in sorted(subjects)[:6]:
            db.add(AssessorAssignment(user_id=self.u["assessor"].id, employee_id=eid))
        db.flush()

    # ------------------------------------------------------------------ review cycles
    def cycles(self):
        db = self.db
        all_ids = [self.entities[c].id for c, _, _ in ENTITIES]
        past = ReviewCycle(name="2025 Annual Talent Review", year=2025, status="SIGNED_OFF", start_date=date(2025, 9, 1),
                           end_date=date(2025, 11, 30), calibration_date=date(2025, 11, 20), scope_entity_ids=all_ids,
                           description="Completed group-wide review (fictional sample).", owner_user_id=self.u["tl"].id,
                           signed_off_by_id=self.u["po"].id, signed_off_at=datetime(2025, 11, 28, 15, tzinfo=UTC),
                           created_by_id=self.u["tl"].id)
        cur = ReviewCycle(name="2026 Annual Talent Review", year=2026, status="OPEN", start_date=date(2026, 10, 1),
                          end_date=date(2026, 12, 20), calibration_date=date(2026, 12, 10), scope_entity_ids=all_ids,
                          description="Current cycle — manager proposals in progress.", owner_user_id=self.u["tl"].id,
                          created_by_id=self.u["tl"].id)
        db.add_all([past, cur])
        db.flush()
        self.past_cycle, self.cur_cycle = past, cur
        for key in ("tl", "po", "exec_grp", "exec_adc", "hrbp_eic", "hrbp_fsc"):
            db.add(CycleParticipant(cycle_id=past.id, user_id=self.u[key].id, participant_role="FACILITATOR" if key == "tl" else "REVIEWER"))
            db.add(CycleParticipant(cycle_id=cur.id, user_id=self.u[key].id, participant_role="FACILITATOR" if key == "tl" else "REVIEWER"))
        db.add(ApprovalRecord(subject_type="review_cycle", subject_id=past.id, action="SIGN_OFF", from_status="CALIBRATION",
                              to_status="SIGNED_OFF", user_id=self.u["po"].id, comment="Final ratings agreed in calibration."))
        perf = {pr.employee_id: pr.rating for pr in db.query(PerformanceRecord).filter(PerformanceRecord.year == 2025)}
        band = {1: 1, 2: 1, 3: 2, 4: 3, 5: 3}
        potb = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}
        in_scope = [e for e in self.all if e._lvl in ("L1", "L2", "L3", "L4")] + [se._cand for se in self.entries]
        seen = set()
        changes = 0
        for e in in_scope:
            if e.id in seen:
                continue
            seen.add(e.id)
            p_, q_ = band[perf[e.id]], potb[e._pot]
            pl = NineBoxPlacement(cycle_id=past.id, employee_id=e.id, performance=p_, potential=q_, status="FINAL",
                                  rationale="Agreed in 2025 calibration.", proposed_by_id=self.u["tl"].id)
            db.add(pl)
            db.flush()
            if changes < 10 and R.random() < 0.12:
                fp, fq = min(3, p_ + 1), q_
                db.add(CalibrationChange(placement_id=pl.id, changed_by_id=self.u["tl"].id, from_performance=fp,
                                         from_potential=fq, to_performance=p_, to_potential=q_,
                                         reason="Calibrated down: manager rating above peer group given 2025 results.",
                                         created_at=datetime(2025, 11, 20, 11, tzinfo=UTC)))
                changes += 1
            # current cycle: manager proposals for ~55%
            if R.random() < 0.55 and e._lvl in ("L3", "L4", "L5"):
                np_ = max(1, min(3, p_ + R.choice([0, 0, 0, 1, -1])))
                nq_ = max(1, min(3, q_ + R.choice([0, 0, 0, 1])))
                db.add(NineBoxPlacement(cycle_id=cur.id, employee_id=e.id, performance=np_, potential=nq_, status="PROPOSED",
                                        rationale="Manager first view (2026).", proposed_by_id=self.u["lm"].id))
        db.flush()

    # ------------------------------------------------------------------ values, IDPs, 3Bs
    def actions(self):
        db = self.db
        principles = ["Integrity", "Customer focus", "Collaboration", "Accountability", "Innovation", "Developing people"]
        for se in self.entries[:12]:
            db.add(ValuesNote(employee_id=se._cand.id, author_user_id=self.u["exec_grp"].id,
                              principles=R.sample(principles, 2), cycle_id=self.past_cycle.id,
                              note="Observed consistently living these principles in cross-entity work (recorded by reviewer)."))
        soon = [se for se in self.entries if se.readiness == "READY_SOON"]
        demo_emp = self.by_key["EIC.FIN.L4.0"]
        soon.sort(key=lambda se: 0 if se._cand is demo_emp else 1)
        made = set()
        for se in soon[:9]:
            if se._cand.id in made:
                continue
            made.add(se._cand.id)
            role = se._role
            gaps = [{"skill": s["skill"], "current": 2 + (i % 2), "required": s["level"]} for i, s in enumerate(role.required_skills[:3])]
            idp = IDP(employee_id=se._cand.id, target_role_id=role.id, title=f"Development plan towards {role.title}",
                      objective=f"Close readiness gaps for {role.title} within 18 months.", gaps=gaps,
                      status="ACTIVE" if se._cand is not demo_emp else "AGREED", manager_agreed=True,
                      employee_agreed=True, owner_user_id=self.u["hrbp_eic"].id if se._cand._ent == "EIC" else self.u["tl"].id,
                      start_date=date(2026, 1, 15), target_date=date(2027, 6, 30), created_by_id=self.u["tl"].id)
            db.add(idp)
            db.flush()
            acts = [("EXPERIENCE", "ACTING", f"Act as deputy {role.title} during planned leave", 60),
                    ("EXPERIENCE", "STRETCH_ASSIGNMENT", f"Lead cross-entity project on {gaps[0]['skill']}", 30),
                    ("EXPOSURE", "MENTORING", "Monthly mentoring with current role holder", 50),
                    ("EDUCATION", "TRAINING", f"Executive programme module: {gaps[-1]['skill']}", 0)]
            for cat, typ, title, pct in acts:
                due = date(2026, R.randint(3, 11), 28) if pct < 100 else date(2026, 6, 30)
                db.add(IDPActivity(idp_id=idp.id, category=cat, activity_type=typ, title=title, gap_ref=gaps[0]["skill"],
                                   owner_name=se._cand.full_name, milestone="Mid-point review with manager",
                                   target_date=due, status="IN_PROGRESS" if pct else "NOT_STARTED", progress_pct=pct))
        # 3Bs for a few high-risk roles (leave others without actions to show governance gaps)
        counts = successor_slate_counts(db)
        n = 0
        for role in self.crit:
            if role.status != "APPROVED":
                continue
            risk = compute_role_risk(db, role, counts)
            role.risk_level = risk.level if role._key not in ("GRP.IT.L1", "EIC.OPS.L3") else None
            role.risk_confirmed_by_id = self.u["po"].id if role.risk_level else None
            role.risk_confirmed_at = datetime(2025, 11, 25, tzinfo=UTC) if role.risk_level else None
            if risk.level == "HIGH" and n < 4:
                n += 1
                typ = ["BUILD", "BUY", "BORROW", "BUILD"][n - 1]
                db.add(Action3B(critical_role_id=role.id, gap_description="; ".join(d["label"] for d in risk.drivers[:3]),
                                decision_type=typ, rationale={"BUILD": "Internal successors can be ready within 18 months with focused development.",
                                                              "BUY": "No internal successor within 2 years; external search recommended.",
                                                              "BORROW": "Interim cover needed while successors develop."}[typ],
                                owner_user_id=self.u["tl"].id, due_date=date(2026, 9, 30) if n == 2 else date(2027, 3, 31),
                                status="IN_PROGRESS" if n != 3 else "PROPOSED", requires_po_signoff=role.level.code in ("L1", "L2"),
                                approved_by_id=self.u["po"].id if n != 3 else None,
                                approved_at=datetime(2025, 12, 5, tzinfo=UTC) if n != 3 else None, created_by_id=self.u["tl"].id))
        db.flush()


def reset(engine):
    names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
    with engine.begin() as c:
        c.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


def run(do_reset: bool, url: str | None = None) -> dict:
    engine = init_engine(url) if url else get_engine()
    if do_reset:
        reset(engine)
    db = SessionLocal()
    try:
        if db.query(Entity).count():
            print("Database already seeded; use --reset to re-seed.")
            return {}
        g = Gen(db)
        g.reference()
        g.org()
        g.history()
        g.users()
        g.roles()
        g.slates()
        g.assessments()
        g.cycles()
        g.actions()
        db.commit()
        stats = {"entities": db.query(Entity).count(), "employees": db.query(Employee).count(),
                 "critical_roles": db.query(CriticalRole).count(), "slate_entries": db.query(SlateEntry).count(),
                 "assessments": db.query(Assessment).count(), "users": db.query(User).count(),
                 "review_cycles": db.query(ReviewCycle).count(), "placements": db.query(NineBoxPlacement).count(),
                 "idps": db.query(IDP).count(), "actions_3b": db.query(Action3B).count()}
        print(stats)
        return stats
    finally:
        db.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="TRUNCATE all POC tables before seeding")
    ap.add_argument("--url", default=None, help="Override database URL (e.g. test DB)")
    a = ap.parse_args()
    run(a.reset, a.url)
