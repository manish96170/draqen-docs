-- Generated from the DB fix pass of 04-planning-views-content.md (moved out of the design doc, round 3 DEC-5).
-- One statement per line; trailing "-- comment" is read by db/extract.py. Applied by db/ddl-check/check.py on an empty PG16.
ALTER TABLE cycles ADD CONSTRAINT uq_cycles_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE dashboards ADD CONSTRAINT uq_dashboards_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE documents ADD CONSTRAINT uq_documents_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE kb_articles ADD CONSTRAINT uq_kb_articles_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE saved_views ADD CONSTRAINT uq_saved_views_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE cycles ADD CONSTRAINT fk_cycles_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE cycles ADD CONSTRAINT fk_cycles_review_document_id FOREIGN KEY (workspace_id, review_document_id) REFERENCES documents (workspace_id, id); -- composite tenant FK
ALTER TABLE cycles ADD CONSTRAINT fk_cycles_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE dashboards ADD CONSTRAINT fk_dashboards_cloned_from_id FOREIGN KEY (workspace_id, cloned_from_id) REFERENCES dashboards (workspace_id, id); -- composite tenant FK
ALTER TABLE dashboards ADD CONSTRAINT fk_dashboards_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE doc_updates ADD CONSTRAINT fk_doc_updates_document_id FOREIGN KEY (workspace_id, document_id) REFERENCES documents (workspace_id, id); -- composite tenant FK
ALTER TABLE documents ADD CONSTRAINT fk_documents_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE documents ADD CONSTRAINT fk_documents_cycle_id FOREIGN KEY (workspace_id, cycle_id) REFERENCES cycles (workspace_id, id); -- composite tenant FK
ALTER TABLE documents ADD CONSTRAINT fk_documents_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE documents ADD CONSTRAINT fk_documents_parent_id FOREIGN KEY (workspace_id, parent_id) REFERENCES documents (workspace_id, id); -- composite tenant FK
ALTER TABLE documents ADD CONSTRAINT fk_documents_project_id FOREIGN KEY (workspace_id, project_id) REFERENCES projects (workspace_id, id); -- composite tenant FK
ALTER TABLE documents ADD CONSTRAINT fk_documents_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE kb_articles ADD CONSTRAINT fk_kb_articles_category_id FOREIGN KEY (workspace_id, category_id) REFERENCES kb_categories (workspace_id, id); -- composite tenant FK
ALTER TABLE kb_articles ADD CONSTRAINT fk_kb_articles_draft_version_id FOREIGN KEY (workspace_id, draft_version_id) REFERENCES kb_article_versions (workspace_id, id) DEFERRABLE INITIALLY DEFERRED; -- composite tenant FK
ALTER TABLE kb_articles ADD CONSTRAINT fk_kb_articles_published_version_id FOREIGN KEY (workspace_id, published_version_id) REFERENCES kb_article_versions (workspace_id, id) DEFERRABLE INITIALLY DEFERRED; -- composite tenant FK
ALTER TABLE kb_articles ADD CONSTRAINT fk_kb_articles_translation_group_id FOREIGN KEY (workspace_id, translation_group_id) REFERENCES kb_translation_groups (workspace_id, id); -- composite tenant FK
ALTER TABLE projects ADD CONSTRAINT fk_projects_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE projects ADD CONSTRAINT fk_projects_latest_update_id FOREIGN KEY (workspace_id, latest_update_id) REFERENCES project_updates (workspace_id, id); -- composite tenant FK
ALTER TABLE projects ADD CONSTRAINT fk_projects_lead_id FOREIGN KEY (workspace_id, lead_id) REFERENCES workspace_members (workspace_id, user_id); -- user reference to the member row (04 composite-FK convention)
ALTER TABLE projects ADD CONSTRAINT fk_projects_template_id FOREIGN KEY (workspace_id, template_id) REFERENCES project_templates (workspace_id, id); -- composite tenant FK
ALTER TABLE saved_views ADD CONSTRAINT fk_saved_views_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE share_links ADD CONSTRAINT fk_share_links_restrict_customer_id FOREIGN KEY (workspace_id, restrict_customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE share_links ADD CONSTRAINT fk_share_links_snapshot_file_id FOREIGN KEY (workspace_id, snapshot_file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
CREATE INDEX ix_collab_chunks_user_id ON collab_chunks (workspace_id, user_id); -- FK support: parent delete check and the children list of the parent (workspace_members)
CREATE INDEX ix_cycle_completion_items_from_cycle_id ON cycle_completion_items (workspace_id, from_cycle_id); -- FK support: parent delete check and the children list of the parent (cycles)
CREATE INDEX ix_cycle_completion_items_prev_status_id ON cycle_completion_items (workspace_id, prev_status_id) WHERE prev_status_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_cycle_completions_target_cycle_id ON cycle_completions (workspace_id, target_cycle_id) WHERE target_cycle_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (cycles)
CREATE INDEX ix_cycles_import_job_id ON cycles (workspace_id, import_job_id) WHERE import_job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (import_jobs)
CREATE INDEX ix_cycles_review_document_id ON cycles (workspace_id, review_document_id) WHERE review_document_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (documents)
CREATE INDEX ix_dashboard_schedule_runs_file_id ON dashboard_schedule_runs (workspace_id, file_id) WHERE file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_dashboard_schedules_run_as_user_id ON dashboard_schedules (workspace_id, run_as_user_id); -- FK support: parent delete check and the children list of the parent (workspace_members)
CREATE INDEX ix_dashboards_cloned_from_id ON dashboards (workspace_id, cloned_from_id) WHERE cloned_from_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (dashboards)
CREATE INDEX ix_doc_edit_requests_requester_id ON doc_edit_requests (workspace_id, requester_id); -- FK support: parent delete check and the children list of the parent (workspace_members)
CREATE INDEX ix_document_comments_parent_id ON document_comments (workspace_id, parent_id) WHERE parent_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (document_comments)
CREATE INDEX ix_document_templates_team_id ON document_templates (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_documents_customer_id ON documents (workspace_id, customer_id) WHERE customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_documents_import_job_id ON documents (workspace_id, import_job_id) WHERE import_job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (import_jobs)
CREATE INDEX ix_documents_project_id ON documents (workspace_id, project_id) WHERE project_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (projects)
CREATE INDEX ix_documents_team_id ON documents (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_kb_article_versions_author_id ON kb_article_versions (workspace_id, author_id) WHERE author_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workspace_members)
CREATE INDEX ix_kb_article_versions_category_id ON kb_article_versions (workspace_id, category_id) WHERE category_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (kb_categories)
CREATE INDEX ix_kb_article_versions_reviewer_id ON kb_article_versions (workspace_id, reviewer_id) WHERE reviewer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workspace_members)
CREATE INDEX ix_kb_article_versions_source_version_id ON kb_article_versions (workspace_id, source_version_id) WHERE source_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (versions)
CREATE INDEX ix_kb_articles_category_id ON kb_articles (workspace_id, category_id) WHERE category_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (kb_categories)
CREATE INDEX ix_kb_articles_draft_version_id ON kb_articles (workspace_id, draft_version_id) WHERE draft_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (kb_article_versions)
CREATE INDEX ix_kb_articles_published_version_id ON kb_articles (workspace_id, published_version_id) WHERE published_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (kb_article_versions)
CREATE INDEX ix_kb_categories_parent_id ON kb_categories (workspace_id, parent_id) WHERE parent_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (kb_categories)
CREATE INDEX ix_kb_categories_translation_group_id ON kb_categories (workspace_id, translation_group_id) WHERE translation_group_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (kb_translation_groups)
CREATE INDEX ix_kb_deflections_article_id ON kb_deflections (workspace_id, article_id) WHERE article_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (kb_articles)
CREATE INDEX ix_kb_deflections_issue_id ON kb_deflections (workspace_id, issue_id) WHERE issue_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_kb_deflections_user_id ON kb_deflections (workspace_id, user_id) WHERE user_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workspace_members)
CREATE INDEX ix_kb_feedback_article_version_id ON kb_feedback (workspace_id, article_version_id) WHERE article_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (kb_article_versions)
CREATE INDEX ix_kb_feedback_user_id ON kb_feedback (workspace_id, user_id) WHERE user_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workspace_members)
CREATE INDEX ix_project_resources_file_id ON project_resources (workspace_id, file_id) WHERE file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_projects_import_job_id ON projects (workspace_id, import_job_id) WHERE import_job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (import_jobs)
CREATE INDEX ix_projects_latest_update_id ON projects (workspace_id, latest_update_id) WHERE latest_update_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (project_updates)
CREATE INDEX ix_projects_template_id ON projects (workspace_id, template_id) WHERE template_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (project_templates)
CREATE INDEX ix_share_links_restrict_customer_id ON share_links (workspace_id, restrict_customer_id) WHERE restrict_customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_share_links_snapshot_file_id ON share_links (workspace_id, snapshot_file_id) WHERE snapshot_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_versions_import_job_id ON versions (workspace_id, import_job_id) WHERE import_job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (import_jobs)
ALTER TABLE project_statuses ADD CONSTRAINT uq_project_statuses_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE initiatives ADD CONSTRAINT uq_initiatives_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE initiative_updates ADD CONSTRAINT uq_initiative_updates_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE release_pipelines ADD CONSTRAINT uq_release_pipelines_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE projects ADD CONSTRAINT fk_projects_status_id FOREIGN KEY (workspace_id, status_id) REFERENCES project_statuses (workspace_id, id); -- composite tenant FK (batch 27)
ALTER TABLE projects ADD CONSTRAINT fk_projects_initiative_id FOREIGN KEY (workspace_id, initiative_id) REFERENCES initiatives (workspace_id, id); -- composite tenant FK (batch 27)
ALTER TABLE initiatives ADD CONSTRAINT fk_initiatives_owner_id FOREIGN KEY (workspace_id, owner_id) REFERENCES workspace_members (workspace_id, user_id); -- user reference to the member row (04 composite-FK convention)
ALTER TABLE initiatives ADD CONSTRAINT fk_initiatives_latest_update_id FOREIGN KEY (workspace_id, latest_update_id) REFERENCES initiative_updates (workspace_id, id); -- composite tenant FK
ALTER TABLE initiative_updates ADD CONSTRAINT fk_initiative_updates_initiative_id FOREIGN KEY (workspace_id, initiative_id) REFERENCES initiatives (workspace_id, id); -- composite tenant FK
ALTER TABLE initiative_updates ADD CONSTRAINT fk_initiative_updates_author_id FOREIGN KEY (workspace_id, author_id) REFERENCES workspace_members (workspace_id, user_id); -- user reference to the member row (04 composite-FK convention)
ALTER TABLE release_pipelines ADD CONSTRAINT fk_release_pipelines_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE release_pipelines ADD CONSTRAINT fk_release_pipelines_project_id FOREIGN KEY (workspace_id, project_id) REFERENCES projects (workspace_id, id); -- composite tenant FK
ALTER TABLE versions ADD CONSTRAINT fk_versions_pipeline_id FOREIGN KEY (workspace_id, pipeline_id) REFERENCES release_pipelines (workspace_id, id); -- composite tenant FK (batch 27, later)
CREATE INDEX ix_projects_status_id ON projects (workspace_id, status_id); -- FK support: parent delete check and the children list of the parent (project_statuses)
CREATE INDEX ix_initiatives_latest_update_id ON initiatives (workspace_id, latest_update_id) WHERE latest_update_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (initiative_updates)
CREATE INDEX ix_initiatives_owner_id_fk ON initiatives (workspace_id, owner_id) WHERE owner_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workspace_members)
CREATE INDEX ix_initiative_updates_initiative_id ON initiative_updates (workspace_id, initiative_id, created_at DESC, id DESC) WHERE deleted_at IS NULL; -- initiative updates feed keyset
CREATE INDEX ix_initiative_updates_author_id ON initiative_updates (workspace_id, author_id, created_at DESC); -- FK support and author list
CREATE INDEX ix_release_pipelines_team_id ON release_pipelines (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_release_pipelines_project_id ON release_pipelines (workspace_id, project_id) WHERE project_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (projects)
CREATE INDEX ix_versions_pipeline_id ON versions (workspace_id, pipeline_id) WHERE pipeline_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (release_pipelines)
