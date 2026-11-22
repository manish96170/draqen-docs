-- Generated from the DB fix pass of 03-workflow-fields-config.md (moved out of the design doc, round 3 DEC-5).
-- One statement per line; trailing "-- comment" is read by db/extract.py. Applied by db/ddl-check/check.py on an empty PG16.
ALTER TABLE blueprint_versions ADD CONSTRAINT uq_blueprint_versions_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE field_change_jobs ADD CONSTRAINT uq_field_change_jobs_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE blueprint_versions ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE blueprints ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE branding ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE branding ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE config_drafts ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE config_drafts ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE config_versions ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE config_versions ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE custom_domains ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE custom_field_defs ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE custom_field_defs ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE custom_field_options ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE field_change_jobs ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE field_configs ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE field_configs ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE settings ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE settings ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE status_deletion_plans ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE status_visibility ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE statuses ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE statuses ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE team_role_defaults ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE terminology ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE ui_string_overrides ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE user_prefs ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE user_prefs ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE workflow_gates ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workflow_gates ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE workflow_transition_acl ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workflow_transitions ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workflow_transitions ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE workflows ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workflows ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE workspace_blueprint_applications ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workspace_regional ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workspace_regional ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE blueprint_versions ADD CONSTRAINT fk_blueprint_versions_blueprint_id FOREIGN KEY (workspace_id, blueprint_id) REFERENCES blueprints (workspace_id, id); -- composite tenant FK
ALTER TABLE branding ADD CONSTRAINT fk_branding_favicon_file_id FOREIGN KEY (workspace_id, favicon_file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
ALTER TABLE branding ADD CONSTRAINT fk_branding_logo_dark_file_id FOREIGN KEY (workspace_id, logo_dark_file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
ALTER TABLE branding ADD CONSTRAINT fk_branding_logo_file_id FOREIGN KEY (workspace_id, logo_file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
ALTER TABLE config_drafts ADD CONSTRAINT fk_config_drafts_published_version_id FOREIGN KEY (workspace_id, published_version_id) REFERENCES config_versions (workspace_id, id); -- composite tenant FK
ALTER TABLE custom_field_options ADD CONSTRAINT fk_custom_field_options_field_id FOREIGN KEY (workspace_id, field_id) REFERENCES custom_field_defs (workspace_id, id); -- composite tenant FK
ALTER TABLE effective_field_configs ADD CONSTRAINT fk_effective_field_configs_issue_type_id FOREIGN KEY (workspace_id, issue_type_id) REFERENCES issue_types (workspace_id, id); -- composite tenant FK
ALTER TABLE effective_field_configs ADD CONSTRAINT fk_effective_field_configs_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE field_change_backups ADD CONSTRAINT fk_field_change_backups_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE field_change_backups ADD CONSTRAINT fk_field_change_backups_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES field_change_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE field_change_jobs ADD CONSTRAINT fk_field_change_jobs_field_id FOREIGN KEY (workspace_id, field_id) REFERENCES custom_field_defs (workspace_id, id); -- composite tenant FK
ALTER TABLE field_change_jobs ADD CONSTRAINT fk_field_change_jobs_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE field_configs ADD CONSTRAINT fk_field_configs_custom_field_id FOREIGN KEY (workspace_id, custom_field_id) REFERENCES custom_field_defs (workspace_id, id); -- composite tenant FK
ALTER TABLE field_configs ADD CONSTRAINT fk_field_configs_issue_type_id FOREIGN KEY (workspace_id, issue_type_id) REFERENCES issue_types (workspace_id, id); -- composite tenant FK
ALTER TABLE field_configs ADD CONSTRAINT fk_field_configs_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE field_requirement_exemptions ADD CONSTRAINT fk_field_requirement_exemptions_field_id FOREIGN KEY (workspace_id, field_id) REFERENCES custom_field_defs (workspace_id, id); -- composite tenant FK
ALTER TABLE field_requirement_exemptions ADD CONSTRAINT fk_field_requirement_exemptions_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE field_requirement_exemptions ADD CONSTRAINT fk_field_requirement_exemptions_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES field_change_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE status_deletion_plans ADD CONSTRAINT fk_status_deletion_plans_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE status_deletion_plans ADD CONSTRAINT fk_status_deletion_plans_status_id FOREIGN KEY (workspace_id, status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE status_deletion_plans ADD CONSTRAINT fk_status_deletion_plans_workflow_id FOREIGN KEY (workspace_id, workflow_id) REFERENCES workflows (workspace_id, id); -- composite tenant FK
ALTER TABLE status_visibility ADD CONSTRAINT fk_status_visibility_group_id FOREIGN KEY (workspace_id, group_id) REFERENCES groups (workspace_id, id); -- composite tenant FK
ALTER TABLE status_visibility ADD CONSTRAINT fk_status_visibility_role_id FOREIGN KEY (workspace_id, role_id) REFERENCES roles (workspace_id, id); -- composite tenant FK
ALTER TABLE status_visibility ADD CONSTRAINT fk_status_visibility_status_id FOREIGN KEY (workspace_id, status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE status_visibility ADD CONSTRAINT fk_status_visibility_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE team_role_defaults ADD CONSTRAINT fk_team_role_defaults_field_id FOREIGN KEY (workspace_id, field_id) REFERENCES custom_field_defs (workspace_id, id); -- composite tenant FK
ALTER TABLE team_role_defaults ADD CONSTRAINT fk_team_role_defaults_issue_type_id FOREIGN KEY (workspace_id, issue_type_id) REFERENCES issue_types (workspace_id, id); -- composite tenant FK
ALTER TABLE team_role_defaults ADD CONSTRAINT fk_team_role_defaults_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_gates ADD CONSTRAINT fk_workflow_gates_transition_id FOREIGN KEY (workspace_id, transition_id) REFERENCES workflow_transitions (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_gates ADD CONSTRAINT fk_workflow_gates_workflow_id FOREIGN KEY (workspace_id, workflow_id) REFERENCES workflows (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_transition_acl ADD CONSTRAINT fk_workflow_transition_acl_group_id FOREIGN KEY (workspace_id, group_id) REFERENCES groups (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_transition_acl ADD CONSTRAINT fk_workflow_transition_acl_role_id FOREIGN KEY (workspace_id, role_id) REFERENCES roles (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_transition_acl ADD CONSTRAINT fk_workflow_transition_acl_transition_id FOREIGN KEY (workspace_id, transition_id) REFERENCES workflow_transitions (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_transitions ADD CONSTRAINT fk_workflow_transitions_from_status_id FOREIGN KEY (workspace_id, from_status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_transitions ADD CONSTRAINT fk_workflow_transitions_to_status_id FOREIGN KEY (workspace_id, to_status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_transitions ADD CONSTRAINT fk_workflow_transitions_workflow_id FOREIGN KEY (workspace_id, workflow_id) REFERENCES workflows (workspace_id, id); -- composite tenant FK
ALTER TABLE workspace_blueprint_applications ADD CONSTRAINT fk_workspace_blueprint_applications_blueprint_id FOREIGN KEY (workspace_id, blueprint_id) REFERENCES blueprints (workspace_id, id); -- composite tenant FK
ALTER TABLE workspace_blueprint_applications ADD CONSTRAINT fk_workspace_blueprint_applications_blueprint_version_id FOREIGN KEY (workspace_id, blueprint_version_id) REFERENCES blueprint_versions (workspace_id, id); -- composite tenant FK
ALTER TABLE workspace_blueprint_applications ADD CONSTRAINT fk_workspace_blueprint_applications_draft_id FOREIGN KEY (workspace_id, draft_id) REFERENCES config_drafts (workspace_id, id); -- composite tenant FK
CREATE INDEX ix_blueprint_versions_signing_key_id ON blueprint_versions (workspace_id, signing_key_id) WHERE signing_key_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (blueprint_trusted_keys)
CREATE INDEX ix_branding_favicon_file_id ON branding (workspace_id, favicon_file_id) WHERE favicon_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_branding_logo_dark_file_id ON branding (workspace_id, logo_dark_file_id) WHERE logo_dark_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_branding_logo_file_id ON branding (workspace_id, logo_file_id) WHERE logo_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_config_drafts_published_version_id ON config_drafts (workspace_id, published_version_id) WHERE published_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (config_versions)
CREATE INDEX ix_effective_field_configs_issue_type_id ON effective_field_configs (workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_types)
CREATE INDEX ix_field_change_backups_issue_id ON field_change_backups (workspace_id, issue_id); -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_field_change_jobs_job_id ON field_change_jobs (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_field_configs_custom_field_id ON field_configs (workspace_id, custom_field_id) WHERE custom_field_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (custom_field_defs)
CREATE INDEX ix_field_requirement_exemptions_field_id ON field_requirement_exemptions (workspace_id, field_id); -- FK support: parent delete check and the children list of the parent (custom_field_defs)
CREATE INDEX ix_project_role_defaults_field_id ON project_role_defaults (workspace_id, field_id); -- FK support: parent delete check and the children list of the parent (custom_field_defs)
CREATE INDEX ix_status_deletion_plans_job_id ON status_deletion_plans (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_status_deletion_plans_workflow_id ON status_deletion_plans (workspace_id, workflow_id); -- FK support: parent delete check and the children list of the parent (workflows)
CREATE INDEX ix_status_visibility_status_id ON status_visibility (workspace_id, status_id); -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_team_role_defaults_field_id ON team_role_defaults (workspace_id, field_id); -- FK support: parent delete check and the children list of the parent (custom_field_defs)
CREATE INDEX ix_team_role_defaults_issue_type_id ON team_role_defaults (workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_types)
CREATE INDEX ix_workflow_transitions_from_status_id ON workflow_transitions (workspace_id, from_status_id) WHERE from_status_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_workflow_transitions_to_status_id ON workflow_transitions (workspace_id, to_status_id); -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_workspace_blueprint_applications_blueprint_version_id ON workspace_blueprint_applications (workspace_id, blueprint_version_id); -- FK support: parent delete check and the children list of the parent (blueprint_versions)
CREATE INDEX ix_workspace_blueprint_applications_draft_id ON workspace_blueprint_applications (workspace_id, draft_id) WHERE draft_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (config_drafts)
