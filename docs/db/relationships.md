# Relationships

Generated from `schema.json`. Counts include only FKs written in the data-model files unless noted.

## FK counts between domains (row = child domain, column = parent domain)

| child / parent | 01 | 02 | 03 | 04 | 05 | 06 | total out |
|---|---|---|---|---|---|---|---|
| 01 identity-access | 94 | 2 | 1 | . | 6 | . | 103 |
| 02 issues-core | 34 | 38 | 1 | 4 | 4 | 6 | 87 |
| 03 workflow-fields-config | 12 | 9 | 31 | 1 | 1 | 3 | 57 |
| 04 planning-views-content | 57 | 8 | 1 | 78 | 2 | 4 | 150 |
| 05 service-desk | 20 | 17 | 7 | 1 | 40 | 6 | 91 |
| 06 automation-integrations-platform | 44 | 9 | 2 | 4 | 1 | 65 | 125 |

Cross-domain FKs only (a != b): 267; same-domain FKs: 346.

## Top 20 most referenced tables

| # | Table | Domain | Incoming FKs | Distinct child tables |
|---|---|---|---|---|
| 1 | `users` | identity-access | 141 | 113 |
| 2 | `workspace_members` | identity-access | 72 | 57 |
| 3 | `teams` | identity-access | 53 | 52 |
| 4 | `issues` | issues-core | 48 | 44 |
| 5 | `customers` | service-desk | 21 | 20 |
| 6 | `projects` | planning-views-content | 19 | 18 |
| 7 | `import_jobs` | automation-integrations-platform | 18 | 18 |
| 8 | `workspaces` | identity-access | 14 | 14 |
| 9 | `roles` | identity-access | 14 | 14 |
| 10 | `integrations` | automation-integrations-platform | 14 | 13 |
| 11 | `languages` | workflow-fields-config | 12 | 11 |
| 12 | `documents` | planning-views-content | 12 | 12 |
| 13 | `issue_types` | issues-core | 11 | 10 |
| 14 | `files` | issues-core | 11 | 9 |
| 15 | `rules` | automation-integrations-platform | 10 | 10 |
| 16 | `statuses` | workflow-fields-config | 9 | 8 |
| 17 | `cycles` | planning-views-content | 8 | 6 |
| 18 | `saved_views` | planning-views-content | 8 | 8 |
| 19 | `groups` | identity-access | 6 | 6 |
| 20 | `comments` | issues-core | 6 | 6 |

## The tenant composite FK pattern

Rows can never cross tenants because every FK between tenant tables is composite and carries `workspace_id` ([`00-conventions.md`](../data-model/00-conventions.md)):

```sql
FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id)
-- requires on the parent: UNIQUE (workspace_id, id)
-- plus RLS: USING (workspace_id = current_setting('app.workspace_id')::uuid)
```

This extraction found **475** composite tenant FKs out of 727 FK edges in total; the rest are plain FKs to global or instance-level tables (`users`, `plans`, `languages`), inferred FKs, or logical references on partitioned log tables.

Parents that receive the most tenant composite FKs:

| Parent | Tenant FKs |
|---|---|
| `workspace_members` | 72 |
| `teams` | 50 |
| `issues` | 44 |
| `customers` | 21 |
| `projects` | 19 |
| `import_jobs` | 16 |
| `integrations` | 14 |
| `roles` | 13 |
| `documents` | 12 |
| `issue_types` | 11 |
| `files` | 11 |
| `statuses` | 9 |

## Polymorphic references (no FK, validated by trigger or service)

96 `<x>_type` / `<x>_id` column pairs have no FK. Examples with known targets:

