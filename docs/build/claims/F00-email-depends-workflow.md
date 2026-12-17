# Claim F00-email-depends-workflow

- Unit: add `workflow` to the `email` module's `depends` in `db/migrations/modules.yaml` (uncounted follow-up of api #207, not a unit row)
- Lane: D (module owner of `email` is F16, lane E: Denis reviews)
- Session: Alan
- Date: 2026-12-15
- Branch: lane-D/email-depends-workflow
- Status: merged (api #221, Dec 17 2026, merge `67263584`)
- Counted: no (uncounted)
- Decision: board item 42, D15-15, B76-EMAILDEP1 (owner: Option A)
- Acceptance: `email` depends on `workflow` (the FK file of api #207 references `statuses`); migrationlint and the module order checks pass; tag Denis for review
