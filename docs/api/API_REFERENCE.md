# API Reference

_Generated from the live OpenAPI schema by `scripts/gen_api_reference.py` — 94 paths. Interactive docs: http://localhost:8000/docs (when the backend is running)._

All endpoints except `/api/health` and `/api/auth/login` require authentication (httpOnly cookie via the Next.js proxy, or `Authorization: Bearer <token>`). Cookie-authenticated writes must send `X-Requested-With: fetch`. Errors use `{"error": {"code", "message", "details"}}`. Permissions are listed in `docs/api/API_DESIGN.md`.

## Actions

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| GET | `/api/actions` | List Actions |  | `status`, `decision_type`, `overdue`, `role_id` |
| POST | `/api/actions` | Create Action | `critical_role_id`*, `decision_type`*, `gap_description`*, `rationale`*, `owner_user_id`*, `due_date`*, `slate_entry_id`, `idp_id` |  |
| PUT | `/api/actions/{action_id}` | Update Action | `status`, `due_date`, `rationale`, `owner_user_id`, `idp_id`, `comment` |  |
| POST | `/api/actions/{action_id}/approve` | Approve Action | `comment` |  |
| POST | `/api/actions/{action_id}/return` | Return Action | `comment` |  |
| PUT | `/api/idp-activities/{activity_id}` | Update Activity | `status`, `progress_pct`, `progress_note`, `target_date` |  |
| GET | `/api/idps` | List Idps |  | `employee_id`, `status` |
| POST | `/api/idps` | Create Idp | `employee_id`*, `target_role_id`, `title`*, `objective`, `gaps`, `start_date`*, `target_date`*, `activities` |  |
| POST | `/api/idps/ai/draft` | Ai Draft | `employee_id`*, `target_role_id` |  |
| GET | `/api/idps/{idp_id}` | Get Idp |  |  |
| PUT | `/api/idps/{idp_id}` | Update Idp | `title`, `objective`, `target_date`, `status` |  |
| POST | `/api/idps/{idp_id}/activities` | Add Activity | `category`*, `activity_type`*, `title`*, `description`, `gap_ref`, `owner_name`, `milestone`, `target_date`* |  |
| POST | `/api/idps/{idp_id}/agree` | Agree |  |  |
| GET | `/api/me/idp` | My Idps |  |  |
| POST | `/api/roles/{role_id}/ai/advise-3b` | Ai Advise |  |  |
| GET | `/api/users/lookup` | User Lookup |  |  |

## Admin

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| POST | `/api/admin/entities` | Create Entity | `code`*, `name`*, `data_owner_user_id` |  |
| PUT | `/api/admin/entities/{entity_id}` | Update Entity | `code`*, `name`*, `data_owner_user_id` |  |
| GET | `/api/admin/roles` | List Roles |  |  |
| PUT | `/api/admin/roles/{role_code}/permissions/{permission}` | Set Permission | `scope`* |  |
| GET | `/api/admin/settings` | List Settings |  |  |
| PUT | `/api/admin/settings/{key}` | Update Setting | `value`* |  |
| GET | `/api/admin/users` | List Users |  |  |
| POST | `/api/admin/users` | Create User | `email`*, `full_name`*, `password`, `roles`*, `entity_ids`, `employee_id`, `is_active`, `assigned_employee_ids` |  |
| PUT | `/api/admin/users/{user_id}` | Update User | `email`*, `full_name`*, `password`, `roles`*, `entity_ids`, `employee_id`, `is_active`, `assigned_employee_ids` |  |
| GET | `/api/admin/users/{user_id}/assignments` | User Assignments |  |  |

## Ai

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| GET | `/api/ai/provider` | Provider Info |  |  |
| GET | `/api/ai/suggestions` | List Suggestions |  | `subject_type`, `subject_id`, `feature`, `limit` |
| GET | `/api/ai/suggestions/{sid}` | Get Suggestion |  |  |
| POST | `/api/ai/suggestions/{sid}/decision` | Decide Suggestion | `decision`*, `edited_output`, `comment` |  |
| GET | `/api/ai/usage` | Usage |  |  |