| Table | Type column | Id column | Known targets |
|---|---|---|---|
| `access_requests` | `resource_type` | `resource_id` | `teams`, `projects`, `issues`, `customers`, `roles` |
| `comments` | `author_type` | `author_id` | `customers`, `users`, `workspace_members` |
| `reactions` | `target_type` | `target_id` | `issues`, `comments`, `document_comments`, `project_updates` |
| `mentions` | `entity_type` | `entity_id` | `comments`, `documents`, `document_comments`, `project_updates`, `kb_articles` |
| `rich_text_file_refs` | `entity_type` | `entity_id` | `comments` |
| `issue_events` | `actor_type` | `actor_id` | `users`, `api_keys`, `rules`, `integrations`, `share_links` |
| `external_refs` | `entity_type` | `entity_id` | `issues`, `comments`, `attachments`, `worklogs`, `labels`, `components`, `issue_types`, `projects` |
| `config_references` | `referrer_type` | `referrer_id` | `rules`, `saved_views`, `dashboard_widgets`, `webhooks`, `issue_templates`, `workflow_gates`, `field_configs`, `sla_policies` |
| `config_references` | `target_type` | `target_id` | `statuses`, `workflows`, `issue_types`, `labels` |
| `settings` | `scope_type` | `scope_id` | `workspaces`, `teams`, `projects`, `roles`, `users` |
| `initiative_projects` | `created_by_type` | `created_by_id` | `users` |
| `share_links` | `target_type` | `target_id` | `dashboards`, `documents`, `issues`, `issue_shares` |
| `saved_view_shares` | `target_type` | `target_id` | `users`, `groups`, `roles`, `teams`, `customers`, `workspaces` |
| `favorites` | `target_type` | `target_id` | `issues`, `projects`, `dashboards`, `documents`, `cycles`, `teams`, `kb_articles`, `customers` |
| `dashboard_shares` | `target_type` | `target_id` | `users`, `groups`, `roles`, `teams`, `workspaces`, `customers` |
| `document_links` | `target_type` | `target_id` | `issues`, `projects`, `documents`, `dashboards`, `customers`, `users`, `kb_articles`, `saved_views` |
| `kb_audience_scopes` | `scope_type` | `scope_id` | `customers` |
| `customer_requests` | `created_by_type` | `created_by_id` | `users`, `rules` |
| `customer_merge_items` | `entity_type` | `entity_id` | `role_assignments`, `issue_shares`, `customer_projects`, `csat_surveys`, `external_refs`, `csat_responses` |
| `template_usage_daily` | `entity_type` | `entity_id` | `canned_responses`, `macros` |
| `email_messages` | `created_by_type` | `created_by_id` | `users`, `rules` |
| `rules` | `managed_by_type` | `managed_by_id` | `channel_routes`, `git_status_mappings`, `blueprints` |
| `rule_scope_items` | `scope_type` | `scope_id` | `teams`, `issue_types`, `projects`, `rule_references` |
| `rule_references` | `ref_type` | `ref_id` | `statuses`, `labels`, `teams`, `users`, `groups`, `roles`, `issue_types`, `projects` |
| `rule_runs` | `subject_type` | `subject_id` | `issues`, `comments`, `projects`, `cycles` |

## All cross-domain FK edges, grouped

<details><summary>automation-integrations-platform -> identity-access (44)</summary>

`rules.run_as_role_id` -> `roles`, `rules.owner_id` -> `users`, `webhooks.oauth_app_id` -> `oauth_apps`, `webhook_teams.team_id` -> `teams`, `integrations.team_id` -> `teams`, `user_integration_accounts.user_id` -> `users`, `git_repo_links.team_id` -> `teams`, `git_status_mappings.team_id` -> `teams`, `git_links.author_user_id` -> `users`, `notifications.user_id` -> `users`, `notification_prefs.set_by_id` -> `users`, `notification_user_settings.user_id` -> `users`, `notification_digests.user_id` -> `users`, `inbox_counters.user_id` -> `users`, `push_subscriptions.user_id` -> `users`, `reminders.user_id` -> `users`, `import_placeholder_users.claimed_by_id` -> `users`, `import_placeholder_users.user_id` -> `users`, `import_bypass_grants.granted_to` -> `users`, `import_bypass_grant_teams.team_id` -> `teams`, `export_jobs.team_id` -> `teams`, `workspace_addons.enabled_by_id` -> `users`, `workspace_addons.disabled_by_id` -> `users`, `voucher_redemptions.redeemed_by_id` -> `users`, `retention_policies.team_id` -> `teams`, `notification_keeps.user_id` -> `workspace_members`, `glossaries.team_id` -> `teams`, `workspace_account_state.granted_by_id` -> `users`, `workspace_account_state.revoked_by_id` -> `users`, `ban_events.actor_user_id` -> `users`, `git_pull_requests.author_user_id` -> `users`, `git_pull_requests.team_id` -> `teams`, `git_pr_reviewers.reviewer_user_id` -> `users`, `review_user_state.user_id` -> `users`, `review_preferences.user_id` -> `users`, `support_access_grants.consent_by_id` -> `users`, `support_access_grants.cosigned_by_id` -> `users`, `support_access_grants.grantee_user_id` -> `users`, `support_access_grants.requested_by_id` -> `users`, `support_access_grants.revoked_by_id` -> `users`, `instance_operator_scopes.granted_by_id` -> `users`, `instance_operator_scopes.user_id` -> `instance_admins`, `browser_store_keys.session_id` -> `user_sessions`, `browser_store_keys.user_id` -> `users`

