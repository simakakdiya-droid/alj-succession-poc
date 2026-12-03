# Security Review (local POC)

Reviewed 2026-11-30 against the Brief §12 checklist. "Implemented" means it is in code and, where marked, covered by an automated test.

| Control | Status | Detail / evidence |
|---|---|---|
| Password hashing | Implemented | bcrypt, cost 12 (`app/core/security.py`). Constant-time path for unknown users (TC-004) |
| JWT handling | Implemented | HS256, 384-bit random secret from CSPRNG in `backend/.env`. Required `exp`/`sub` claims. Tampered and expired tokens rejected (TC-006, TC-007) |
| Token expiry and revocation | Implemented | 60-minute expiry. `token_version` bump on logout, deactivation and password change revokes all tokens (TC-008, TC-031) |
| Session storage | Implemented | `httpOnly`, `SameSite=Lax` cookie via same-origin proxy. No tokens in localStorage. **Limitation:** login body also returns the token (K-06) |
| CSRF | Implemented | Cookie-authenticated writes require `X-Requested-With: fetch` (TC-009) plus SameSite=Lax |
| Brute force | Partly | Lockout after 5 failures for 15 minutes (TC-010). No IP rate limiting (K-07) |
| Backend authorization | Implemented | Every endpoint checks permission and scope server-side. Matrix tests call the API directly for all 8 roles (TC-011/012/017/043/046…) |
| Entity-level access | Implemented | `ScopeSet` SQL filters (entity, team, own, assigned) on all lists and record reads (TC-015/016/018/043/056/063/064) |
| Field-level minimisation | Implemented | Employee limited card, summary-only assessments, Assessment Partner metadata only (TC-046, TC-051) |
| Input validation | Implemented | Pydantic models with lengths, ranges and patterns. Business validation (dates, references, workflow state) returns 400/409/422 |
| SQL injection | Mitigated | SQLAlchemy ORM and bound parameters only. The one raw query (team CTE) uses bind params. Grep for f-string SQL: none |
| XSS | Mitigated | React escaping. No `dangerouslySetInnerHTML` (grep: none). PDF export escapes all record text |
| CORS | Restricted | Only `http://localhost:3000`, with credentials. The UI uses a same-origin proxy anyway |
| Security headers | Implemented | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store` on the API. Same headers from Next.js. `X-Powered-By` disabled |
| Secret management | Local | Secrets only in `backend/.env` (no Git repo, not in docs). `.env.example` has placeholders. DB password not stored in docs |
| Database privileges | Least privilege | `alj_poc` is not a superuser, cannot create databases or roles, and owns only the POC databases |
| Sensitive logging | Implemented | No password/token logging (grep). Audit details redact `password`/`token`/`secret` keys (TC-024) |
| File upload restrictions | Implemented | Assessments: `.pdf` extension **and** `%PDF-` magic bytes, 10 MB limit, UUID storage keys, path-traversal guard. Imports: `.csv`/`.xlsx`, 10 MB, 5,000 rows (TC-026, TC-051) |
| Prompt injection | Mitigated | AI never executes record text or questions. Assessment and question text is parsed as data. Instruction-like text is detected and reported (TC-052, TC-064). Bedrock prompt treats facts as data |
| AI data leakage | Mitigated | AI context uses the caller's scope (TC-056, TC-064). Suggestions visible only to creator or scoped viewers (TC-030). PII minimisation before provider calls (no email, exact DOB or employee number). Values notes excluded from AI (TC-049) |
| No automated decisions | Implemented | AI has no write path. Appliers run only on a human decision with the decider's permissions (TC-044, TC-066) |
| Audit trail integrity | Implemented | Append-only via DB trigger (TC-023). Logins, failed logins, views of sensitive records, changes, approvals, exports, and AI suggestions and decisions are audited |
| Dependency vulnerabilities | Partly | `npm audit --omit=dev`: 0 vulnerabilities. Python: not scanned (K-15) |
| Transport security | Not local | HTTP on localhost. TLS via ALB/CloudFront in AWS |
| Data residency / PDPL | Open | Region and obligations pending ALJ IT (Q-IT-03) |

## Outstanding before any non-local use
1. Replace local auth with Cognito + ALJ SSO, and remove the token from the login body.
2. TLS, WAF rate limiting, `Secure` cookies.
3. Secrets in AWS Secrets Manager, KMS encryption for RDS and S3.
4. Python dependency scan and a penetration test (Q-IT-09).
5. Bedrock Guardrails configuration and model invocation logging to CloudWatch/S3.
6. Formal data-classification and retention policy for audit and AI records (Q-IT-07/08).