## Analytics & Governance

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| GET | `/api/ai/usage/summary` | Ai Usage |  |  |
| GET | `/api/analytics/summary` | Analytics |  | `entity_id`, `function_id`, `level_id` |
| POST | `/api/assistant/ask` | Ask | `question`* |  |
| GET | `/api/assistant/examples` | Examples |  |  |
| GET | `/api/governance` | Governance |  |  |
| POST | `/api/governance/ai/cycle-summary` | Ai Cycle Summary |  |  |
| GET | `/api/governance/outbox` | Outbox |  |  |
| POST | `/api/governance/scan` | Scan |  |  |
| GET | `/api/notifications` | Notifications |  |  |
| POST | `/api/notifications/{nid}/read` | Mark Read |  |  |

## Assessments

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| GET | `/api/assessments` | List Assessments |  | `employee_id`, `extract_status` |
| POST | `/api/assessments` | Upload | multipart: `employee_id`*, `assessment_type`*, `provider`*, `assessment_date`*, `file`* |  |
| GET | `/api/assessments/assigned` | Assigned People |  |  |
| POST | `/api/assessments/{assessment_id}/ai/extract` | Ai Extract |  |  |
| GET | `/api/assessments/{assessment_id}/file` | Download |  |  |

## Audit

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| GET | `/api/audit` | List Audit |  | `action`, `entity_type`, `entity_id`, `user_id`, `since`, `q`, `page`, `page_size` |

## Auth

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| POST | `/api/auth/login` | Login | `email`*, `password`* |  |
| POST | `/api/auth/logout` | Logout |  |  |
| GET | `/api/auth/me` | Me |  |  |

## Critical Roles

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| GET | `/api/roles` | List Roles |  | `status`, `entity_id`, `function_id`, `level_id`, `risk`, `q` |
| POST | `/api/roles` | Create Role | `title`*, `entity_id`*, `function_id`*, `level_id`*, `incumbent_employee_id`, `description`, `requirements`, `required_skills`, `strategic_importance`*, `business_impact`*, `vacancy_risk`*, `continuity_need`* |  |
| GET | `/api/roles/{role_id}` | Get Role |  |  |
| PUT | `/api/roles/{role_id}` | Update Role | `title`*, `entity_id`*, `function_id`*, `level_id`*, `incumbent_employee_id`, `description`, `requirements`, `required_skills`, `strategic_importance`*, `business_impact`*, `vacancy_risk`*, `continuity_need`* |  |
| POST | `/api/roles/{role_id}/ai/risk` | Ai Risk |  |  |
| POST | `/api/roles/{role_id}/approve` | Approve | `comment` |  |
| POST | `/api/roles/{role_id}/retire` | Retire | `comment` |  |
| POST | `/api/roles/{role_id}/return` | Return Role | `comment` |  |
| PUT | `/api/roles/{role_id}/risk-level` | Set Risk Level | `risk_level`*, `comment`* |  |
| POST | `/api/roles/{role_id}/submit` | Submit |  |  |

## Health

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| GET | `/api/health` | Health |  |  |

## Imports

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| GET | `/api/imports` | List Batches |  |  |
| POST | `/api/imports` | Upload | multipart: `kind`*, `file`* |  |
| GET | `/api/imports/templates/{kind}` | Template |  |  |
| GET | `/api/imports/{batch_id}` | Get Batch |  |  |
| POST | `/api/imports/{batch_id}/commit` | Commit |  |  |

## Me

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| GET | `/api/me/home` | Home |  |  |

## Organisation

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| GET | `/api/employees` | List Employees |  | `q`, `entity_id`, `function_id`, `level_id`, `manager_id`, `scope`, `include_inactive`, `page`, `page_size` |
| POST | `/api/employees` | Create Employee | `employee_no`*, `first_name`*, `last_name`*, `email`*, `job_title`*, `grade`*, `entity_id`*, `function_id`*, `level_id`*, `manager_id`, `location`*, `hire_date`*, `date_of_birth`, `gender`, `nationality_group`, `retention_risk`, `is_active` |  |
| PUT | `/api/employees/{employee_id}` | Update Employee | `employee_no`*, `first_name`*, `last_name`*, `email`*, `job_title`*, `grade`*, `entity_id`*, `function_id`*, `level_id`*, `manager_id`, `location`*, `hire_date`*, `date_of_birth`, `gender`, `nationality_group`, `retention_risk`, `is_active` |  |
| GET | `/api/employees/{employee_id}/master` | Get Employee Master |  |  |
| GET | `/api/org/entities` | Entities |  |  |
| GET | `/api/org/functions` | Functions |  |  |
| GET | `/api/org/levels` | Levels |  |  |

