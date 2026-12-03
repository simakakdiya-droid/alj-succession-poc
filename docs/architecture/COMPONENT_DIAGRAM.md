# Component Diagram

```mermaid
flowchart LR
  subgraph Browser
    UI[Next.js pages<br/>React Query · shadcn/ui<br/>ECharts · React Flow]
  end
  subgraph NextServer[Next.js :3000]
    PX[/api/* rewrite proxy/]
  end
  subgraph API[FastAPI :8000 - modular monolith]
    AUTH[auth: LocalAuthProvider<br/>JWT · lockout]
    POL[policy: matrix + Principal<br/>ScopeSet filters]
    AUD[audit: append-only log]
    MOD[routers: org · imports · roles · talent · assessments<br/>succession · reviews · actions/IDP · insights · admin]
    SVC[services: risk · talent · settings · imports · scoping]
    AI[ai: features · suggestion lifecycle · appliers]
    PROV[providers: AIProvider · Storage · DocumentReader<br/>Notifier/outbox · HRISConnector]
    JOB[overdue scan job]
  end
  DB[(PostgreSQL 18<br/>alj_succession_poc)]
  FS[(./storage<br/>PDF reports)]
  BR[[Amazon Bedrock<br/>inactive locally]]

  UI --> PX --> MOD
  MOD --> AUTH & POL & AUD & SVC & AI
  AI --> SVC
  AI --> PROV
  PROV --> FS
  PROV -.-> BR
  SVC --> DB
  MOD --> DB
  AUD --> DB
  JOB --> DB
```

| Component | Responsibility | AWS target |
|---|---|---|
| Next.js app | UI, routing, proxy | Amplify / CloudFront |
| FastAPI | API, business rules, AI orchestration | ECS Fargate |
| PostgreSQL | System of record | Aurora PostgreSQL Serverless v2 (+pgvector) |
| AIProvider | Narration of AI facts | Bedrock Claude Sonnet / Haiku + Guardrails |
| DocumentReader | Assessment report text | Textract |
| StorageProvider | Reports and uploads | S3 (SSE-KMS) |
| Notifier + job | Reminders and overdue alerts | EventBridge → Lambda/SQS → SES |
| AuthProvider | Identity | Cognito federated with ALJ SSO (Entra ID) |