</details>

<details><summary>automation-integrations-platform -> issues-core (9)</summary>

`git_links.issue_id` -> `issues`, `chat_thread_links.issue_id` -> `issues`, `chat_thread_messages.comment_id` -> `comments`, `channel_route_posts.issue_id` -> `issues`, `reminders.issue_id` -> `issues`, `import_jobs.source_file_id` -> `files`, `git_pull_requests.primary_issue_id` -> `issues`, `issue_external_ids.issue_id` -> `issues`, `issue_archive_search.issue_id` -> `issues`

</details>

<details><summary>automation-integrations-platform -> planning-views-content (4)</summary>

`managed_secrets.next_version_id` -> `versions`, `export_jobs.source_view_id` -> `saved_views`, `export_schedules.source_view_id` -> `saved_views`, `git_pull_requests.project_id` -> `projects`

</details>

<details><summary>automation-integrations-platform -> service-desk (1)</summary>

`glossaries.customer_id` -> `customers`

</details>

<details><summary>automation-integrations-platform -> workflow-fields-config (2)</summary>

`rules.config_version_id` -> `config_versions`, `git_status_mappings.to_status_id` -> `statuses`

</details>

<details><summary>identity-access -> issues-core (2)</summary>

`invitation_shares.issue_id` -> `issues`, `issue_shares.issue_id` -> `issues`

</details>

<details><summary>identity-access -> service-desk (6)</summary>

`domain_join_rules.customer_id` -> `customers`, `workspace_members.customer_id` -> `customers`, `invitations.customer_id` -> `customers`, `groups.customer_id` -> `customers`, `view_as_sessions.target_customer_id` -> `customers`, `issue_shares.customer_id` -> `customers`

</details>

<details><summary>identity-access -> workflow-fields-config (1)</summary>

`teams.default_workflow_id` -> `workflows`

</details>

<details><summary>issues-core -> automation-integrations-platform (6)</summary>

`issues.import_job_id` -> `import_jobs`, `comments.import_job_id` -> `import_jobs`, `attachments.import_job_id` -> `import_jobs`, `worklogs.import_job_id` -> `import_jobs`, `external_refs.connector_id` -> `sync_connectors`, `external_refs.import_job_id` -> `import_jobs`

</details>

<details><summary>issues-core -> identity-access (34)</summary>

`team_counters.team_id` -> `teams`, `team_issue_counts.team_id` -> `teams`, `issues.team_id` -> `teams`, `issues.assignee_id` -> `workspace_members`, `issues.created_by_id` -> `workspace_members`, `issues.reporter_id` -> `workspace_members`, `issues.triaged_by_id` -> `workspace_members`, `issues.archived_by_id` -> `workspace_members`, `issue_assignees.user_id` -> `workspace_members`, `labels.team_id` -> `teams`, `components.team_id` -> `teams`, `components.lead_id` -> `workspace_members`, `issue_subscribers.user_id` -> `workspace_members`, `comments.resolved_by_id` -> `workspace_members`, `reactions.user_id` -> `workspace_members`, `mentions.user_id` -> `workspace_members`, `files.marked_by_id` -> `workspace_members`, `checklist_items.done_by_id` -> `workspace_members`, `checklist_items.assignee_id` -> `workspace_members`, `worklogs.user_id` -> `workspace_members`, `issue_drafts.team_id` -> `teams`, `issue_drafts.user_id` -> `workspace_members`, `issue_templates.team_id` -> `teams`, `issue_merges.merged_by_id` -> `workspace_members`, `security_levels.created_by_id` -> `workspace_members`, `security_level_owners.user_id,subject_member_type` -> `workspace_members`, `security_level_owners.group_id,subject_member_type` -> `groups`, `security_level_owners.created_by_id` -> `workspace_members`, `security_level_members.group_id` -> `groups`, `security_level_members.user_id` -> `workspace_members`, `security_level_members.role_id,subject_member_type` -> `roles`, `security_level_members.added_by_id` -> `workspace_members`, `security_default_rules.team_id` -> `teams`, `security_default_rules.created_by_id` -> `workspace_members`

</details>

<details><summary>issues-core -> planning-views-content (4)</summary>

`issues.project_id` -> `projects`, `issues.milestone_id` -> `milestones`, `issues.cycle_id` -> `cycles`, `security_default_rules.project_id` -> `projects`

</details>

<details><summary>issues-core -> service-desk (4)</summary>

