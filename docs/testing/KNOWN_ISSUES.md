# Known Issues & Limitations

| ID | Area | Issue | Impact | Workaround / next step | Severity |
|---|---|---|---|---|---|
| K-01 | Testing | **Browser end-to-end and responsive checks not executed.** The Claude-in-Chrome extension was not connected during the build, and Playwright was declined | UI behaviour (drag-and-drop, charts, dialogs) is verified by build, type check, lint, page-compile and component tests, but not by a real browser session | Connect the Chrome extension and ask for the browser run, or follow `DEMO_SCRIPT.md` manually | Medium |
| K-02 | AI | All AI output comes from the **local deterministic provider (rules + templates), not an LLM**. The Bedrock adapter is coded but has never been executed | The demo shows workflow, explainability and controls, not LLM language quality | Provide Bedrock access in an AWS account (Q-IT-05), set `AI_PROVIDER=bedrock`, test | Medium (by design) |
| K-03 | AI | The ask-a-question assistant understands a **fixed set of question types** (≈10 intents) | Free-form questions outside these get an honest "cannot answer" | Bedrock tool-use over the same scoped query functions in the AWS phase | Low |
| K-04 | Fairness | Fairness check (`FAIRNESS_REPORT.md`) flags **lower suggestion rates for some nationality groups and for two entities** on the fictional data. Rules do not use nationality; differences come from generated skills, performance and potential plus small group sizes | Must not be assumed fair on real data | Re-run on ALJ data. HR to agree thresholds (Q-BUS-15). Consider de-weighting entity/function match | Medium |
| K-05 | Definitions | Readiness gap 2-3 years, 9-box thresholds, risk formula, metric formulas and "top roles" are **assumptions** (A-08, A-11…A-18) | Numbers may differ from ALJ's definitions | All configurable in **Settings**. Confirm in Discovery | Medium |
| K-06 | Security | The login JSON response also returns the access token (for API clients and tests) in addition to the `httpOnly` cookie | Weakens "token never visible to JS" | Remove the body token or move to a confidential client before any shared deployment | Low (local) |
| K-07 | Security | No rate limiting beyond account lockout. No HTTPS locally (`COOKIE_SECURE=false`) | Local only | WAF / ALB rate limits and TLS in AWS | Low (local) |
| K-08 | Assessments | Only **digital PDFs** can be read (pypdf). Scans are not supported | Scanned reports cannot be extracted | Amazon Textract in AWS | Low |
| K-09 | Successor search | No pgvector / embeddings; matching uses structured skills plus rules | Less "semantic" matching | Titan embeddings + pgvector on Aurora | Low |
| K-10 | 9-box | HTML5 drag-and-drop works with mouse or pen. **Touch drag on phones is limited** | Tablet and phone users may not drag | Use the desktop browser for calibration, or add touch DnD later | Low |
| K-11 | Email | Reminders are written to `email_outbox` and **not sent** | Demo shows content only | SES integration (Q-IT-06) | Low (by design) |
| K-12 | Ops | The PostgreSQL Windows service reports *Stopped* although the server runs (pre-existing). It may not restart after a reboot | DB may be down after reboot | Start the service or ask IT to repair it (see README Troubleshooting) | Low |
| K-13 | Sample data | Some seeded IDP activities are overdue relative to today (Nov 2026) | Intended: it demonstrates overdue alerts | — | Info |
| K-14 | Module 1 | Discovery workshops, wireframes, ALJ sign-offs and AWS accounts are external activities, not built | — | See OPEN_QUESTIONS | Info |
| K-15 | Dependencies | Python dependency vulnerability scan not run (`pip-audit` not installed, to avoid extra installs) | Unknown CVE status of Python deps | Install `pip-audit` in the venv with approval, or scan in CI | Low |
