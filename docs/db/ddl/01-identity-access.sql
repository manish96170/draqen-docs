-- Generated from the DB fix pass of 01-identity-access.md (moved out of the design doc, round 3 DEC-5).
-- One statement per line; trailing "-- comment" is read by db/extract.py. Applied by db/ddl-check/check.py on an empty PG16.
ALTER TABLE access_review_items ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE view_as_sessions ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE access_requests ADD CONSTRAINT fk_access_requests_decided_by_id FOREIGN KEY (decided_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE access_requests ADD CONSTRAINT fk_access_requests_requester_user_id FOREIGN KEY (workspace_id, requester_user_id) REFERENCES workspace_members (workspace_id, user_id); -- user reference to the member row (04 composite-FK convention)
ALTER TABLE access_review_items ADD CONSTRAINT fk_access_review_items_decided_by_id FOREIGN KEY (decided_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE access_review_items ADD CONSTRAINT fk_access_review_items_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE access_reviews ADD CONSTRAINT fk_access_reviews_reviewer_user_id FOREIGN KEY (reviewer_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE api_keys ADD CONSTRAINT fk_api_keys_created_by_id FOREIGN KEY (created_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE api_keys ADD CONSTRAINT fk_api_keys_revoked_by_id FOREIGN KEY (revoked_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE app_users ADD CONSTRAINT fk_app_users_created_by_id FOREIGN KEY (created_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE auth_challenges ADD CONSTRAINT fk_auth_challenges_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE domain_join_rules ADD CONSTRAINT fk_domain_join_rules_created_by_id FOREIGN KEY (created_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE domain_join_rules ADD CONSTRAINT fk_domain_join_rules_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE domain_join_rules ADD CONSTRAINT fk_domain_join_rules_verified_by_id FOREIGN KEY (verified_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE elevations ADD CONSTRAINT fk_elevations_approved_by_id FOREIGN KEY (approved_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE elevations ADD CONSTRAINT fk_elevations_user_id FOREIGN KEY (workspace_id, user_id) REFERENCES workspace_members (workspace_id, user_id); -- user reference to the member row (04 composite-FK convention)
ALTER TABLE groups ADD CONSTRAINT fk_groups_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE instance_admins ADD CONSTRAINT fk_instance_admins_granted_by_id FOREIGN KEY (granted_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE invitations ADD CONSTRAINT fk_invitations_accepted_by_id FOREIGN KEY (accepted_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE invitations ADD CONSTRAINT fk_invitations_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE invitations ADD CONSTRAINT fk_invitations_invited_by_id FOREIGN KEY (invited_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE invitations ADD CONSTRAINT fk_invitations_organization_id FOREIGN KEY (organization_id) REFERENCES organizations (id); -- FK
ALTER TABLE issue_shares ADD CONSTRAINT fk_issue_shares_revoked_by_id FOREIGN KEY (revoked_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE oauth_apps ADD CONSTRAINT fk_oauth_apps_approved_by_id FOREIGN KEY (approved_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE oauth_apps ADD CONSTRAINT fk_oauth_apps_created_by_id FOREIGN KEY (created_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE oauth_grants ADD CONSTRAINT fk_oauth_grants_acting_user_id FOREIGN KEY (acting_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE oauth_grants ADD CONSTRAINT fk_oauth_grants_grantor_user_id FOREIGN KEY (grantor_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE oauth_grants ADD CONSTRAINT fk_oauth_grants_oauth_app_id FOREIGN KEY (workspace_id, oauth_app_id) REFERENCES oauth_apps (workspace_id, id); -- composite tenant FK
ALTER TABLE role_assignments ADD CONSTRAINT fk_role_assignments_granted_by_id FOREIGN KEY (granted_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE role_assignments ADD CONSTRAINT fk_role_assignments_revoked_by_id FOREIGN KEY (revoked_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE role_permissions ADD CONSTRAINT fk_role_permissions_created_by_id FOREIGN KEY (created_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE saml_certificates ADD CONSTRAINT fk_saml_certificates_created_by_id FOREIGN KEY (created_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE team_key_aliases ADD CONSTRAINT fk_team_key_aliases_retired_by_id FOREIGN KEY (retired_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE team_members ADD CONSTRAINT fk_team_members_added_by_id FOREIGN KEY (added_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE teams ADD CONSTRAINT fk_teams_created_by_id FOREIGN KEY (created_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE teams ADD CONSTRAINT fk_teams_default_workflow_id FOREIGN KEY (workspace_id, default_workflow_id) REFERENCES workflows (workspace_id, id); -- composite tenant FK
ALTER TABLE teams ADD CONSTRAINT fk_teams_organization_id FOREIGN KEY (organization_id) REFERENCES organizations (id); -- FK
ALTER TABLE user_sessions ADD CONSTRAINT fk_user_sessions_revoked_by_id FOREIGN KEY (revoked_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE view_as_sessions ADD CONSTRAINT fk_view_as_sessions_target_customer_id FOREIGN KEY (workspace_id, target_customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE view_as_sessions ADD CONSTRAINT fk_view_as_sessions_target_role_id FOREIGN KEY (workspace_id, target_role_id) REFERENCES roles (workspace_id, id); -- composite tenant FK
ALTER TABLE view_as_sessions ADD CONSTRAINT fk_view_as_sessions_target_user_id FOREIGN KEY (target_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE workspace_members ADD CONSTRAINT fk_workspace_members_invited_by_id FOREIGN KEY (invited_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE workspace_members ADD CONSTRAINT fk_workspace_members_removed_by_id FOREIGN KEY (removed_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE workspace_members ADD CONSTRAINT fk_workspace_members_suspended_by_id FOREIGN KEY (suspended_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
CREATE INDEX ix_access_requests_granted_assignment_id ON access_requests (workspace_id, granted_assignment_id) WHERE granted_assignment_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (role_assignments)
CREATE INDEX ix_access_review_items_role_id ON access_review_items (workspace_id, role_id) WHERE role_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (roles)
CREATE INDEX ix_auth_challenges_realm_id ON auth_challenges (workspace_id, realm_id) WHERE realm_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (auth_realms)
CREATE INDEX ix_domain_join_rules_role_id ON domain_join_rules (workspace_id, role_id); -- FK support: parent delete check and the children list of the parent (roles)
CREATE INDEX ix_elevations_role_id ON elevations (workspace_id, role_id); -- FK support: parent delete check and the children list of the parent (roles)
CREATE INDEX ix_groups_customer_id ON groups (workspace_id, customer_id) WHERE customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_invitations_customer_id ON invitations (workspace_id, customer_id) WHERE customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_invitations_realm_id ON invitations (workspace_id, realm_id) WHERE realm_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (auth_realms)
CREATE INDEX ix_invitations_role_id ON invitations (workspace_id, role_id); -- FK support: parent delete check and the children list of the parent (roles)
CREATE INDEX ix_issue_shares_customer_id ON issue_shares (workspace_id, customer_id) WHERE customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_issue_shares_user_id ON issue_shares (workspace_id, user_id) WHERE user_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workspace_members)
CREATE INDEX ix_oauth_auth_codes_oauth_app_id ON oauth_auth_codes (workspace_id, oauth_app_id); -- FK support: parent delete check and the children list of the parent (oauth_apps)
CREATE INDEX ix_oauth_tokens_rotated_to_id ON oauth_tokens (workspace_id, rotated_to_id) WHERE rotated_to_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (oauth_tokens)
CREATE INDEX ix_organization_grants_scope_id ON organization_grants (workspace_id, scope_id); -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_teams_default_workflow_id ON teams (workspace_id, default_workflow_id) WHERE default_workflow_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workflows)
CREATE INDEX ix_teams_parent_team_id ON teams (workspace_id, parent_team_id) WHERE parent_team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_user_sessions_realm_id ON user_sessions (workspace_id, realm_id) WHERE realm_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (auth_realms)
CREATE INDEX ix_view_as_sessions_target_customer_id ON view_as_sessions (workspace_id, target_customer_id) WHERE target_customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_view_as_sessions_target_role_id ON view_as_sessions (workspace_id, target_role_id) WHERE target_role_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (roles)
CREATE INDEX ix_workspace_members_customer_id ON workspace_members (workspace_id, customer_id) WHERE customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_workspace_members_organization_id ON workspace_members (workspace_id, organization_id) WHERE organization_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workspace_organizations)
CREATE INDEX ix_workspace_members_role_id ON workspace_members (workspace_id, role_id); -- FK support: parent delete check and the children list of the parent (roles)
