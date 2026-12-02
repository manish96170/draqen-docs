# Draqen database: overview

Domain-level view and the most central tables. Numbers on the arrows are FK counts (child domain -> parent domain), counting only FKs written in the data-model files (inferred FKs excluded).

## Domains

```mermaid
flowchart LR
  identity_access["01 Identity and access<br/>45 tables"]
  issues_core["02 Issues core<br/>34 tables"]
  workflow_fields_config["03 Workflow fields config<br/>34 tables"]
  planning_views_content["04 Planning views content<br/>81 tables"]
  service_desk["05 Service desk<br/>43 tables"]
  automation_integrations_platform["06 Automation integrations platform<br/>140 tables"]
  automation_integrations_platform -->|"44"| identity_access
  automation_integrations_platform -->|"9"| issues_core
  automation_integrations_platform -->|"4"| planning_views_content
  automation_integrations_platform -->|"1"| service_desk
  automation_integrations_platform -->|"2"| workflow_fields_config
  identity_access -->|"2"| issues_core
  identity_access -->|"6"| service_desk
  identity_access -->|"1"| workflow_fields_config
  issues_core -->|"6"| automation_integrations_platform
  issues_core -->|"34"| identity_access
  issues_core -->|"4"| planning_views_content
  issues_core -->|"4"| service_desk
  issues_core -->|"1"| workflow_fields_config
  planning_views_content -->|"4"| automation_integrations_platform
  planning_views_content -->|"57"| identity_access
  planning_views_content -->|"7"| issues_core
  planning_views_content -->|"2"| service_desk
  planning_views_content -->|"1"| workflow_fields_config
  service_desk -->|"6"| automation_integrations_platform
  service_desk -->|"20"| identity_access
  service_desk -->|"17"| issues_core
  service_desk -->|"1"| planning_views_content
  service_desk -->|"7"| workflow_fields_config
  workflow_fields_config -->|"3"| automation_integrations_platform
  workflow_fields_config -->|"12"| identity_access
  workflow_fields_config -->|"9"| issues_core
  workflow_fields_config -->|"1"| planning_views_content
  workflow_fields_config -->|"1"| service_desk
  style identity_access fill:#2563eb,color:#fff,stroke:#fff
  style issues_core fill:#16a34a,color:#fff,stroke:#fff
  style workflow_fields_config fill:#d97706,color:#fff,stroke:#fff
  style planning_views_content fill:#9333ea,color:#fff,stroke:#fff
  style service_desk fill:#dc2626,color:#fff,stroke:#fff
  style automation_integrations_platform fill:#0891b2,color:#fff,stroke:#fff
```

## The 30 most central tables

