# Claim F25-instance-role

- Unit: F25-instance-role (uncounted follow-up of F25:U01, api #214): add the console database role `draqen_instance` to `deploy/sql/draqen_roles.sql` and the role graph, then grant it SELECT on `instance_health_state` (F25 3.1, 06 17.3: the console role cannot read tenant tables). Taken by Britani on Michael's say-so (Dec 15 2026).
- Lane: A
- Session: Britani
- Date: 2026-12-15
- Branch: lane-A/F25-instance-role
- Status: merged
- Note: starts after api #214 merges (the grant needs the `instance_health_state` table). Touches deploy/sql/draqen_roles.sql, internal/platform/migrate/roles*.go (LoginRoles), the CDK LOGIN_ROLES list, ops.role_report, role-graph tests and the role bootstrap runbook. Role passwords and the bootstrap order stay owner items (F27-I02).
- PR: api #231 (merge `8d5265fe`)
