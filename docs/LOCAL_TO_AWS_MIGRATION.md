# Local → AWS Migration Plan

**Status: NOT deployed to AWS.** Everything below is preparation only. The POC runs locally.

## 1. Mapping
| Local implementation | AWS target (PDF §6) | Code seam | Status |
|---|---|---|---|
| PostgreSQL 18 (localhost:5433) | Amazon Aurora PostgreSQL Serverless v2 (+ pgvector) | `DATABASE_URL`, Alembic migrations | Ready (config change). pgvector feature not built |
| Local login (bcrypt + JWT) | Amazon Cognito federated with ALJ SSO (Entra ID) | `app/auth/provider.py` `AuthProvider` | Interface only. Cognito provider not built |
| LocalDeterministic AI | Amazon Bedrock: Claude Sonnet (reasoning), Haiku (quick); Titan embeddings; Guardrails | `app/ai/provider.py` `BedrockProvider` (`AI_PROVIDER=bedrock`) | Adapter coded, **never executed**. Guardrails / Titan not built |
| pypdf document reader | Amazon Textract | `app/providers/documents.py` | Interface only |
| Local folder `./storage` | Amazon S3 (SSE-KMS) | `app/providers/storage.py` | Interface only |
| uvicorn process / Next dev server | ECS Fargate (API) + Amplify or CloudFront (web) | `scripts/start-*.ps1` | Not built (no Dockerfile, by instruction) |
| asyncio hourly scan + manual trigger | EventBridge schedule → Lambda / SQS → SES | `routers/insights.run_overdue_scan` | Function reusable as Lambda handler |
| `notifications` + `email_outbox` | SES (and in-app) | `run_overdue_scan` | Outbox rows show content; sending not built |
| Console JSON logs | CloudWatch Logs / metrics / alarms | `logging.basicConfig` | Format ready |
| `.env` secrets | AWS Secrets Manager (DB credentials, JWT/Cognito config) | `app/core/config.py` (pydantic-settings) | Env-based, injectable by ECS |
| Local disk / DB at rest | AWS KMS (Aurora, S3, Secrets) | — | Not applicable locally |
| CSV/XLSX import | HRIS connector (SAP SuccessFactors / Workday / Oracle HCM) | `app/providers/hris.py` | Interface only (Q-IT-02) |
| Audit log table | Same table + CloudTrail for AWS API activity | `audit_log` (append-only trigger) | Ready |
| — | WAF, CloudTrail, CDK, CI/CD (GitHub Actions) | — | Not built (no Git per instruction) |

## 2. Configuration changes
- `DATABASE_URL` points to Aurora (from Secrets Manager); `COOKIE_SECURE=true`; `CORS_ORIGINS` set to the real domain.
- `AI_PROVIDER=bedrock`, `BEDROCK_REGION`, model IDs available in the agreed region; add `boto3` to requirements.
- `STORAGE_PROVIDER=s3` + bucket (implement `S3Storage`); `BACKEND_URL` for Next.js (or put the API behind the same domain).
- Replace `LocalAuthProvider` with Cognito JWT validation (JWKS) and map Cognito groups/claims to roles and entities (Q-IT-04).

## 3. Infrastructure prerequisites
- AWS accounts and environments (Module 1).
- VPC with private subnets; Aurora cluster; ECS cluster + ALB (TLS, ACM); S3 bucket; KMS keys; Secrets Manager.
- Cognito user pool + SAML/OIDC federation with Entra ID.
- Bedrock model access approved in the region; Guardrail.
- EventBridge rule + Lambda; SES verified domain; CloudWatch dashboards and alarms; WAF.

## 4. IAM (least privilege)
| Principal | Permissions |
|---|---|
| ECS task role (API) | `bedrock:InvokeModel` / `Converse` on the approved model ARNs + `bedrock:ApplyGuardrail`; `textract:AnalyzeDocument` / `DetectDocumentText`; `s3:GetObject` / `PutObject` on the reports prefix; `secretsmanager:GetSecretValue` on app secrets; `kms:Decrypt` for those keys; CloudWatch Logs write |
| Lambda (reminders) | Secrets read, DB network access, `ses:SendEmail` from the verified identity |
| CI/CD role | ECR push, ECS deploy, CDK deploy (scoped) |

## 5. Database migration
1. Create Aurora PostgreSQL (compatible major version) and enable `pg_trgm`, then `vector` if embeddings are adopted.
2. Run `alembic upgrade head`. The append-only audit trigger is part of the migration.
3. Load data with the same import pipeline (or the HRIS connector) — **never real data without ALJ approval**. For a demo, run the fictional seed.
4. Create an app role that is not a superuser (as locally) and give it a separate migration role.

## 6. SSO integration requirements
- IdP metadata.
- Claim for the employee number (to link `users.employee_id`).
- Groups for the 8 roles.
- Entity attribute(s).
- Session lifetime policy.

## 7. Bedrock requirements
- Region with Claude Sonnet / Haiku and Titan (PDF note: UAE / Bahrain, PDPL).
- Model-invocation logging to S3 / CloudWatch.
- Guardrails: PII filters and denied topics (e.g. character scoring).
- Evaluation set built from the fictional data to compare LLM narration with the local rules. Keep the deterministic facts as the grounding.

## 8. Deployment steps (proposed)
1. CDK stacks (network, data, app, AI, jobs).
2. Build images.
3. Migrate.
4. Seed fictional data.
5. Smoke tests (`scripts/smoke_*.py` pointed at the environment).
6. Run the automated test suites against a staging DB.
7. UAT with ALJ HR using DEMO_SCRIPT.

## 9. Operational monitoring
- CloudWatch: API latency and error rate, Aurora CPU and connections, Bedrock invocation errors and latency, Lambda failures.
- Alarms on 5xx spikes and failed-login spikes.
- Audit log export and retention per Q-IT-07.

## 10. Outstanding security and compliance work
- PDPL and data-residency confirmation.
- Data classification and KMS key ownership.
- Penetration test.
- Python dependency scan.
- Remove the token from the login body (K-06).
- WAF rate limiting.
- DPIA for AI features and the fairness review on real data (K-04).
