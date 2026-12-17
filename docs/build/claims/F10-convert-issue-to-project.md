# Claim F10-convert-issue-to-project

- Unit: `convertIssueToProject` contract move (uncounted follow-up of F10-U-F10-02, not a unit row): add `POST /v1/issues/{ref}/convert-to-project` and its response type to `issues.yaml`
- Lane: D
- Session: Alan
- Date: 2026-12-15
- Branch: lane-D/F10-convert-issue-to-project
- Status: merged (api #219, Dec 17 2026, merge `2627ed14`; main went red on an unquoted comma in the new operation, fixed by api #220, merge `240f0ee4`)
- Counted: no (uncounted)
- Decision: board item 36, D15-8, B69-CONVERT1 (owner: Option B)
- Depends on: draqen-api#204 merged (the operation is removed from `projects.yaml` there)
- Acceptance: operation `convertIssueToProject` in `issues.yaml` with atoms `all` of `issue.convert`, `project.create`, `issue.archive`, `issue.read`, `x-slice: after`, entitlement `core`; 201 returns a new response type `{project, moved_issue_ids[], closed_issue, change_group_id}`; contract checks green; lane B (Chanel) informed through the lane B TODO