`issues.customer_id` -> `customers`, `issues.requester_contact_id` -> `customer_contacts`, `issues.intake_source_id` -> `intake_sources`, `comments.email_message_id` -> `email_messages`

</details>

<details><summary>issues-core -> workflow-fields-config (1)</summary>

`issues.status_id` -> `statuses`

</details>

<details><summary>planning-views-content -> automation-integrations-platform (4)</summary>

`projects.import_job_id` -> `import_jobs`, `cycles.import_job_id` -> `import_jobs`, `versions.import_job_id` -> `import_jobs`, `documents.import_job_id` -> `import_jobs`

</details>

<details><summary>planning-views-content -> identity-access (57)</summary>

`projects.lead_id` -> `workspace_members`, `project_teams.team_id` -> `teams`, `project_members.user_id` -> `workspace_members`, `project_members.added_by_id` -> `workspace_members`, `project_updates.author_id` -> `workspace_members`, `project_templates.team_id` -> `teams`, `project_subscribers.user_id` -> `workspace_members`, `initiatives.owner_id` -> `workspace_members`, `initiative_updates.author_id` -> `workspace_members`, `initiative_updates.author_id` -> `users`, `cycles.team_id` -> `teams`, `member_capacity.user_id` -> `workspace_members`, `member_capacity.set_by_id` -> `workspace_members`, `member_capacity.user_id` -> `users`, `cycle_completions.completed_by_id` -> `workspace_members`, `cycle_completions.undone_by_id` -> `workspace_members`, `versions.team_id` -> `teams`, `issue_versions.added_by_id` -> `workspace_members`, `releases.published_by_id` -> `workspace_members`, `release_pipelines.team_id` -> `teams`, `share_links.revoked_by_id` -> `users`, `saved_views.team_id` -> `teams`, `saved_views.owner_id` -> `users`, `saved_view_versions.changed_by_id` -> `workspace_members`, `saved_view_subscriptions.user_id` -> `workspace_members`, `saved_view_subscriptions.user_id` -> `users`, `saved_view_pins.team_id` -> `teams`, `saved_view_pins.user_id` -> `workspace_members`, `saved_view_user_state.user_id` -> `workspace_members`, `favorites.user_id` -> `workspace_members`, `favorite_folders.user_id` -> `workspace_members`, `recent_items.user_id` -> `workspace_members`, `recent_searches.user_id` -> `workspace_members`, `recent_searches.user_id` -> `users`, `dashboards.team_id` -> `teams`, `dashboards.owner_id` -> `users`, `dashboard_schedules.run_as_user_id` -> `workspace_members`, `dashboard_role_templates.role_id` -> `roles`, `bi_credentials.created_by_id` -> `workspace_members`, `bi_credentials.revoked_by_id` -> `workspace_members`, `documents.team_id` -> `teams`, `documents.last_edited_by_id` -> `users`, `documents.edit_lock_holder` -> `users`, `document_comments.author_id` -> `workspace_members`, `document_comments.resolved_by_id` -> `workspace_members`, `document_templates.team_id` -> `teams`, `collab_connections.user_id` -> `workspace_members`, `collab_connections.user_id` -> `users`, `collab_chunks.user_id` -> `workspace_members`, `doc_edit_requests.requester_id` -> `workspace_members`, `doc_edit_requests.resolved_by_id` -> `workspace_members`, `doc_drafts.user_id` -> `workspace_members`, `kb_articles.owner_id` -> `users`, `kb_article_versions.author_id` -> `workspace_members`, `kb_article_versions.reviewer_id` -> `workspace_members`, `kb_feedback.user_id` -> `workspace_members`, `kb_deflections.user_id` -> `workspace_members`

</details>

<details><summary>planning-views-content -> issues-core (8)</summary>

`projects.converted_from_issue_id` -> `issues`, `project_resources.file_id` -> `files`, `initiative_issue_labels.label_id` -> `labels`, `cycle_completion_items.issue_id` -> `issues`, `issue_versions.issue_id` -> `issues`, `share_links.snapshot_file_id` -> `files`, `dashboard_schedule_runs.file_id` -> `files`, `kb_deflections.issue_id` -> `issues`

</details>

<details><summary>planning-views-content -> service-desk (2)</summary>

`share_links.restrict_customer_id` -> `customers`, `documents.customer_id` -> `customers`

</details>

<details><summary>planning-views-content -> workflow-fields-config (1)</summary>

`cycle_completion_items.prev_status_id` -> `statuses`

</details>

<details><summary>service-desk -> automation-integrations-platform (6)</summary>

