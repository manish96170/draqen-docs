# TODO, Lane C: workflow, views, triage, cycles

Scope: F06 workflow, fields, gates (44), F07 filters, search, views (47), F08 list, board layouts (59.5), F09 triage, my issues, home (35), F11 cycles, releases, jobs (33.5).
Remaining: ~219 session-days (Dec 9 2026 snapshot). Migration hours 08 to 11.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Open
- **Sync 7:** F06 and F08 contract follow-ups: decide issue-type ownership between `issues.yaml` and `workflow.yaml` (DELETE versus POST archive, `allowed_parent_ids`); decide `batchUpdateIssues` and `undoIssueChange` ownership between `issues.yaml` and `issue-views.yaml`; replace the `IssueViewFilter` placeholder with the F07 `FilterAst`; conditional-permission convention for `patchWorkflowDraft`, `createField`, `issue.transition`, `field.<key>.edit`, `me.prefs.edit`; gate payload (M04); F06-01 must not grant DELETE on `statuses` and replaces `issues_status_guard` (api #153).
(none yet)
