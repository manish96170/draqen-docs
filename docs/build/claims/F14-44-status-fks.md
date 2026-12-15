# Claim F14-44-status-fks

- Unit: F14-44-status-fks (follow-up of the base migrations, not a work-unit row)
- Lane: D
- Session: Alan
- Date: 2026-12-13
- Branch: lane-D/F14-44-status-fks
- Status: merged (api #207, Dec 13 2026; one file in the email module of lane E, Denis tagged on the PR)
- Scope: FKs to statuses for sla_pause_rules.status_id, issue_sla_pauses.status_id, intake_sources.initial_status_id (F06-01 merged, api #179). NOT built: projects.status_id (project_statuses table is U-F10-47, unbuilt), customers.import_job_id (import_jobs is F00-U106, unmerged).
