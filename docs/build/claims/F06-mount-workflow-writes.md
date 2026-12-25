# Claim F06-mount-workflow-writes
- Unit: F06:F06-mount-workflow-writes (uncounted follow-up, not in work-units.csv: mount the designed workflow write operations with real Idempotency-Key replay)
- Lane: C
- Session: manish96170, Simon
- Date: 2026-12-25
- Branch: lane-C/F06-mount-workflow-writes
- Status: claimed

## Scope
After api PR #260 (bootstrap.IdempotencyModule and bootstrap.ConfigDomainModule) and the fields mounts (api #265, #273), lane C implements both interfaces on the workflow module and mounts archiveWorkflow, restoreWorkflow (F06-06), patchWorkflowDraft, validateWorkflowDraft, publishWorkflowDraft, discardWorkflowDraft, restoreWorkflowVersion (F06-04/05/06) with Idempotency-Key replay and the `workflow` config domain, plus the workflow.transition_mode settings registry wiring needed by the publish Domain. The SLA applier stays publish.UnavailableSLA (F06-16 adapter api #283 is merged, lane E port pending), so a publish that changes a pause flag fails closed. createWorkflow and the listWorkflows and listWorkflowVersions cursor routes are mounted only if their prerequisites exist at boot, otherwise they stay designed. Files: internal/workflow/http, internal/workflow/publish/service_domain.go, contract/workflow*.yaml, minimal conformance test change.
