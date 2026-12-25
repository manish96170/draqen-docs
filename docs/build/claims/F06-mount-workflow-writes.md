# Claim F06-mount-workflow-writes
- Unit: F06:F06-mount-workflow-writes (uncounted follow-up, not in work-units.csv: mount the designed workflow write operations with real Idempotency-Key replay)
- Lane: C
- Session: manish96170, Simon
- Date: 2026-12-25
- Branch: lane-C/F06-mount-workflow-writes
- Status: claimed

## Scope
After api PR #260 (bootstrap.IdempotencyModule and bootstrap.ConfigDomainModule) and the fields mounts (api #265, #273), lane C implements both interfaces on the workflow module and mounts archiveWorkflow, restoreWorkflow (F06-06), patchWorkflowDraft, validateWorkflowDraft, publishWorkflowDraft, discardWorkflowDraft, restoreWorkflowVersion (F06-04/05/06) with Idempotency-Key replay and the `workflow` config domain, plus the workflow.transition_mode settings registry wiring needed by the publish Domain. The SLA applier stays publish.UnavailableSLA (F06-16 adapter api #283 is merged, lane E port pending), so a publish that changes a pause flag fails closed. createWorkflow and the listWorkflows and listWorkflowVersions cursor routes are mounted only if their prerequisites exist at boot, otherwise they stay designed. Files: internal/workflow/http, internal/workflow/publish/service_domain.go, contract/workflow*.yaml, minimal conformance test change.

## Note (PARTIAL, api #285 merged)
Status stays `claimed`. LifecycleModule implements bootstrap.IdempotencyModule and ConfigDomainModule. Mounted (workflow-lifecycle.yaml): archiveWorkflow, restoreWorkflow, patchWorkflowDraft, publishWorkflowDraft, restoreWorkflowVersion (stored-body replay; restoreWorkflowVersion gained Idempotency-Key and x-idempotent), validateWorkflowDraft (x-idempotent false), discardWorkflowDraft (DELETE, no replay). The `workflow` config domain is built from publish.PgStore, engine.SettingsMode over app.Settings, gates.Launch, app.Entitlements, SLA = publish.UnavailableSLA, Recompute = publish.UnavailableRecompute. A publish that changes an SLA pause flag or a status category fails closed with 503 service_unavailable and rolls back everything (no 500).
- Still designed: createWorkflow (no service: seeds, clone, workflows.max), listWorkflows and listWorkflowVersions (handlers not built; cursor ring nil until CURSOR_KEY_REF).
- Remaining dependencies: lane E F15 SLA port and wiring slaadapter.New (api #283); issues module worker handler for issues.recompute_status_category, then swap UnavailableRecompute for publish.JobRecompute; CURSOR_KEY_REF deployment; lane A decision on 402 versus 403 for the entitlement status (X5).