## Succession

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| PUT | `/api/succession/entries/{entry_id}` | Update Entry | `readiness`, `is_emergency_backup`, `rationale`, `rank`, `status`, `change_reason` |  |
| POST | `/api/succession/entries/{entry_id}/ai/evidence-check` | Ai Evidence |  |  |
| POST | `/api/succession/entries/{entry_id}/evidence` | Add Evidence | `evidence_type`*, `description`*, `ref_id` |  |
| DELETE | `/api/succession/evidence/{evidence_id}` | Delete Evidence |  |  |
| GET | `/api/succession/overview` | Overview |  | `entity_id`, `function_id`, `level_id` |
| GET | `/api/succession/roles/{role_id}` | Slate View |  |  |
| POST | `/api/succession/roles/{role_id}/ai/risk-explain` | Ai Risk Explain |  |  |
| POST | `/api/succession/roles/{role_id}/ai/suggest-successors` | Ai Suggest |  |  |
| POST | `/api/succession/roles/{role_id}/approve` | Approve Slate | `comment` |  |
| POST | `/api/succession/roles/{role_id}/entries` | Nominate | `employee_id`*, `readiness`*, `is_emergency_backup`, `rationale`, `evidence` |  |
| POST | `/api/succession/roles/{role_id}/return` | Return Slate | `comment` |  |
| POST | `/api/succession/roles/{role_id}/review` | Review Slate | `comment` |  |
| POST | `/api/succession/roles/{role_id}/submit` | Submit Slate | `comment` |  |

## Talent Cards

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| GET | `/api/me/card` | My Card |  |  |
| PUT | `/api/me/profile` | Update My Profile | `career_aspirations`, `willing_to_relocate`, `mobility_notes` |  |
| GET | `/api/talent/principles` | Principles |  |  |
| GET | `/api/talent/{employee_id}` | Get Card |  |  |
| POST | `/api/talent/{employee_id}/ai/summary` | Ai Summary |  |  |
| POST | `/api/talent/{employee_id}/experience` | Add Experience | `title`*, `organisation`*, `is_internal`, `start_date`*, `end_date`, `description` |  |
| GET | `/api/talent/{employee_id}/export.pdf` | Export Pdf |  |  |
| PUT | `/api/talent/{employee_id}/profile` | Update Profile | `career_aspirations`, `willing_to_relocate`, `mobility_notes`, `retention_risk`, `skills` |  |
| POST | `/api/talent/{employee_id}/values` | Add Values Note | `principles`, `note`*, `cycle_id` |  |

## Talent Review

| Method | Path | Summary | Body fields (* required) | Query params |
|---|---|---|---|---|
| GET | `/api/reviews` | List Cycles |  |  |
| POST | `/api/reviews` | Create Cycle | `name`*, `year`*, `start_date`*, `end_date`*, `calibration_date`, `scope_entity_ids`*, `description`, `participant_user_ids` |  |
| GET | `/api/reviews/placements/{placement_id}/history` | Placement History |  |  |
| GET | `/api/reviews/{cycle_id}` | Get Cycle |  | `entity_id` |
| POST | `/api/reviews/{cycle_id}/ai/calibration-flags` | Ai Flags |  |  |
| POST | `/api/reviews/{cycle_id}/ai/review-pack` | Ai Pack |  |  |
| POST | `/api/reviews/{cycle_id}/placements` | Upsert Placement | `employee_id`*, `performance`*, `potential`*, `rationale`, `reason` |  |
| POST | `/api/reviews/{cycle_id}/status` | Change Status | `to`*, `comment` |  |
