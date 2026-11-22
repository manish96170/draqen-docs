-- Generated from the DB fix pass of 05-service-desk.md (moved out of the design doc, round 3 DEC-5).
-- One statement per line; trailing "-- comment" is read by db/extract.py. Applied by db/ddl-check/check.py on an empty PG16.
ALTER TABLE calendars ADD CONSTRAINT uq_calendars_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE canned_response_categories ADD CONSTRAINT uq_canned_response_categories_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE customer_contacts ADD CONSTRAINT uq_customer_contacts_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE customer_requests ADD CONSTRAINT uq_customer_requests_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE customer_tiers ADD CONSTRAINT uq_customer_tiers_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE email_addresses ADD CONSTRAINT uq_email_addresses_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE email_domains ADD CONSTRAINT uq_email_domains_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE email_messages ADD CONSTRAINT uq_email_messages_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE intake_sources ADD CONSTRAINT uq_intake_sources_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE issue_sla ADD CONSTRAINT uq_issue_sla_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE sla_policies ADD CONSTRAINT uq_sla_policies_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE sla_policy_versions ADD CONSTRAINT uq_sla_policy_versions_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE calendar_hours ADD CONSTRAINT fk_calendar_hours_calendar_id FOREIGN KEY (workspace_id, calendar_id) REFERENCES calendars (workspace_id, id); -- composite tenant FK
ALTER TABLE canned_response_categories ADD CONSTRAINT fk_canned_response_categories_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE canned_response_translations ADD CONSTRAINT fk_canned_response_translations_canned_response_id FOREIGN KEY (canned_response_id) REFERENCES canned_responses (id); -- FK
ALTER TABLE canned_responses ADD CONSTRAINT fk_canned_responses_category_id FOREIGN KEY (workspace_id, category_id) REFERENCES canned_response_categories (workspace_id, id); -- composite tenant FK
ALTER TABLE canned_responses ADD CONSTRAINT fk_canned_responses_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_responses ADD CONSTRAINT fk_csat_responses_answered_by_id FOREIGN KEY (answered_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE csat_responses ADD CONSTRAINT fk_csat_responses_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_responses ADD CONSTRAINT fk_csat_responses_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_responses ADD CONSTRAINT fk_csat_responses_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_survey_templates ADD CONSTRAINT fk_csat_survey_templates_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_surveys ADD CONSTRAINT fk_csat_surveys_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_surveys ADD CONSTRAINT fk_csat_surveys_delivery_email_message_id FOREIGN KEY (workspace_id, delivery_email_message_id) REFERENCES email_messages (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_surveys ADD CONSTRAINT fk_csat_surveys_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_surveys ADD CONSTRAINT fk_csat_surveys_recipient_user_id FOREIGN KEY (recipient_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE csat_surveys ADD CONSTRAINT fk_csat_surveys_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_contacts ADD CONSTRAINT fk_customer_contacts_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_domains ADD CONSTRAINT fk_customer_domains_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_merges ADD CONSTRAINT fk_customer_merges_source_customer_id FOREIGN KEY (workspace_id, source_customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_merges ADD CONSTRAINT fk_customer_merges_target_customer_id FOREIGN KEY (workspace_id, target_customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_notes ADD CONSTRAINT fk_customer_notes_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_request_issues ADD CONSTRAINT fk_customer_request_issues_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_request_issues ADD CONSTRAINT fk_customer_request_issues_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_request_issues ADD CONSTRAINT fk_customer_request_issues_request_id FOREIGN KEY (workspace_id, request_id) REFERENCES customer_requests (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_requests ADD CONSTRAINT fk_customer_requests_contact_id FOREIGN KEY (workspace_id, contact_id) REFERENCES customer_contacts (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_requests ADD CONSTRAINT fk_customer_requests_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_requests ADD CONSTRAINT fk_customer_requests_source_email_message_id FOREIGN KEY (workspace_id, source_email_message_id) REFERENCES email_messages (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_tiers ADD CONSTRAINT fk_customer_tiers_sla_calendar_id FOREIGN KEY (workspace_id, sla_calendar_id) REFERENCES calendars (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_tiers ADD CONSTRAINT fk_customer_tiers_sla_policy_id FOREIGN KEY (workspace_id, sla_policy_id) REFERENCES sla_policies (workspace_id, id); -- composite tenant FK
ALTER TABLE customers ADD CONSTRAINT fk_customers_hide_label_id FOREIGN KEY (workspace_id, hide_label_id) REFERENCES labels (workspace_id, id); -- composite tenant FK
ALTER TABLE customers ADD CONSTRAINT fk_customers_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE customers ADD CONSTRAINT fk_customers_logo_file_id FOREIGN KEY (workspace_id, logo_file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
ALTER TABLE customers ADD CONSTRAINT fk_customers_merged_into_customer_id FOREIGN KEY (workspace_id, merged_into_customer_id) REFERENCES customers (workspace_id, id) DEFERRABLE INITIALLY DEFERRED; -- composite tenant FK
ALTER TABLE customers ADD CONSTRAINT fk_customers_sla_policy_id FOREIGN KEY (workspace_id, sla_policy_id) REFERENCES sla_policies (workspace_id, id); -- composite tenant FK
ALTER TABLE customers ADD CONSTRAINT fk_customers_tier_id FOREIGN KEY (workspace_id, tier_id) REFERENCES customer_tiers (workspace_id, id); -- composite tenant FK
ALTER TABLE email_addresses ADD CONSTRAINT fk_email_addresses_domain_id FOREIGN KEY (workspace_id, domain_id) REFERENCES email_domains (workspace_id, id); -- composite tenant FK
ALTER TABLE email_addresses ADD CONSTRAINT fk_email_addresses_intake_source_id FOREIGN KEY (workspace_id, intake_source_id) REFERENCES intake_sources (workspace_id, id); -- composite tenant FK
ALTER TABLE email_domains ADD CONSTRAINT fk_email_domains_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE email_message_attachments ADD CONSTRAINT fk_email_message_attachments_attachment_id FOREIGN KEY (workspace_id, attachment_id) REFERENCES attachments (workspace_id, id); -- composite tenant FK
ALTER TABLE email_message_attachments ADD CONSTRAINT fk_email_message_attachments_email_message_id FOREIGN KEY (workspace_id, email_message_id) REFERENCES email_messages (workspace_id, id); -- composite tenant FK
ALTER TABLE email_message_attachments ADD CONSTRAINT fk_email_message_attachments_file_id FOREIGN KEY (workspace_id, file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
ALTER TABLE email_messages ADD CONSTRAINT fk_email_messages_comment_id FOREIGN KEY (workspace_id, comment_id) REFERENCES comments (workspace_id, id); -- composite tenant FK
ALTER TABLE email_messages ADD CONSTRAINT fk_email_messages_email_address_id FOREIGN KEY (workspace_id, email_address_id) REFERENCES email_addresses (workspace_id, id); -- composite tenant FK
ALTER TABLE email_messages ADD CONSTRAINT fk_email_messages_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE email_suppressions ADD CONSTRAINT fk_email_suppressions_source_message_id FOREIGN KEY (workspace_id, source_message_id) REFERENCES email_messages (workspace_id, id); -- composite tenant FK
ALTER TABLE holidays ADD CONSTRAINT fk_holidays_calendar_id FOREIGN KEY (workspace_id, calendar_id) REFERENCES calendars (workspace_id, id); -- composite tenant FK
ALTER TABLE intake_sources ADD CONSTRAINT fk_intake_sources_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE intake_sources ADD CONSTRAINT fk_intake_sources_issue_type_id FOREIGN KEY (workspace_id, issue_type_id) REFERENCES issue_types (workspace_id, id); -- composite tenant FK
ALTER TABLE intake_sources ADD CONSTRAINT fk_intake_sources_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE intake_sources ADD CONSTRAINT fk_intake_sources_template_id FOREIGN KEY (workspace_id, template_id) REFERENCES issue_templates (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_email_participants ADD CONSTRAINT fk_issue_email_participants_added_from_message_id FOREIGN KEY (workspace_id, added_from_message_id) REFERENCES email_messages (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_email_participants ADD CONSTRAINT fk_issue_email_participants_contact_id FOREIGN KEY (workspace_id, contact_id) REFERENCES customer_contacts (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_email_participants ADD CONSTRAINT fk_issue_email_participants_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_email_participants ADD CONSTRAINT fk_issue_email_participants_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE issue_sla ADD CONSTRAINT fk_issue_sla_calendar_id FOREIGN KEY (workspace_id, calendar_id) REFERENCES calendars (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_sla ADD CONSTRAINT fk_issue_sla_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_sla ADD CONSTRAINT fk_issue_sla_policy_id FOREIGN KEY (workspace_id, policy_id) REFERENCES sla_policies (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_sla ADD CONSTRAINT fk_issue_sla_policy_version_id FOREIGN KEY (workspace_id, policy_version_id) REFERENCES sla_policy_versions (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_sla_pauses ADD CONSTRAINT fk_issue_sla_pauses_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_sla_pauses ADD CONSTRAINT fk_issue_sla_pauses_issue_sla_id FOREIGN KEY (workspace_id, issue_sla_id) REFERENCES issue_sla (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_sla_pauses ADD CONSTRAINT fk_issue_sla_pauses_status_id FOREIGN KEY (workspace_id, status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE macros ADD CONSTRAINT fk_macros_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE presence ADD CONSTRAINT fk_presence_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE presence ADD CONSTRAINT fk_presence_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE queue_rr_state ADD CONSTRAINT fk_queue_rr_state_last_user_id FOREIGN KEY (last_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE sla_applicability_rules ADD CONSTRAINT fk_sla_applicability_rules_policy_id FOREIGN KEY (workspace_id, policy_id) REFERENCES sla_policies (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_applicability_rules ADD CONSTRAINT fk_sla_applicability_rules_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_calendar_assignments ADD CONSTRAINT fk_sla_calendar_assignments_calendar_id FOREIGN KEY (workspace_id, calendar_id) REFERENCES calendars (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_calendar_assignments ADD CONSTRAINT fk_sla_calendar_assignments_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_overrides ADD CONSTRAINT fk_sla_overrides_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_pause_rules ADD CONSTRAINT fk_sla_pause_rules_policy_version_id FOREIGN KEY (workspace_id, policy_version_id) REFERENCES sla_policy_versions (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_pause_rules ADD CONSTRAINT fk_sla_pause_rules_status_id FOREIGN KEY (workspace_id, status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_policies ADD CONSTRAINT fk_sla_policies_current_version_id FOREIGN KEY (workspace_id, current_version_id) REFERENCES sla_policy_versions (workspace_id, id) DEFERRABLE INITIALLY DEFERRED; -- composite tenant FK
ALTER TABLE sla_policies ADD CONSTRAINT fk_sla_policies_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_policy_versions ADD CONSTRAINT fk_sla_policy_versions_policy_id FOREIGN KEY (workspace_id, policy_id) REFERENCES sla_policies (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_targets ADD CONSTRAINT fk_sla_targets_issue_type_id FOREIGN KEY (workspace_id, issue_type_id) REFERENCES issue_types (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_targets ADD CONSTRAINT fk_sla_targets_policy_version_id FOREIGN KEY (workspace_id, policy_version_id) REFERENCES sla_policy_versions (workspace_id, id); -- composite tenant FK
CREATE INDEX ix_csat_surveys_customer_id ON csat_surveys (workspace_id, customer_id) WHERE customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_csat_surveys_delivery_email_message_id ON csat_surveys (workspace_id, delivery_email_message_id) WHERE delivery_email_message_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (email_messages)
CREATE INDEX ix_customer_tiers_sla_calendar_id ON customer_tiers (workspace_id, sla_calendar_id) WHERE sla_calendar_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (calendars)
CREATE INDEX ix_customer_tiers_sla_policy_id ON customer_tiers (workspace_id, sla_policy_id) WHERE sla_policy_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_customers_hide_label_id ON customers (workspace_id, hide_label_id) WHERE hide_label_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (labels)
CREATE INDEX ix_customers_import_job_id ON customers (workspace_id, import_job_id) WHERE import_job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (import_jobs)
CREATE INDEX ix_customers_logo_file_id ON customers (workspace_id, logo_file_id) WHERE logo_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_customers_merged_into_customer_id ON customers (workspace_id, merged_into_customer_id) WHERE merged_into_customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_customers_organization_id ON customers (workspace_id, organization_id) WHERE organization_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workspace_organizations)
CREATE INDEX ix_customers_sla_policy_id ON customers (workspace_id, sla_policy_id) WHERE sla_policy_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_email_addresses_domain_id ON email_addresses (workspace_id, domain_id) WHERE domain_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (email_domains)
CREATE INDEX ix_email_addresses_inbound_integration_id ON email_addresses (workspace_id, inbound_integration_id) WHERE inbound_integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_email_addresses_intake_source_id ON email_addresses (workspace_id, intake_source_id); -- FK support: parent delete check and the children list of the parent (intake_sources)
CREATE INDEX ix_email_addresses_outbound_integration_id ON email_addresses (workspace_id, outbound_integration_id) WHERE outbound_integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_email_domains_integration_id ON email_domains (workspace_id, integration_id) WHERE integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_email_message_attachments_attachment_id ON email_message_attachments (workspace_id, attachment_id) WHERE attachment_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (attachments)
CREATE INDEX ix_email_suppressions_integration_id ON email_suppressions (workspace_id, integration_id) WHERE integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_email_suppressions_source_message_id ON email_suppressions (workspace_id, source_message_id) WHERE source_message_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (email_messages)
CREATE INDEX ix_email_templates_team_id ON email_templates (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_intake_sources_integration_id ON intake_sources (workspace_id, integration_id) WHERE integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_intake_sources_issue_type_id ON intake_sources (workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_types)
CREATE INDEX ix_intake_sources_template_id ON intake_sources (workspace_id, template_id) WHERE template_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_templates)
CREATE INDEX ix_issue_email_participants_added_from_message_id ON issue_email_participants (workspace_id, added_from_message_id) WHERE added_from_message_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (email_messages)
CREATE INDEX ix_issue_email_participants_contact_id ON issue_email_participants (workspace_id, contact_id) WHERE contact_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customer_contacts)
CREATE INDEX ix_issue_sla_pauses_issue_id ON issue_sla_pauses (workspace_id, issue_id); -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_issue_sla_pauses_status_id ON issue_sla_pauses (workspace_id, status_id) WHERE status_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_issue_sla_policy_id ON issue_sla (workspace_id, policy_id); -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_macros_team_id ON macros (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_sla_applicability_rules_policy_id ON sla_applicability_rules (workspace_id, policy_id); -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_sla_calendar_assignments_calendar_id ON sla_calendar_assignments (workspace_id, calendar_id); -- FK support: parent delete check and the children list of the parent (calendars)
CREATE INDEX ix_sla_policies_current_version_id ON sla_policies (workspace_id, current_version_id) WHERE current_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (sla_policy_versions)
CREATE INDEX ix_sla_policy_versions_policy_id ON sla_policy_versions (workspace_id, policy_id); -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_sla_targets_issue_type_id ON sla_targets (workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_types)
