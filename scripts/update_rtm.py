"""Update Status/Evidence columns of the RTM from executed-test evidence (see TEST_EXECUTION_REPORT)."""
import re
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "docs" / "requirements" / "REQUIREMENT_TRACEABILITY_MATRIX.md"
V, I, PT = "Verified", "Implemented", "Partial"
S = {
    "GEN-01": (V, "TC-080"), "GEN-02": (V, "TC-044, TC-066"), "GEN-03": (V, "TC-053, TC-057"), "GEN-04": (V, "TC-015, TC-022, TC-045"),
    "GEN-05": (V, "TC-048, TC-049"), "GEN-06": (I, "Responsive layouts; browser check TC-102 BLOCKED (K-01)"),
    "GEN-07": (V, "TC-080 (API, all 10 capabilities); browser TC-101 BLOCKED"), "GEN-08": (I, "SOLUTION_ARCHITECTURE, LOCAL_TO_AWS_MIGRATION"),
    "DISC-05": (I, "sample-data/ templates; ALJ agreement pending"),
    "ACC-01": (V, "TC-011, TC-012"), "ACC-02": (V, "TC-015, TC-018"), "ACC-03": (V, "TC-011, TC-013"), "ACC-04": (V, "TC-021, TC-025, TC-027"),
    "ACC-05": (V, "TC-040, TC-041, TC-043"), "ACC-06": (V, "TC-014, TC-016, TC-046"), "ACC-07": (V, "TC-053, TC-055"),
    "ACC-08": (PT, "TC-046, TC-051 (Exec/LM summary projection implemented, not separately tested)"), "ACC-09": (V, "TC-059"),
    "ACC-10": (V, "TC-058"), "ACC-11": (V, "TC-060"), "ACC-12": (V, "TC-062"), "ACC-13": (V, "TC-063"), "ACC-14": (V, "TC-064"),
    "ACC-15": (V, "TC-012"), "ACC-16": (V, "TC-056, TC-064"), "ACC-17": (V, "TC-017, TC-046"), "ACC-18": (V, "TC-051"),
    "ACC-19": (V, "TC-011..017 (direct API calls)"), "ACC-20": (V, "TC-100, smoke_proxy /api/me/home"),
    "RSP-01": (V, "TC-013"), "RSP-02": (V, "TC-025"), "RSP-03": (V, "TC-055"), "RSP-04": (V, "TC-060"), "RSP-05": (V, "TC-059, TC-065"),
    "RSP-06": (V, "TC-048"), "RSP-07": (V, "TC-053"), "RSP-08": (V, "TC-053, TC-059"), "RSP-09": (V, "TC-047"), "RSP-10": (V, "TC-062"),
    "FND-01": (V, "TC-002..010"), "FND-02": (V, "TC-019"), "FND-03": (V, "TC-025, TC-026, TC-028"), "FND-04": (V, "TC-022, TC-023"),
    "FND-05": (V, "TC-013"), "FND-06": (V, "TC-025"), "FND-07": (V, "TC-011..017"), "FND-08": (V, "seed run each test session; seed stats in TEST_EXECUTION_REPORT"),
    "FND-09": (V, "seed: 4 entities, 200 employees, 30 roles, 1 signed-off + 1 open cycle"), "FND-10": (V, "TC-019"),
    "FND-11": (I, "app/providers/hris.py interface only"),
    "CR-01": (V, "TC-040, TC-043"), "CR-02": (V, "TC-040, TC-042"), "CR-03": (V, "TC-040"), "CR-04": (V, "TC-044"), "CR-05": (V, "TC-040, TC-044"),
    "CR-06": (V, "TC-040, TC-080"),
    "SUC-01": (V, "TC-053"), "SUC-02": (V, "TC-053"), "SUC-03": (V, "TC-054"), "SUC-04": (V, "TC-053"), "SUC-05": (V, "TC-056"),
    "SUC-06": (V, "TC-057"), "SUC-07": (V, "TC-055"), "SUC-08": (V, "TC-055 (API one view); UI tab browser BLOCKED"),
    "TCARD-01": (V, "TC-045"), "TCARD-02": (V, "TC-050"), "TCARD-03": (V, "TC-049"),
    "TCARD-04": (I, "Seed generates assessments/experience for every successor; no completeness report"), "TCARD-05": (V, "TC-046"),
    "AS-01": (V, "TC-051"), "AS-02": (V, "TC-048"), "AS-03": (V, "TC-052"), "AS-04": (V, "TC-049"), "AS-05": (V, "TC-052"),
    "RK-01": (I, "React Flow role + org-unit charts; compile 23/23; browser BLOCKED"), "RK-02": (V, "TC-058"), "RK-03": (V, "TC-058"), "RK-04": (V, "TC-058"),
    "TR-01": (V, "TC-059, TC-080"), "TR-02": (I, "HTML5 DnD 9-box UI; placement API verified TC-059; browser BLOCKED"),
    "TR-03": (V, "TC-059"), "TR-04": (V, "TC-059"), "TR-05": (V, "TC-059"), "TR-06": (V, "TC-059"), "TR-07": (V, "TC-059"),
    "TR-08": (PT, "Readiness editable on role slate (reason required); not inside the calibration screen"), "TR-09": (V, "TC-059, TC-080"),
    "B3-01": (V, "TC-060"), "B3-02": (V, "TC-060"), "B3-03": (V, "TC-061"), "B3-04": (V, "TC-060"), "B3-05": (V, "TC-061, TC-065"),
    "B3-06": (PT, "Types + BUILD→IDP link; no hiring/interim-specific fields"),
    "IDP-01": (V, "TC-062"), "IDP-02": (V, "TC-062"), "IDP-03": (V, "TC-062"), "IDP-04": (V, "TC-062"), "IDP-05": (V, "TC-065 (gap check)"),
    "AN-01": (V, "TC-063"), "AN-02": (V, "TC-063"), "AN-03": (V, "TC-064"), "AN-04": (V, "TC-063"),
    "GOV-01": (V, "TC-059"), "GOV-02": (V, "TC-065 (data owners, action owners)"), "GOV-03": (V, "TC-065 (in-app + outbox; not sent)"),
    "GOV-04": (V, "TC-023, TC-080"), "GOV-05": (V, "TC-065"), "GOV-06": (V, "TC-065"), "GOV-07": (PT, "New cycles supported; scope copy not implemented"),
    "AI-01": (V, "TC-029, TC-096..099"), "AI-02": (V, "TC-029"), "AI-03": (V, "TC-044, TC-066"), "AI-04": (V, "TC-044, TC-096"),
    "AI-05": (V, "TC-030, TC-056, TC-064"), "AI-06": (V, "TC-070 — flags open, K-04"), "AI-07": (PT, "Local PII minimisation + output filter; Guardrails deferred"),
    "AI-09": (V, "TC-080 (AI_SUGGEST / AI_DECISION audit)"), "AI-12": ("Deferred", "Local pypdf reader verified TC-052; Textract not built"),
    "AI-13": (V, "provider/model/duration stored per suggestion (TC-029)"), "AI-14": (V, "TC-065 /api/ai/usage"),
    "AI-15": (PT, "Generation time recorded; manual baseline pending (Q-BUS-16)"), "AI-16": (V, "TC-052, TC-064"), "AI-17": (V, "TC-025, TC-096"),
    "TEC-01": (V, "next build, tsc, eslint clean"), "TEC-02": (I, "ECharts dashboards, React Flow charts; browser BLOCKED"), "TEC-03": (V, "76 API tests"),
    "SC-01": (V, "TC-080 (API); browser BLOCKED"), "SC-02": (V, "TC-011..018, TC-043, TC-046, TC-051, TC-056, TC-063, TC-064"),
    "SC-03": (PT, "Draft times recorded (ms); baseline pending"), "SC-04": (V, "TC-065"), "SC-05": (V, "TC-044, TC-066, TC-096"),
    "SC-06": (PT, "Functions, access, security review, performance, fairness done; browser BLOCKED"), "SC-07": (I, "DEMO_SCRIPT + docs; live demo not yet run"),
}

text = P.read_text(encoding="utf-8")
out = []
for line in text.splitlines():
    m = re.match(r"^\| ([A-Z0-9]+-\d+) \|", line)
    if m and m.group(1) in S:
        cells = line.split(" | ")
        status, ev = S[m.group(1)]
        cells[-2] = status
        cells[-1] = ev + " |"
        line = " | ".join(cells)
    out.append(line)
text = "\n".join(out)
text = text.replace("_Last updated: Stage 2, requirement discovery. No code written yet._",
                    "_Last updated: Stage 8 (2026-11-30) from executed evidence — see docs/testing/TEST_EXECUTION_REPORT.md. "
                    "Status values: **Verified** (automated test passed), **Implemented** (built, not independently verified — usually UI pending browser run), "
                    "**Partial** (subset built), Deferred, External, Excluded._")
P.write_text(text + "\n", encoding="utf-8")
counts = {}
for line in text.splitlines():
    m = re.match(r"^\| ([A-Z0-9]+-\d+) \|", line)
    if m:
        st = line.split(" | ")[-2]
        counts[st] = counts.get(st, 0) + 1
print(counts)
