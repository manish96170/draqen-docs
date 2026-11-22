-- Generated from the DB fix pass of 06-automation-integrations-platform.md (moved out of the design doc, round 3 DEC-5).
-- One statement per line; trailing "-- comment" is read by db/extract.py. Applied by db/ddl-check/check.py on an empty PG16.
ALTER TABLE browser_store_keys ADD CONSTRAINT fk_browser_store_keys_root_generation FOREIGN KEY (workspace_id, root_generation) REFERENCES tenant_data_keys (workspace_id, generation); -- composite tenant FK (32.1); `tenant_data_keys` has unique (workspace_id, generation)
ALTER TABLE browser_store_keys ADD CONSTRAINT fk_browser_store_keys_session_id FOREIGN KEY (workspace_id, session_id) REFERENCES user_sessions (workspace_id, id) ON DELETE SET NULL; -- composite tenant FK (32.1); the DB action is SET NULL (session_id)
ALTER TABLE browser_store_keys ADD CONSTRAINT fk_browser_store_keys_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE issue_archive_search ADD CONSTRAINT fk_issue_archive_search_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK (F30 31.10)
ALTER TABLE issue_external_ids ADD CONSTRAINT fk_issue_external_ids_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id) ON DELETE SET NULL; -- composite tenant FK (F30 31.9); the DB action is SET NULL (import_job_id)
ALTER TABLE issue_external_ids ADD CONSTRAINT fk_issue_external_ids_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK (F30 31.9)
ALTER TABLE import_bypass_grants ADD CONSTRAINT uq_import_bypass_grants_workspace_id_id UNIQUE (workspace_id, id); -- target of the composite FK from import_bypass_grant_teams (10.6)
ALTER TABLE chat_thread_links ADD CONSTRAINT uq_chat_thread_links_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE glossaries ADD CONSTRAINT uq_glossaries_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE import_jobs ADD CONSTRAINT uq_import_jobs_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE import_mapping_presets ADD CONSTRAINT uq_import_mapping_presets_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE jobs ADD CONSTRAINT uq_jobs_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE notification_digests ADD CONSTRAINT uq_notification_digests_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE notifications ADD CONSTRAINT uq_notifications_workspace_id_id_created_at UNIQUE (workspace_id, id, created_at); -- target of composite FKs (referenced columns not covered by the PK)
ALTER TABLE sync_connectors ADD CONSTRAINT uq_sync_connectors_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE job_schedules ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workspace_addons ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workspace_addons ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE workspace_plans ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE ban_events ADD CONSTRAINT fk_ban_events_actor_user_id FOREIGN KEY (actor_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE ban_events ADD CONSTRAINT fk_ban_events_deployment_licence_id FOREIGN KEY (deployment_licence_id) REFERENCES deployment_licences (id); -- plain FK: `deployment_licences` is an instance table without `workspace_id`
ALTER TABLE channel_route_posts ADD CONSTRAINT fk_channel_route_posts_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE channel_route_targets ADD CONSTRAINT fk_channel_route_targets_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE channel_routes ADD CONSTRAINT fk_channel_routes_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE chat_thread_links ADD CONSTRAINT fk_chat_thread_links_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE chat_thread_links ADD CONSTRAINT fk_chat_thread_links_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE chat_thread_messages ADD CONSTRAINT fk_chat_thread_messages_comment_id FOREIGN KEY (workspace_id, comment_id) REFERENCES comments (workspace_id, id); -- composite tenant FK
ALTER TABLE export_jobs ADD CONSTRAINT fk_export_jobs_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE export_jobs ADD CONSTRAINT fk_export_jobs_source_view_id FOREIGN KEY (workspace_id, source_view_id) REFERENCES saved_views (workspace_id, id); -- composite tenant FK
ALTER TABLE export_jobs ADD CONSTRAINT fk_export_jobs_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE export_schedules ADD CONSTRAINT fk_export_schedules_source_view_id FOREIGN KEY (workspace_id, source_view_id) REFERENCES saved_views (workspace_id, id); -- composite tenant FK
ALTER TABLE git_links ADD CONSTRAINT fk_git_links_author_user_id FOREIGN KEY (author_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE git_links ADD CONSTRAINT fk_git_links_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE git_links ADD CONSTRAINT fk_git_links_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE git_pr_reviewers ADD CONSTRAINT fk_git_pr_reviewers_reviewer_user_id FOREIGN KEY (reviewer_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE git_pull_requests ADD CONSTRAINT fk_git_pull_requests_author_user_id FOREIGN KEY (author_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE git_pull_requests ADD CONSTRAINT fk_git_pull_requests_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE git_pull_requests ADD CONSTRAINT fk_git_pull_requests_primary_issue_id FOREIGN KEY (workspace_id, primary_issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE git_pull_requests ADD CONSTRAINT fk_git_pull_requests_project_id FOREIGN KEY (workspace_id, project_id) REFERENCES projects (workspace_id, id); -- composite tenant FK
ALTER TABLE git_pull_requests ADD CONSTRAINT fk_git_pull_requests_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE git_repo_links ADD CONSTRAINT fk_git_repo_links_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE git_repo_links ADD CONSTRAINT fk_git_repo_links_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE git_status_mappings ADD CONSTRAINT fk_git_status_mappings_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE git_status_mappings ADD CONSTRAINT fk_git_status_mappings_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE git_status_mappings ADD CONSTRAINT fk_git_status_mappings_to_status_id FOREIGN KEY (workspace_id, to_status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE glossaries ADD CONSTRAINT fk_glossaries_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE glossaries ADD CONSTRAINT fk_glossaries_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE glossary_entries ADD CONSTRAINT fk_glossary_entries_glossary_id FOREIGN KEY (workspace_id, glossary_id) REFERENCES glossaries (workspace_id, id); -- composite tenant FK
ALTER TABLE import_created_entities ADD CONSTRAINT fk_import_created_entities_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE import_errors ADD CONSTRAINT fk_import_errors_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE import_jobs ADD CONSTRAINT fk_import_jobs_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE import_jobs ADD CONSTRAINT fk_import_jobs_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE import_jobs ADD CONSTRAINT fk_import_jobs_preset_id FOREIGN KEY (workspace_id, preset_id) REFERENCES import_mapping_presets (workspace_id, id); -- composite tenant FK
ALTER TABLE import_jobs ADD CONSTRAINT fk_import_jobs_previous_job_id FOREIGN KEY (workspace_id, previous_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE import_jobs ADD CONSTRAINT fk_import_jobs_source_file_id FOREIGN KEY (workspace_id, source_file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
ALTER TABLE import_placeholder_users ADD CONSTRAINT fk_import_placeholder_users_claimed_by_id FOREIGN KEY (claimed_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE import_placeholder_users ADD CONSTRAINT fk_import_placeholder_users_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE inbox_counters ADD CONSTRAINT fk_inbox_counters_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE incoming_webhook_endpoints ADD CONSTRAINT fk_incoming_webhook_endpoints_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE instance_operator_scopes ADD CONSTRAINT fk_instance_operator_scopes_granted_by_id FOREIGN KEY (granted_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE integrations ADD CONSTRAINT fk_integrations_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE notification_deliveries ADD CONSTRAINT fk_notification_deliveries_digest_id FOREIGN KEY (workspace_id, digest_id) REFERENCES notification_digests (workspace_id, id); -- composite tenant FK
ALTER TABLE notification_digests ADD CONSTRAINT fk_notification_digests_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE notification_digests ADD CONSTRAINT fk_notification_digests_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE notification_prefs ADD CONSTRAINT fk_notification_prefs_set_by_id FOREIGN KEY (set_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE notification_user_settings ADD CONSTRAINT fk_notification_user_settings_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE purge_runs ADD CONSTRAINT fk_purge_runs_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE push_subscriptions ADD CONSTRAINT fk_push_subscriptions_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE reminders ADD CONSTRAINT fk_reminders_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE retention_policies ADD CONSTRAINT fk_retention_policies_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE review_preferences ADD CONSTRAINT fk_review_preferences_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE review_user_state ADD CONSTRAINT fk_review_user_state_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE rule_chain_visits ADD CONSTRAINT fk_rule_chain_visits_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE rule_delays ADD CONSTRAINT fk_rule_delays_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE rule_references ADD CONSTRAINT fk_rule_references_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE rule_schedules ADD CONSTRAINT fk_rule_schedules_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE rules ADD CONSTRAINT fk_rules_config_version_id FOREIGN KEY (workspace_id, config_version_id) REFERENCES config_versions (workspace_id, id); -- composite tenant FK
ALTER TABLE support_access_grants ADD CONSTRAINT fk_support_access_grants_consent_by_id FOREIGN KEY (consent_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE support_access_grants ADD CONSTRAINT fk_support_access_grants_cosigned_by_id FOREIGN KEY (cosigned_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE support_access_grants ADD CONSTRAINT fk_support_access_grants_grantee_user_id FOREIGN KEY (grantee_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE support_access_grants ADD CONSTRAINT fk_support_access_grants_requested_by_id FOREIGN KEY (requested_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE support_access_grants ADD CONSTRAINT fk_support_access_grants_revoked_by_id FOREIGN KEY (revoked_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE sync_connectors ADD CONSTRAINT fk_sync_connectors_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE user_integration_accounts ADD CONSTRAINT fk_user_integration_accounts_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE webhook_teams ADD CONSTRAINT fk_webhook_teams_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE webhook_teams ADD CONSTRAINT fk_webhook_teams_webhook_id FOREIGN KEY (workspace_id, webhook_id) REFERENCES webhooks (workspace_id, id); -- composite tenant FK
ALTER TABLE workspace_account_state ADD CONSTRAINT fk_workspace_account_state_deployment_licence_id FOREIGN KEY (deployment_licence_id) REFERENCES deployment_licences (id); -- plain FK: `deployment_licences` is an instance table without `workspace_id`
ALTER TABLE workspace_account_state ADD CONSTRAINT fk_workspace_account_state_granted_by_id FOREIGN KEY (granted_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE workspace_account_state ADD CONSTRAINT fk_workspace_account_state_revoked_by_id FOREIGN KEY (revoked_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
CREATE INDEX ix_ban_events_deployment_licence_id ON ban_events (deployment_licence_id) WHERE deployment_licence_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (deployment_licences)
CREATE INDEX ix_channel_route_posts_issue_id ON channel_route_posts (workspace_id, issue_id); -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_chat_thread_messages_thread_link_id ON chat_thread_messages (workspace_id, thread_link_id); -- FK support: parent delete check and the children list of the parent (chat_thread_links)
CREATE INDEX ix_export_jobs_job_id ON export_jobs (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_export_jobs_source_view_id ON export_jobs (workspace_id, source_view_id) WHERE source_view_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (saved_views)
CREATE INDEX ix_export_jobs_team_id ON export_jobs (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_export_schedules_source_view_id ON export_schedules (workspace_id, source_view_id) WHERE source_view_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (saved_views)
CREATE INDEX ix_git_pull_requests_primary_issue_id ON git_pull_requests (workspace_id, primary_issue_id) WHERE primary_issue_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_git_pull_requests_project_id ON git_pull_requests (workspace_id, project_id) WHERE project_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (projects)
CREATE INDEX ix_git_pull_requests_team_id ON git_pull_requests (workspace_id, team_id); -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_git_status_mappings_rule_id ON git_status_mappings (workspace_id, rule_id) WHERE rule_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (rules)
CREATE INDEX ix_git_status_mappings_to_status_id ON git_status_mappings (workspace_id, to_status_id); -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_glossaries_customer_id ON glossaries (workspace_id, customer_id) WHERE customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_glossaries_team_id ON glossaries (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_import_jobs_integration_id ON import_jobs (workspace_id, integration_id) WHERE integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_import_jobs_job_id ON import_jobs (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_import_jobs_preset_id ON import_jobs (workspace_id, preset_id) WHERE preset_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (import_mapping_presets)
CREATE INDEX ix_import_jobs_previous_job_id ON import_jobs (workspace_id, previous_job_id) WHERE previous_job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (import_jobs)
CREATE INDEX ix_import_jobs_source_file_id ON import_jobs (workspace_id, source_file_id) WHERE source_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_import_placeholder_users_import_job_id ON import_placeholder_users (workspace_id, import_job_id); -- FK support: parent delete check and the children list of the parent (import_jobs)
CREATE INDEX ix_managed_secrets_current_version_id ON managed_secrets (workspace_id, current_version_id); -- FK support: parent delete check and the children list of the parent (managed_secret_versions)
CREATE INDEX ix_managed_secrets_next_version_id ON managed_secrets (workspace_id, next_version_id) WHERE next_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (versions)
CREATE INDEX ix_notification_deliveries_digest_id ON notification_deliveries (workspace_id, digest_id) WHERE digest_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (notification_digests)
CREATE INDEX ix_notification_digests_job_id ON notification_digests (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_purge_runs_job_id ON purge_runs (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_reminders_issue_id ON reminders (workspace_id, issue_id); -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_retention_policies_team_id ON retention_policies (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_rule_chain_visits_rule_id ON rule_chain_visits (workspace_id, rule_id); -- FK support: parent delete check and the children list of the parent (rules)
CREATE INDEX ix_rules_config_version_id ON rules (workspace_id, config_version_id) WHERE config_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (config_versions)
CREATE INDEX ix_rules_run_as_role_id ON rules (workspace_id, run_as_role_id) WHERE run_as_role_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (roles)
CREATE INDEX ix_sync_connectors_integration_id ON sync_connectors (workspace_id, integration_id); -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_voucher_redemptions_discount_id ON voucher_redemptions (workspace_id, discount_id) WHERE discount_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workspace_discounts)
CREATE INDEX ix_workspace_account_state_deployment_licence_id ON workspace_account_state (deployment_licence_id) WHERE deployment_licence_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (deployment_licences)
CREATE INDEX ix_workspace_discounts_voucher_redemption_id ON workspace_discounts (workspace_id, voucher_redemption_id) WHERE voucher_redemption_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (voucher_redemptions)
