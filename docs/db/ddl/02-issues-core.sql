-- Generated from the DB fix pass of 02-issues-core.md (moved out of the design doc, round 3 DEC-5).
-- One statement per line; trailing "-- comment" is read by db/extract.py. Applied by db/ddl-check/check.py on an empty PG16.
ALTER TABLE attachments ADD CONSTRAINT uq_attachments_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE attachments ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE checklist_items ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE components ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE files ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE issue_drafts ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE issue_relations ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE issue_templates ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE issue_type_rules ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE issue_types ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE labels ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE reactions ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE resolutions ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE worklogs ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE attachments ADD CONSTRAINT fk_attachments_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id) ON DELETE SET NULL (import_job_id); -- composite tenant FK
ALTER TABLE attachments ADD CONSTRAINT fk_attachments_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK
ALTER TABLE checklist_items ADD CONSTRAINT fk_checklist_items_done_by_id FOREIGN KEY (workspace_id, done_by_id) REFERENCES workspace_members (workspace_id, user_id); -- composite FK to the member row (00-conventions section 2)
ALTER TABLE checklist_items ADD CONSTRAINT fk_checklist_items_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK
ALTER TABLE comments ADD CONSTRAINT fk_comments_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id) ON DELETE SET NULL (import_job_id); -- composite tenant FK
ALTER TABLE comments ADD CONSTRAINT fk_comments_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK
ALTER TABLE comments ADD CONSTRAINT fk_comments_parent_comment_id FOREIGN KEY (workspace_id, parent_comment_id) REFERENCES comments (workspace_id, id); -- composite tenant FK
ALTER TABLE comments ADD CONSTRAINT fk_comments_resolved_by_id FOREIGN KEY (workspace_id, resolved_by_id) REFERENCES workspace_members (workspace_id, user_id); -- composite FK to the member row (00-conventions section 2)
ALTER TABLE components ADD CONSTRAINT fk_components_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_drafts ADD CONSTRAINT fk_issue_drafts_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_relations ADD CONSTRAINT fk_issue_relations_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK
ALTER TABLE issue_relations ADD CONSTRAINT fk_issue_relations_related_issue_id FOREIGN KEY (workspace_id, related_issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK
ALTER TABLE issue_subscribers ADD CONSTRAINT fk_issue_subscribers_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK
ALTER TABLE issue_templates ADD CONSTRAINT fk_issue_templates_issue_type_id FOREIGN KEY (workspace_id, issue_type_id) REFERENCES issue_types (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_templates ADD CONSTRAINT fk_issue_templates_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_text_versions ADD CONSTRAINT fk_issue_text_versions_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK
ALTER TABLE labels ADD CONSTRAINT fk_labels_parent_label_id FOREIGN KEY (workspace_id, parent_label_id) REFERENCES labels (workspace_id, id); -- composite tenant FK
ALTER TABLE mentions ADD CONSTRAINT fk_mentions_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK
ALTER TABLE reactions ADD CONSTRAINT fk_reactions_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK
ALTER TABLE security_level_members ADD CONSTRAINT fk_security_level_members_group_id FOREIGN KEY (workspace_id, group_id) REFERENCES groups (workspace_id, id); -- composite tenant FK
ALTER TABLE security_level_members ADD CONSTRAINT fk_security_level_members_user_id FOREIGN KEY (workspace_id, user_id) REFERENCES workspace_members (workspace_id, user_id); -- composite FK to the member row (00-conventions section 2)
ALTER TABLE worklogs ADD CONSTRAINT fk_worklogs_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id) ON DELETE SET NULL (import_job_id); -- composite tenant FK
ALTER TABLE worklogs ADD CONSTRAINT fk_worklogs_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK
CREATE INDEX ix_attachments_import_job_id ON attachments (workspace_id, import_job_id); -- FK support: parent delete check and the children list of the parent (import_jobs)
CREATE INDEX ix_checklist_items_assignee_id ON checklist_items (workspace_id, assignee_id) WHERE assignee_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workspace_members)
CREATE INDEX ix_comments_import_job_id ON comments (workspace_id, import_job_id); -- FK support: parent delete check and the children list of the parent (import_jobs)
CREATE INDEX ix_issue_drafts_team_id ON issue_drafts (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_issue_templates_issue_type_id ON issue_templates (workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_types)
CREATE INDEX ix_issues_cycle_id ON issues (workspace_id, cycle_id) WHERE cycle_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (cycles)
CREATE INDEX ix_issues_milestone_id ON issues (workspace_id, milestone_id) WHERE milestone_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (milestones)
CREATE INDEX ix_issues_project_id ON issues (workspace_id, project_id) WHERE project_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (projects)
CREATE INDEX ix_issues_security_level_id ON issues (workspace_id, security_level_id) WHERE security_level_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (security_levels)
CREATE INDEX ix_reactions_user_id ON reactions (workspace_id, user_id); -- FK support: parent delete check and the children list of the parent (workspace_members)
CREATE INDEX ix_security_default_rules_issue_type_id ON security_default_rules (workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_types)
CREATE INDEX ix_security_default_rules_project_id ON security_default_rules (workspace_id, project_id) WHERE project_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (projects)
CREATE INDEX ix_security_default_rules_team_id ON security_default_rules (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_security_level_members_level_id ON security_level_members (workspace_id, level_id); -- FK support: parent delete check and the children list of the parent (security_levels)
CREATE INDEX ix_security_level_owners_level_id ON security_level_owners (workspace_id, level_id); -- FK support: parent delete check and the children list of the parent (security_levels)
CREATE INDEX ix_worklogs_import_job_id ON worklogs (workspace_id, import_job_id); -- FK support: parent delete check and the children list of the parent (import_jobs)