`customers.import_job_id` -> `import_jobs`, `email_domains.integration_id` -> `integrations`, `intake_sources.integration_id` -> `integrations`, `email_addresses.inbound_integration_id` -> `integrations`, `email_addresses.outbound_integration_id` -> `integrations`, `email_suppressions.integration_id` -> `integrations`

</details>

<details><summary>service-desk -> identity-access (20)</summary>

`customers.organization_id` -> `workspace_organizations`, `customers.owner_id` -> `users`, `customer_contacts.user_id` -> `users`, `sla_calendar_assignments.team_id` -> `teams`, `sla_policies.team_id` -> `teams`, `sla_applicability_rules.team_id` -> `teams`, `canned_response_categories.team_id` -> `teams`, `canned_responses.team_id` -> `teams`, `macros.team_id` -> `teams`, `csat_survey_templates.team_id` -> `teams`, `csat_surveys.recipient_user_id` -> `users`, `csat_surveys.team_id` -> `teams`, `csat_responses.answered_by_id` -> `users`, `csat_responses.team_id` -> `teams`, `intake_sources.team_id` -> `teams`, `issue_email_participants.user_id` -> `users`, `presence.user_id` -> `users`, `email_templates.team_id` -> `teams`, `queue_rr_state.last_user_id` -> `users`, `queue_rr_state.team_id` -> `teams`

</details>

<details><summary>service-desk -> issues-core (17)</summary>

`customers.hide_label_id` -> `labels`, `customers.logo_file_id` -> `files`, `customer_request_issues.issue_id` -> `issues`, `sla_targets.issue_type_id` -> `issue_types`, `issue_sla.issue_id` -> `issues`, `issue_sla_pauses.issue_id` -> `issues`, `sla_overrides.issue_id` -> `issues`, `csat_surveys.issue_id` -> `issues`, `csat_responses.issue_id` -> `issues`, `intake_sources.issue_type_id` -> `issue_types`, `intake_sources.template_id` -> `issue_templates`, `email_messages.comment_id` -> `comments`, `email_messages.issue_id` -> `issues`, `email_message_attachments.attachment_id` -> `attachments`, `email_message_attachments.file_id` -> `files`, `issue_email_participants.issue_id` -> `issues`, `presence.issue_id` -> `issues`

</details>

<details><summary>service-desk -> planning-views-content (1)</summary>

`customer_projects.project_id` -> `projects`

</details>

<details><summary>service-desk -> workflow-fields-config (7)</summary>

`customer_contacts.locale` -> `languages`, `sla_pause_rules.status_id` -> `statuses`, `issue_sla_pauses.status_id` -> `statuses`, `canned_responses.default_language` -> `languages`, `canned_response_translations.language_code` -> `languages`, `csat_surveys.language_code` -> `languages`, `email_templates.language_code` -> `languages`

</details>

<details><summary>workflow-fields-config -> automation-integrations-platform (3)</summary>

`workflow_gates.gate_type` -> `gate_types`, `status_deletion_plans.job_id` -> `jobs`, `field_change_jobs.job_id` -> `jobs`

</details>

<details><summary>workflow-fields-config -> identity-access (12)</summary>

`team_issue_types.team_id` -> `teams`, `workflow_transition_acl.group_id` -> `groups`, `workflow_transition_acl.role_id` -> `roles`, `status_visibility.group_id` -> `groups`, `status_visibility.role_id` -> `roles`, `status_visibility.team_id` -> `teams`, `field_configs.team_id` -> `teams`, `effective_field_configs.team_id` -> `teams`, `team_role_defaults.team_id` -> `teams`, `team_role_defaults.user_id` -> `workspace_members`, `project_role_defaults.user_id` -> `users`, `user_prefs.user_id` -> `workspace_members`

</details>

<details><summary>workflow-fields-config -> issues-core (9)</summary>

`team_issue_types.issue_type_id` -> `issue_types`, `team_issue_types.default_template_id` -> `issue_templates`, `field_configs.issue_type_id` -> `issue_types`, `effective_field_configs.issue_type_id` -> `issue_types`, `field_change_backups.issue_id` -> `issues`, `team_role_defaults.issue_type_id` -> `issue_types`, `branding.favicon_file_id` -> `files`, `branding.logo_dark_file_id` -> `files`, `branding.logo_file_id` -> `files`

</details>

<details><summary>workflow-fields-config -> planning-views-content (1)</summary>

`project_role_defaults.project_id` -> `projects`

</details>

<details><summary>workflow-fields-config -> service-desk (1)</summary>

`team_issue_types.sla_policy_id` -> `sla_policies`

</details>

Back to [index](README.md)
