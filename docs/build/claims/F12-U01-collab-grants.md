# Claim F12-U01-collab-grants

- Unit: F12-U01 follow-up (owner decisions B61-COLLAB1 and B61-COLLAB2; not a work-unit row)
- Lane: D
- Session: Alan
- Date: 2026-12-15
- Branch: lane-D/F12-U01-collab-grants
- Status: merged (api #217, Dec 17 2026, merge `6c50fbc4`)
- Scope: new expand migration in the `collab` module: column grant `INSERT (jti, expires_at), SELECT (jti, expires_at)` on `collab_tickets_used` to `draqen_app`; SECURITY DEFINER `doc.purge_expired_collab_tickets()` with EXECUTE for `draqen_system`; adapt the tests and registries of api #196 (the tenantless exemption).
