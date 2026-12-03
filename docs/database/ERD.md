# Entity Relationship Diagram

The audit columns (`created_*`, `updated_*`) are omitted below for readability.

```mermaid
erDiagram
  entities ||--o{ employees : employs
  functions ||--o{ employees : ""
  job_levels ||--o{ employees : ""
  employees ||--o{ employees : "manager_id (reporting line)"
  employees ||--o{ employee_skills : has
  employees ||--o{ experiences : has
  employees ||--o{ performance_records : rated
  employees ||--o{ potential_records : rated
  employees ||--o| users : "linked login"
  users ||--o{ user_roles : ""
  roles ||--o{ user_roles : ""
  roles ||--o{ role_permissions : grants
  users ||--o{ user_entities : "entity scope"
  entities ||--o{ user_entities : ""
  users ||--o{ assessor_assignments : ""
  employees ||--o{ assessor_assignments : ""

  entities ||--o{ critical_roles : ""
  employees ||--o{ critical_roles : "incumbent"
  critical_roles ||--|| succession_slates : has
  succession_slates ||--o{ slate_entries : lists
  employees ||--o{ slate_entries : "successor"
  slate_entries ||--o{ readiness_evidence : "backed by"

  employees ||--o{ assessments : ""
  files ||--o| assessments : "source report"
  employees ||--o{ values_notes : ""
  employees ||--o| talent_summaries : ""

  review_cycles ||--o{ nine_box_placements : ""
  employees ||--o{ nine_box_placements : ""
  nine_box_placements ||--o{ calibration_changes : history
  review_cycles ||--o{ cycle_participants : ""
  review_cycles ||--o{ review_packs : ""

  critical_roles ||--o{ actions_3b : "gap decision"
  idps |o--o{ actions_3b : "BUILD link"
  employees ||--o{ idps : ""
  critical_roles |o--o{ idps : "target role"
  idps ||--o{ idp_activities : "70-20-10"

  ai_suggestions |o--o{ talent_summaries : ""
  ai_suggestions |o--o{ actions_3b : ""
  ai_suggestions |o--o{ idps : ""
  users ||--o{ ai_suggestions : "created / decided"
  users ||--o{ notifications : ""
  users ||--o{ approval_records : ""
```

`audit_log`, `app_settings`, `email_outbox` and `import_batches` are standalone tables. `audit_log` holds a soft reference (`entity_type` and `entity_id` as text) so that it survives record deletion.
