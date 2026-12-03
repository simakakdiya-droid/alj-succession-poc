# Open Questions

These questions are for ALJ HR and ALJ IT. Each has an interim decision, the assumption the POC builds on until ALJ answers.

## Business / HR

| ID | Question | Source / gap | Interim decision | Owner |
|---|---|---|---|---|
| Q-BUS-01 | Readiness bands skip **2–3 years** (0–1, 1–2, 3–5). Should "Ready Soon" be 1–3 years, or is there a fourth band? | p7 | Use PDF bands as written; configurable (A-08) | ALJ HR |
| Q-BUS-02 | What 9-box axis definitions and box labels does ALJ use? | Not defined | A-11 | ALJ Talent CoE |
| Q-BUS-03 | Performance rating scale and potential scale? How are they mapped to Low/Med/High? | Not defined | A-12 | ALJ Talent CoE |
| Q-BUS-04 | Scale and weighting for the four critical-role criteria? Is there a minimum score to qualify as critical? | Not defined | A-13 | ALJ HR |
| Q-BUS-05 | How should the succession risk level be calculated? | Not defined | A-14 | ALJ HR |
| Q-BUS-06 | Retirement age and the length of the "retirement window"? | p9 example only | A-15 | ALJ HR |
| Q-BUS-07 | Thresholds for "same successor on many roles" and the definition of a "credible" successor? | p7, p14 | A-16 | ALJ HR |
| Q-BUS-08 | Formulas for coverage, pipeline strength, bench strength, readiness mix and diversity? Which diversity dimensions may be shown? | p7 | A-17 | ALJ HR |
| Q-BUS-09 | Which roles are "top roles" needing Programme Owner sign-off of 3Bs? | p3 | A-18 | ALJ HR |
| Q-BUS-10 | Both Programme Owner and Executive Reviewer have "Approve" on critical roles, slates and 9-box. Is approval sequential, either/or, or by scope? | p4 | A-19 | ALJ HR |
| Q-BUS-11 | Is the Executive Reviewer's "area" an entity, a function, or a named set of roles? | p3 | A-20 | ALJ HR |
| Q-BUS-12 | Does the Line Manager's "team" include indirect reports? | p4 | A-21 | ALJ HR |
| Q-BUS-13 | Should employees ever see their succession status or 9-box? | p3 | Hidden by default (A-22) | ALJ HR |
| Q-BUS-14 | Admin has "–" for talent cards but "Full" for HR import. Is this intended? | p4 | A-24 | ALJ HR / IT |
| Q-BUS-15 | Which fairness dimensions and thresholds are acceptable to ALJ? Are gender and nationality allowed in dashboards under policy? | §5.1 | A-31 | ALJ HR / Legal |
| Q-BUS-16 | What is the current manual effort (hours) for review packs and IDPs, to baseline "time saved"? | §9 | A-32 | ALJ HR |
| Q-BUS-17 | List of ALJ leadership principles / values to tag in values notes? | p7 | Generic placeholder list (A-38) | ALJ HR |
| Q-BUS-18 | Evidence rules: what minimum evidence is required for each readiness band? | p13 workshop item | ≥1 evidence item for any band. Ready Now needs ≥1 performance or assessment item | ALJ Talent CoE |
| Q-BUS-19 | 3Bs rules: when is Build vs Buy vs Borrow preferred (urgency vs time-to-readiness)? | p13 workshop item | Advisor heuristics documented in the AI design | ALJ HR |
| Q-BUS-20 | Is one completed past review cycle with ~200 employees and ~30 roles the right shape for sample data, or is an anonymised extract available? | §7.1 | Fictional data (A-01) | ALJ HR |
| Q-BUS-21 | Must the employee agree an IDP formally (sign-off), or is acknowledgement enough? | p9 "Manager and employee agree plan" | Two flags: manager_agreed, employee_agreed | ALJ HR |
| Q-BUS-22 | How should "retention risk" be captured: manager-entered flight risk, or HR-system data? | p7 | Manager/HRBP-entered field Low/Med/High | ALJ HR |

## IT / Security

| ID | Question | Source / gap | Interim decision | Owner |
|---|---|---|---|---|
| Q-IT-01 | **The PDF refers to "Section 11" (IT questions) and "Section 10" (success criteria), which do not exist in Draft 0.1.** Can the missing IT question list be supplied? | p13, p15 | Proceed with the list below | Bacancy / ALJ IT |
| Q-IT-02 | Which HR system is in use (SAP SuccessFactors, Workday, Oracle HCM)? | p11 | CSV/XLSX import + connector interface | ALJ IT |
| Q-IT-03 | Which AWS region (UAE / Bahrain), and which PDPL obligations apply? | p11 | Documented only | ALJ IT / Legal |
| Q-IT-04 | Which SSO IdP (e.g. Entra ID), and which group/claim mapping is used for roles and entities? | p10 | Local login + AuthProvider interface | ALJ IT |
| Q-IT-05 | Can Bedrock model access (Claude Sonnet/Haiku, Titan) be provided for a cloud demo, and in which region? | p10 | Local deterministic AI (A-10) | ALJ IT |
| Q-IT-06 | Email sending policy (SES domain, allowed recipients) for reminders? | p11 | Local outbox (A-27) | ALJ IT |
| Q-IT-07 | Audit log retention period and required granularity of "view" events? | p2 | A-25 | ALJ IT / Audit |
| Q-IT-08 | Data classification of succession data, and encryption key ownership (KMS CMK)? | p11 | Documented | ALJ IT Security |
| Q-IT-09 | Penetration test / security review requirements before any cloud POC? | p15 | Local security review only | ALJ IT Security |
| Q-IT-10 | Assessment partner access: SSO guest accounts or separate local accounts? | p3 | Local account with assignments | ALJ IT |

## Raised during build
| ID | Question | Source | Interim decision | Owner |
|---|---|---|---|---|
| Q-BUS-23 | Should an entity HRBP's AI successor search include people from other entities, given that their cards are outside the HRBP's access? If so, which minimum fields may be shown? | §5.1 vs p7 | No — scope wins (A-39) | ALJ HR / IT |
| Q-BUS-24 | The fairness check on fictional data flags lower suggestion rates for some nationality groups and entities (FAIRNESS_REPORT). What thresholds and remediation does ALJ want? | §5.1 | Report only (K-04) | ALJ HR / Legal |