Ranked by incoming FKs (x2) plus outgoing FKs. Only PK and FK columns are shown. **Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  users {
    uuid id PK
    uuid merged_into_user_id FK "-> users"
  }
  workspace_members {
    uuid id PK
    uuid user_id FK "-> users"
    text member_type FK "-> roles"
    uuid role_id FK "-> roles"
    uuid customer_id FK "-> customers"
    uuid organization_id FK "-> workspace_organizations"
    uuid invited_by_id FK "-> users"
    uuid suspended_by_id FK "-> users"
    uuid removed_by_id FK "-> users"
  }
  issues {
    uuid id PK
    uuid team_id FK "-> teams"
    uuid issue_type_id FK "-> issue_types"
    uuid status_id FK "-> statuses"
    uuid assignee_id FK "-> workspace_members"
    uuid created_by_id FK "-> workspace_members"
    uuid reporter_id FK "-> workspace_members"
    uuid customer_id FK "-> customers"
    uuid requester_contact_id FK "-> customer_contacts"
    uuid merged_into_issue_id FK "-> issues"
    uuid parent_id FK "-> issues"
    uuid project_id FK "-> projects"
    uuid milestone_id FK "-> milestones"
    uuid cycle_id FK "-> cycles"
    uuid resolution_id FK "-> resolutions"
    uuid triaged_by_id FK "-> workspace_members"
    uuid intake_source_id FK "-> intake_sources"
    uuid security_level_id FK "-> security_levels"
    uuid import_job_id FK "-> import_jobs"
    uuid archived_by_id FK "-> workspace_members"
  }
  teams {
    uuid id PK
    uuid parent_team_id FK "-> teams"
    uuid organization_id FK "-> organizations"
    uuid default_workflow_id FK "-> workflows"
    uuid created_by_id FK "-> users"
  }
  customers {
    uuid id PK
    uuid tier_id FK "-> customer_tiers"
    uuid organization_id FK "-> workspace_organizations"
    uuid owner_id FK "-> users"
    uuid logo_file_id FK "-> files"
    uuid hide_label_id FK "-> labels"
    uuid sla_policy_id FK "-> sla_policies"
    uuid merged_into_customer_id FK "-> customers"
    uuid import_job_id FK "-> import_jobs"
  }
  projects {
    uuid id PK
    uuid status_id FK "-> project_statuses"
    uuid initiative_id FK "-> initiatives"
    uuid converted_from_issue_id FK "-> issues"
    uuid lead_id FK "-> workspace_members"
    uuid template_id FK "-> project_templates"
    uuid latest_update_id FK "-> project_updates"
    uuid import_job_id FK "-> import_jobs"
  }
  import_jobs {
    uuid id PK
    uuid previous_job_id FK "-> import_jobs"
    uuid integration_id FK "-> integrations"
    uuid source_file_id FK "-> files"
    uuid preset_id FK "-> import_mapping_presets"
    uuid job_id FK "-> jobs"
  }
  documents {
    uuid id PK
    uuid team_id FK "-> teams"
    uuid project_id FK "-> projects"
    uuid cycle_id FK,UK "-> cycles"
    uuid customer_id FK "-> customers"
    uuid parent_id FK "-> documents"
    uuid last_edited_by_id FK "-> users"
    uuid edit_lock_holder FK "-> users"
    uuid import_job_id FK "-> import_jobs"
  }
  roles {
    uuid id PK
    text member_type FK "-> roles"
    uuid base_role_id FK "-> roles"
  }
  integrations {
    uuid id PK
    uuid team_id FK "-> teams"
  }
  workspaces {
    uuid id PK
    uuid created_by_id FK "-> users"
  }
  languages {
    text code PK
    text fallback_code FK "-> languages"
  }
  files {
    uuid id PK
    uuid marked_by_id FK "-> workspace_members"
  }
  rules {
    uuid id PK
    uuid config_version_id FK "-> config_versions"
    uuid run_as_role_id FK "-> roles"
    uuid owner_id FK "-> users"
  }
  issue_types {
    uuid id PK
  }
  statuses {
    uuid id PK
    uuid workflow_id FK "-> workflows"
  }
  cycles {
    uuid id PK
    uuid team_id FK "-> teams"
    uuid review_document_id FK "-> documents"
    uuid import_job_id FK "-> import_jobs"
  }
  saved_views {
    uuid id PK
    uuid owner_id FK "-> users"
    uuid team_id FK "-> teams"
  }
  comments {
    uuid id PK
    uuid issue_id FK "-> issues"
    uuid parent_comment_id FK "-> comments"
    uuid email_message_id FK "-> email_messages"
    uuid resolved_by_id FK "-> workspace_members"
    uuid import_job_id FK "-> import_jobs"
  }
  email_messages {
    uuid id PK
    uuid email_address_id FK "-> email_addresses"
    uuid issue_id FK "-> issues"
    uuid comment_id FK "-> comments"
  }
  dashboards {
    uuid id PK
    uuid owner_id FK "-> users"
    uuid team_id FK "-> teams"
    uuid cloned_from_id FK "-> dashboards"
  }
  kb_articles {
    uuid id PK
    uuid category_id FK "-> kb_categories"
    uuid translation_group_id FK "-> kb_translation_groups"
    uuid published_version_id FK "-> kb_article_versions"
    uuid draft_version_id FK "-> kb_article_versions"
    uuid owner_id FK "-> users"
  }
  groups {
    uuid id PK
    uuid customer_id FK "-> customers"
    uuid organization_id FK "-> workspace_organizations"
  }
  kb_article_versions {
    uuid id PK
    uuid article_id FK "-> kb_articles"
    uuid category_id FK "-> kb_categories"
    uuid author_id FK "-> workspace_members"
    uuid reviewer_id FK "-> workspace_members"
    uuid source_version_id FK "-> kb_article_versions"
  }
  sla_policies {
    uuid id PK
    uuid team_id FK "-> teams"
    uuid current_version_id FK "-> sla_policy_versions"
  }
  jobs {
    uuid id PK
    text kind FK "-> job_kinds"
  }
  workflows {
    uuid id PK
  }
  control__tenant_placements {
    uuid workspace_id PK
    text database_ref FK "-> control.tenant_databases"
  }
  oauth_apps {
    uuid id PK
    uuid approved_by_id FK "-> users"
    uuid created_by_id FK "-> users"
  }
  versions {
    uuid id PK
    uuid team_id FK "-> teams"
    uuid project_id FK "-> projects"
    uuid pipeline_id FK "-> release_pipelines"
    uuid import_job_id FK "-> import_jobs"
  }
  users |o--o{ workspaces : "created_by_id"
  users |o--o{ users : "merged_into_user_id"
  customers |o--o{ workspace_members : "customer_id (tenant)"
  users |o--o{ workspace_members : "invited_by_id"
  users |o--o{ workspace_members : "removed_by_id"
  users |o--o{ workspace_members : "suspended_by_id"
  users ||--o| workspace_members : "user_id"
  roles ||--o{ workspace_members : "role_id, member_type (tenant)"
  users |o--o{ teams : "created_by_id"
  workflows |o--o{ teams : "default_workflow_id (tenant)"
  teams |o--o{ teams : "parent_team_id (tenant)"
  roles ||--o{ roles : "base_role_id, member_type"
  customers |o--o{ groups : "customer_id (tenant)"
  users |o--o{ oauth_apps : "approved_by_id"
  users ||--o{ oauth_apps : "created_by_id"
  teams ||--o{ issues : "team_id (tenant)"
  statuses ||--o{ issues : "status_id (tenant)"
  workspace_members |o--o{ issues : "assignee_id (tenant)"
  workspace_members |o--o{ issues : "created_by_id (tenant)"
  workspace_members |o--o{ issues : "reporter_id (tenant)"
  customers |o--o{ issues : "customer_id (tenant)"
  projects |o--o{ issues : "project_id (tenant)"
  cycles |o--o{ issues : "cycle_id (tenant)"
  workspace_members |o--o{ issues : "triaged_by_id (tenant)"
  import_jobs |o--o{ issues : "import_job_id (tenant)"
  issue_types ||--o{ issues : "issue_type_id (tenant)"
  issues |o--o{ issues : "parent_id (tenant)"
  issues |o--o{ issues : "merged_into_issue_id (tenant)"
  workspace_members |o--o{ issues : "archived_by_id (tenant)"
  import_jobs |o--o{ comments : "import_job_id (tenant)"
  issues ||--o{ comments : "issue_id (tenant)"
  comments |o--o{ comments : "parent_comment_id (tenant)"
  workspace_members |o--o{ comments : "resolved_by_id (tenant)"
  email_messages |o--o{ comments : "email_message_id (tenant)"
  workspace_members |o--o{ files : "marked_by_id (tenant)"
  workflows ||--o{ statuses : "workflow_id (tenant)"
  languages |o--o{ languages : "fallback_code"
  issues |o--o{ projects : "converted_from_issue_id (tenant)"
  import_jobs |o--o{ projects : "import_job_id (tenant)"
  workspace_members |o--o{ projects : "lead_id (tenant)"
  import_jobs |o--o{ cycles : "import_job_id (tenant)"
  documents |o--o{ cycles : "review_document_id (tenant)"
  teams ||--o{ cycles : "team_id (tenant)"
  teams |o--o{ versions : "team_id (tenant)"
  projects |o--o{ versions : "project_id (tenant)"
  import_jobs |o--o{ versions : "import_job_id (tenant)"
  teams |o--o{ saved_views : "team_id (tenant)"
  users ||--o{ saved_views : "owner_id"
  dashboards |o--o{ dashboards : "cloned_from_id (tenant)"
  teams |o--o{ dashboards : "team_id (tenant)"
  users |o--o{ dashboards : "owner_id"
  customers |o--o{ documents : "customer_id (tenant)"
  cycles |o--o| documents : "cycle_id (tenant)"
  import_jobs |o--o{ documents : "import_job_id (tenant)"
  documents |o--o{ documents : "parent_id (tenant)"
  projects |o--o{ documents : "project_id (tenant)"
  teams |o--o{ documents : "team_id (tenant)"
  users |o--o{ documents : "last_edited_by_id"
  users |o--o{ documents : "edit_lock_holder"
  kb_article_versions |o--o{ kb_articles : "draft_version_id (tenant)"
  kb_article_versions |o--o{ kb_articles : "published_version_id (tenant)"
  users |o--o{ kb_articles : "owner_id"
  versions |o--o{ kb_article_versions : "source_version_id (tenant)"
  kb_articles ||--o{ kb_article_versions : "article_id (tenant)"
  workspace_members |o--o{ kb_article_versions : "author_id (tenant)"
  workspace_members |o--o{ kb_article_versions : "reviewer_id (tenant)"
  kb_article_versions |o--o{ kb_article_versions : "source_version_id (tenant)"
  import_jobs |o--o{ customers : "import_job_id (tenant)"
  files |o--o{ customers : "logo_file_id (tenant)"
  customers |o--o{ customers : "merged_into_customer_id (tenant)"
  sla_policies |o--o{ customers : "sla_policy_id (tenant)"
  users |o--o{ customers : "owner_id"
  teams |o--o| sla_policies : "team_id (tenant)"
  comments |o--o{ email_messages : "comment_id (tenant)"
  issues |o--o{ email_messages : "issue_id (tenant)"
  users |o..o{ email_messages : "marked_by_id"
  roles |o--o{ rules : "run_as_role_id (tenant)"
  users ||--o{ rules : "owner_id"
  teams |o--o{ integrations : "team_id (tenant)"
  users |o..o{ integrations : "connected_by_id"
  users |o..o{ jobs : "requested_by_id"
  integrations |o--o{ import_jobs : "integration_id (tenant)"
  jobs |o--o{ import_jobs : "job_id (tenant)"
  import_jobs |o--o{ import_jobs : "previous_job_id (tenant)"
  files |o--o{ import_jobs : "source_file_id (tenant)"
  users ||..o{ import_jobs : "started_by_id"
  users |o..o{ import_jobs : "rollback_requested_by_id"
```

| # | Table | Domain | Incoming FKs | Outgoing FKs |
|---|---|---|---|---|
| 1 | `users` | identity-access | 141 | 1 |
| 2 | `workspace_members` | identity-access | 72 | 9 |
| 3 | `issues` | issues-core | 48 | 20 |
| 4 | `teams` | identity-access | 53 | 5 |
| 5 | `customers` | service-desk | 21 | 8 |
| 6 | `projects` | planning-views-content | 18 | 8 |
| 7 | `import_jobs` | automation-integrations-platform | 18 | 7 |
| 8 | `documents` | planning-views-content | 12 | 8 |
| 9 | `roles` | identity-access | 14 | 2 |
| 10 | `integrations` | automation-integrations-platform | 14 | 2 |
| 11 | `workspaces` | identity-access | 14 | 1 |
| 12 | `languages` | workflow-fields-config | 12 | 1 |
| 13 | `files` | issues-core | 11 | 1 |
| 14 | `rules` | automation-integrations-platform | 10 | 3 |
| 15 | `issue_types` | issues-core | 11 | 0 |
| 16 | `statuses` | workflow-fields-config | 9 | 1 |
| 17 | `cycles` | planning-views-content | 8 | 3 |
| 18 | `saved_views` | planning-views-content | 8 | 2 |
| 19 | `comments` | issues-core | 6 | 5 |
| 20 | `email_messages` | service-desk | 6 | 4 |
| 21 | `dashboards` | planning-views-content | 6 | 3 |
| 22 | `kb_articles` | planning-views-content | 5 | 5 |
| 23 | `groups` | identity-access | 6 | 2 |
| 24 | `kb_article_versions` | planning-views-content | 4 | 6 |
| 25 | `sla_policies` | service-desk | 6 | 2 |
| 26 | `jobs` | automation-integrations-platform | 6 | 2 |
| 27 | `workflows` | workflow-fields-config | 6 | 1 |
| 28 | `control.tenant_placements` | automation-integrations-platform | 6 | 1 |
| 29 | `oauth_apps` | identity-access | 5 | 2 |
| 30 | `versions` | planning-views-content | 4 | 4 |

Back to [index](../README.md)
