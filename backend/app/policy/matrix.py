"""Permission matrix derived from PDF p4 §2.1 ("Who can do what").

Each entry: role -> {permission: scope}. Scope semantics (see policy/principal.py):
  GLOBAL    all records
  ENTITY    records in the user's tagged entities
  TEAM      employees reporting (directly/indirectly) to the user's employee record
  TEAM_SELF TEAM plus the user's own employee record (used for "own roles")
  OWN       the user's own employee record only
  ASSIGNED  employees assigned to an Assessment Partner

Seeded into role_permissions; the admin UI displays/edits the DB copy.
Interpretations of the PDF matrix are documented in docs/assumptions/ASSUMPTIONS.md.
"""

ROLE_META = {
    "ADMIN": ("System Administrator", "ALJ HR Systems / IT — users, roles, entities, HR data, settings, audit", "GLOBAL"),
    "PROG_OWNER": ("Succession Programme Owner", "Group CHRO or nominated HR leader — approves roles, slates, top-role 3Bs", "GLOBAL"),
    "TALENT_LEAD": ("Talent Management Lead", "Group Talent / HR CoE — runs review cycles and calibration", "GLOBAL"),
    "HRBP": ("HR Business Partner", "Entity or function HR lead — entity-limited", "ENTITY"),
    "EXEC": ("Executive Reviewer", "Group ExCo, Entity Presidents / CEOs — their area", "ENTITY"),
    "LINE_MGR": ("Line Manager / Role Holder", "Holder of a critical role or leader of a team with critical roles", "TEAM"),
    "EMPLOYEE": ("Employee (Successor)", "Self-service: aspirations, mobility, own IDP", "OWN"),
    "ASSESSOR": ("Assessment Partner", "External assessment provider — uploads for assigned people only", "ASSIGNED"),
}

G, E, T, TS, O, A = "GLOBAL", "ENTITY", "TEAM", "TEAM_SELF", "OWN", "ASSIGNED"

MATRIX: dict[str, dict[str, str]] = {
    "ADMIN": {
        # Users, roles & settings: Full
        "users.view": G, "users.manage": G, "settings.view": G, "settings.manage": G,
        # HR data import: Full
        "import.run": G,
        # Critical role list: View
        "role.view": G,
        # basic org/directory needed to administer users & imports (not talent cards)
        "org.view": G, "directory.view": G,
        # Audit log: View
        "audit.view": G,
        "governance.view": G,
    },
    "PROG_OWNER": {
        "users.view": G, "settings.view": G,
        "org.view": G, "directory.view": G,
        "role.view": G, "role.approve": G,
        "card.view": G,
        "slate.view": G, "slate.approve": G,
        "assessment.view": G,
        "review.view": G, "review.signoff": G,
        "chart.view": G,
        "b3.view": G, "b3.approve": G,
        "idp.view": G,
        "analytics.view": G,
        "ai.assistant": G,
        "audit.view": G,
        "governance.view": G,
        "values.edit": G,
    },
    "TALENT_LEAD": {
        "import.run": G,
        "org.view": G, "directory.view": G,
        "role.view": G, "role.edit": G,
        "card.view": G, "card.edit": G,
        "slate.view": G, "slate.edit": G,
        "assessment.view": G, "assessment.edit": G, "assessment.upload": G,
        "review.view": G, "review.manage": G, "review.edit": G,
        "chart.view": G,
        "b3.view": G, "b3.edit": G,
        "idp.view": G,
        "analytics.view": G,
        "ai.assistant": G,
        "audit.view": G,
        "governance.view": G, "governance.manage": G,
        "values.edit": G,
    },
    "HRBP": {
        "import.run": E,
        "org.view": G, "directory.view": G,
        "role.view": E, "role.propose": E,
        "card.view": E, "card.edit": E,
        "slate.view": E, "slate.edit": E,
        "assessment.view": E,
        "review.view": E, "review.edit": E,
        "chart.view": E,
        "b3.view": E, "b3.propose": E,
        "idp.view": E, "idp.edit": E,
        "analytics.view": E,
        "ai.assistant": E,
        "governance.view": E,
    },
    "EXEC": {
        "org.view": G, "directory.view": G,
        "role.view": E, "role.approve": E,
        "card.view": E,
        "slate.view": E, "slate.approve": E,
        "assessment.summary": E,
        "review.view": E, "review.signoff": E,
        "chart.view": E,
        "b3.view": E,
        "idp.view": E,
        "analytics.view": E,
        "ai.assistant": E,
        "values.edit": E,
    },
    "LINE_MGR": {
        "org.view": G, "directory.view": G,
        "role.view": TS,
        "card.view": T,
        "slate.view": TS, "slate.propose": TS,
        "assessment.summary": T,
        "review.view": T, "review.propose": T,
        "chart.view": TS,
        "b3.view": TS,
        "idp.view": T, "idp.edit": T,
        "ai.assistant": TS,
    },
    "EMPLOYEE": {
        "card.own": O,
        "assessment.own_summary": O,
        "idp.own": O,
        "profile.self_edit": O,
    },
    "ASSESSOR": {
        "assessment.upload": A,
        "assessment.assigned_list": A,
    },
}

ALL_PERMISSIONS = sorted({p for perms in MATRIX.values() for p in perms})
