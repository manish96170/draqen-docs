# Mock-to-real tracker (generated)

Do not edit by hand: regenerate with `gen.py` (below). Mock `87c829c7`, api `229a6bd8`, ui `012db3da` (origin/main of each when generated).

One row per mock page (116, from `src/pages/inventory.js`) and per mock ui-kit component (153, from `COMPONENTS.md`). It replaces the one-time `GAP-LIST.md` (kept for the Dec 24 findings it records).

## How to update after each merged UI PR
1. Edit `docs/tools/ui-tracker/overrides.json`: under `pages.<page-id>` or `components.<Name>` set `status` (`in progress` or `done`), `pr` (e.g. `ui#40`), optional `note`, `data` (`real API` once it reads the API) and `next`. PRs that match no row (platform and sync work) go in `merged_ui_prs`.
2. After each merged api PR that mounts operations, nothing to edit: the operation states come from the api contract and route table. A new mock page needs one line in `page-ops.json`.
3. Run `git fetch` in the mock-ui, api and ui checkouts, then `python3 docs/tools/ui-tracker/gen.py --mock-ui <path> --api <path> --ui <path>` and commit the regenerated file.

## Legend
- Operation states: mounted = in the api route table (`internal/gen/routes_gen.go`, served by the server); merged, not mounted = in a contract file without the `designed` marker but not in the route table; only designed = contract file is marked `x-draqen-stability: designed` (no handler yet). The api route table has 50 mounted operations.
- Real UI status comes from the draqen-ui main branch. A page whose operations are mounted reads "build now (generated client)": no hand-written clients; use the RTK Query client generated per API tag under `src/platform/api/generated` (gen:api, pinned contract version, drift check; ui#57).

## Merged UI PRs not tied to a row
- ui#37 F26-U11 sync engine host (worker, RPC, crash restart)
- ui#38 F26-U12 adapter registry and core adapters
- ui#39 F26-U21 slice 1: resolveSidebar and sidebar customise (shell, no mock page row)
- ui#40 UIKIT-primitives group 1 (rows below)
- ui#41 UIKIT-forms group 2
- ui#42 UIKIT-overlays group 3
- ui#43 UIKIT-lists group 4
- ui#44 UIKIT-feedback group 5
- ui#45 UIKIT-glyphs group 6
- ui#46 UIKIT-pickers group 7
- ui#47 F26-U21 slice 2: history store, clock popover, CustomerLayout (shell, no mock page row); bindRoot fix (writes lang/dir only on locale change)
- ui#48 UIKIT-rows group 8
- ui#49 F26-U22 slice 1: prefs client, mock adapter, Preferences page and Appearance section (shell, no mock page row)
- ui#50 F26-U23 responsive: breakpoints, phone bottom tabs, drawer, tablet rail (shell, no mock page row)
- ui#51 BOOT-split: lazy HTTP and history, CSS dedup (boot 31.59 -> 28.95 kB; headroom 3.05 kB)
- ui#52 F26-U22 slice 2: Accessibility, Behaviour, Translation, Layout preference sections; Preferences chunks 29.24 kB (limit 30 kB)
- ui#53 F26-U22 slice 3: Shortcuts rebinding UI and live keymap overrides; Preferences chunks 36.99 kB (limit 37.3 kB)
- ui#54 F26-U22 slice 4: settings shell (core) and reduced customer Preferences; one /settings destination
- ui#55 F26-U22 slice 5: settings nav grouping from the feature registry, permission filter (fail closed), locked entries, focus restore
- ui#56 UIKIT-settings group 9: SourceBadge, SettingRow, PrefRow, SectionCard, EntitlementLock, PermissionGate
- ui#57 gen:api, pinned contract version, check:api, generated RTK Query client (shell, no mock page row)
- ui#58 F11 Cycles page
- ui#59 F06 admin fields page
- ui#60 F06 admin workflows and statuses pages
- ui#61 F11 releases page
- ui#62 TOUR-core (platform unit, no mock page row)
- ui#63 F14 CRM accounts page

## Totals
Rows by real UI status: done: 63, not started: 206. Pages by next step: build now: 18, wait for: 98. Components: 153, all build now unless overridden.

| Mock name + location | Real UI status | Contract operations needed | Data today | Next step |
|---|---|---|---|---|
| page `/inbox` (Inbox), `src/pages/inbox/` | not started | none in contract: notifications-realtime contract is a placeholder (F17) | mock | wait for API: notifications-realtime contract is a placeholder (F17) |
| page `/my-time` (My time), `src/pages/my-time/` | not started | none in contract: page not mapped in page-ops.json | mock | wait for API: page not mapped in page-ops.json |
| page `/drafts` (Drafts), `src/pages/drafts/` | not started | only designed (3): `deleteDraft`, `listDrafts`, `putDraft` | mock | wait for API: issues.yaml |
| page `/my-issues` (My issues), `src/pages/my-issues/` | not started | only designed (5): `getMyIssueCounts`, `getMyIssueState`, `listMyIssues`, `putMyIssueTabState`, `resetMyIssueTabState` | mock | wait for API: triage-home.yaml |
| page `/team/:team/issues` (Team issues), `src/pages/team-issues/` | not started | mounted (4): `deleteViewMeDisplay`, `getFilterRegistry`, `getViewMeDisplay`, `putViewMeDisplay`<br>only designed (8): `countIssueViews`, `getIssueFilterSchema`, `getTeamIssueTabs`, `queryIssueView`, `queryIssueViewGroupPage`, `queryIssueViewInsights`, +2 more | mock | build now (generated client); the rest waits for the API (issue-views.yaml, issues.yaml) |
| page `/issues/:ids` (Issues by identifier), `src/pages/issue-id-list/` | not started | none in contract: page not mapped in page-ops.json | mock | wait for API: page not mapped in page-ops.json |
| page `/issue/:key` (Issue detail), `src/pages/issue-detail/` | not started | only designed (48): `addIssueSubscribers`, `addReaction`, `claimIssue`, `completeFile`, `convertChecklistItem`, `createAttachment`, +42 more | mock | wait for API: issue-detail.yaml, issues.yaml |
| page `/reviews` (Reviews), `src/pages/reviews/` | not started | only designed (39): `authorizeReviewAccount`, `createReviewThread`, `deleteReviewComment`, `editReviewComment`, `generateReviewGuide`, `getEffectiveReviewMode`, +33 more | mock | wait for API: reviews.yaml |
| page `/review/:id` (Review (PR / MR)), `src/pages/review-detail/` | not started | only designed (39): `authorizeReviewAccount`, `createReviewThread`, `deleteReviewComment`, `editReviewComment`, `generateReviewGuide`, `getEffectiveReviewMode`, +33 more | mock | wait for API: reviews.yaml |
| page `/home` (Home), `src/pages/home/` | not started | only designed (17): `addFavorite`, `createFavoriteFolder`, `deleteAdminHomeLayout`, `getAdminHomeLayout`, `getHome`, `getHomeData`, +11 more | mock | wait for API: triage-home.yaml |
| page `/triage` (Triage), `src/pages/triage/` | not started | only designed (10): `getTriageConfig`, `getTriageCount`, `listTriageQueue`, `triageAccept`, `triageBatch`, `triageDecline`, +4 more | mock | wait for API: triage-home.yaml |
| page `/search` (Search results), `src/pages/search/` | not started | mounted (3): `getFilterRegistry`, `parseQuery`, `validateFilter`<br>only designed (7): `clearRecentSearches`, `commandMenuSearch`, `listRecentSearches`, `recordRecentSearch`, `reindexSearch`, `search`, +1 more | mock | build now (generated client); the rest waits for the API (views-search.yaml) |
| page `/views` (Views), `src/pages/views/` | not started | only designed (33): `clearRecentSearches`, `commandMenuSearch`, `createView`, `createViewShareLink`, `deleteView`, `duplicateView`, +27 more | mock | wait for API: views-search.yaml |
| page `/view/:id` (View editor), `src/pages/view-detail/` | not started | mounted (3): `deleteViewMeDisplay`, `getViewMeDisplay`, `putViewMeDisplay`<br>only designed (33): `clearRecentSearches`, `commandMenuSearch`, `createView`, `createViewShareLink`, `deleteView`, `duplicateView`, +27 more | mock | build now (generated client); the rest waits for the API (views-search.yaml) |
| page `/projects` (Projects), `src/pages/projects/` | not started | only designed (9): `createProject`, `createProjectLabel`, `deleteProject`, `deleteProjectLabel`, `getProject`, `listProjectLabels`, +3 more | mock | wait for API: projects.yaml |
| page `/team/:team/projects` (Team projects), `src/pages/team-projects/` | not started | only designed (6): `createProject`, `createProjectLabel`, `deleteProjectLabel`, `listProjectLabels`, `listProjects`, `updateProjectLabel` | mock | wait for API: projects.yaml |
| page `/project/:id` (Project detail), `src/pages/project-detail/` | not started | only designed (44): `addProjectDependency`, `addProjectMember`, `addProjectResource`, `archiveProject`, `createMilestone`, `createProject`, +38 more | mock | wait for API: projects.yaml |
| page `/team/:team/cycles` (Cycles), `src/pages/cycles/` | done (ui#58) F11 Cycles page against the generated client; 6 cycle operations are not mounted yet. | mounted (8): `createCycle`, `deleteCycle`, `getCycle`, `getCycleCapacity`, `listCycles`, `previewCycleCompletion`, +2 more<br>only designed (6): `completeCycle`, `getCycleReview`, `getCycleSnapshots`, `getTeamCycleStats`, `patchCycleReview`, `undoCycleCompletion` | mock | build now (generated client); the rest waits for the API (planning-cycles-releases.yaml) |
| page `/roadmap` (Roadmap), `src/pages/roadmap/` | not started | only designed (5): `createRoadmapShare`, `exportRoadmap`, `getRoadmap`, `listRoadmapShares`, `revokeRoadmapShare` | mock | wait for API: projects.yaml |
| page `/releases` (Releases), `src/pages/releases/` | done (ui#61) F11 releases page; createRelease, getRelease, generateReleaseNotes, announceReleaseNotes, getPipelineUsage, moveUnresolvedIssues are not mounted and stay disabled. The /admin/labels versions part is not done. | mounted (6): `createVersion`, `deleteVersion`, `getPlanningVersion`, `listVersionIssues`, `listVersions`, `updateVersion`<br>only designed (13): `announceReleaseNotes`, `createRelease`, `deleteRelease`, `generateReleaseNotes`, `getPipelineUsage`, `getRelease`, +7 more | mock | build now (generated client); the rest waits for the API (planning-cycles-releases.yaml) |
| page `/customers` (Customers), `src/pages/customers/` | done (ui#63) F14 CRM accounts page built against the contract; the API router does not mount the CRM routes yet, so it works only against the mock until lane A mounts it. Many operations disabled; saved views, health and visibility tabs not built. | only designed (8): `archiveTier`, `createCustomer`, `createTier`, `groupCustomers`, `listCustomers`, `listTiers`, +2 more | mock | wait for API: customers.yaml |
| page `/customer/:id` (Customer detail), `src/pages/customer-detail/` | not started | only designed (35): `addDomain`, `archiveCustomer`, `createContact`, `createNote`, `deleteCustomer`, `deleteNote`, +29 more | mock | wait for API: customers.yaml, identity.yaml |
| page `/support/queue` (Support queue), `src/pages/support-queue/` | not started | none in contract: support-desk contract is a placeholder (F16) | mock | wait for API: support-desk contract is a placeholder (F16) |
| page `/support/ticket/:id` (Support agent workspace), `src/pages/support-workspace/` | not started | none in contract: support-desk contract is a placeholder (F16) | mock | wait for API: support-desk contract is a placeholder (F16) |
| page `/dashboards` (Dashboards), `src/pages/dashboards/` | not started | none in contract: dashboards contract is a placeholder (F23) | mock | wait for API: dashboards contract is a placeholder (F23) |
| page `/dashboard/:id` (Dashboard), `src/pages/dashboard-detail/` | not started | none in contract: dashboards contract is a placeholder (F23) | mock | wait for API: dashboards contract is a placeholder (F23) |
| page `/reports` (Reports), `src/pages/inventory.js` (alias of `/dashboards`) | not started | none in contract: dashboards contract is a placeholder (F23); mock aliases to /dashboards | mock | wait for API: dashboards contract is a placeholder (F23); mock aliases to /dashboards |
| page `/admin/workspace` (Workspace), `src/pages/inventory.js` (alias of `/admin/general`) | not started | none in contract: no workspace settings contract (config placeholder, F03); mock aliases to admin-workspace-general | mock | wait for API: no workspace settings contract (config placeholder, F03); mock aliases to admin-workspace-general |
| page `/admin/terminology` (Terminology), `src/pages/inventory.js` (alias of `/admin/general`) | not started | none in contract: no workspace settings contract (config placeholder, F03) | mock | wait for API: no workspace settings contract (config placeholder, F03) |
| page `/admin/blueprints` (Blueprints), `src/pages/admin-blueprints/` | not started | none in contract: no blueprints contract operations | mock | wait for API: no blueprints contract operations |
| page `/admin/branding` (Branding), `src/pages/admin-branding/` | not started | none in contract: no branding contract operations | mock | wait for API: no branding contract operations |
| page `/admin/regional` (Regional), `src/pages/inventory.js` (alias of `/admin/general`) | not started | none in contract: no workspace settings contract (config placeholder, F03) | mock | wait for API: no workspace settings contract (config placeholder, F03) |
| page `/admin/team/:team` (Team settings), `src/pages/inventory.js` (alias of `/admin/teams?team=:team`) | not started | none in contract: no teams contract operations (only team-scoped sub-resources) | mock | wait for API: no teams contract operations (only team-scoped sub-resources) |
| page `/admin/fields` (Fields), `src/pages/admin-fields/` | done (ui#59) F06 admin fields page (catalogue, create, edit, archive, usage, matrix read); 13 operations (convert, backfill, change jobs) are not mounted yet. | mounted (15): `archiveField`, `createField`, `discardFieldConfigDraft`, `getField`, `getFieldConfigMatrix`, `getFieldUsage`, +9 more<br>only designed (13): `backfillField`, `cancelFieldChangeJob`, `convertField`, `convertFieldPreview`, `getCreateConfig`, `getFieldChangeJob`, +7 more | mock | build now (generated client); the rest waits for the API (fields.yaml) |
| page `/admin/labels` (Labels, components, releases), `src/pages/admin-labels-components-versions/` | not started | mounted (6): `createVersion`, `deleteVersion`, `getPlanningVersion`, `listVersionIssues`, `listVersions`, `updateVersion`<br>only designed (9): `createComponent`, `createLabel`, `deleteComponent`, `deleteLabel`, `listComponents`, `listLabels`, +3 more | mock | build now (generated client); the rest waits for the API (issues.yaml, planning-cycles-releases.yaml) |
| page `/admin/general` (Workspace), `src/pages/admin-workspace-general/` | not started | none in contract: no workspace settings contract (config placeholder, F03) | mock | wait for API: no workspace settings contract (config placeholder, F03) |
| page `/admin/teams` (Teams), `src/pages/admin-teams/` | not started | none in contract: no teams contract operations | mock | wait for API: no teams contract operations |
| page `/admin/reviews` (Repositories and code access), `src/pages/admin-repos/` | not started | only designed (14): `getEffectiveReviewMode`, `getRepoReviewSettings`, `linkRepo`, `listGitStatusMappings`, `listRepoLabels`, `listRepoLinks`, +8 more | mock | wait for API: integrations.yaml, reviews.yaml |
| page `/admin/members` (Members), `src/pages/admin-members/` | not started | only designed (24): `acceptInvitation`, `approveMember`, `assignToOrganization`, `bulkInvite`, `createInvitations`, `createOrganization`, +18 more | mock | wait for API: identity.yaml |
| page `/admin/roles` (Permissions), `src/pages/admin-roles/` | not started | only designed (25): `cloneRole`, `createRole`, `createRoleAssignment`, `deleteRole`, `diffRolesDraft`, `discardRolesDraft`, +19 more | mock | wait for API: identity.yaml |
| page `/admin/groups` (Groups), `src/pages/admin-groups/` | not started | only designed (8): `addGroupMembers`, `archiveGroup`, `createGroup`, `getGroup`, `listGroupMembers`, `listGroups`, +2 more | mock | wait for API: identity.yaml |
| page `/admin/auth` (Auth realms), `src/pages/admin-auth/` | not started | none in contract: auth contract is a placeholder (F01) | mock | wait for API: auth contract is a placeholder (F01) |
| page `/admin/customers` (Customer requests (settings)), `src/pages/admin-customers/` | not started | only designed (13): `archiveTier`, `createTier`, `getCustomerImportTemplate`, `getDisplaySettings`, `getFxRates`, `getHealthConfig`, +7 more | mock | wait for API: customers.yaml |
| page `/admin/access-tools` (Access tools), `src/pages/admin-access-tools/` | not started | only designed (23): `approveAccessRequest`, `approveElevation`, `cancelAccessRequest`, `createAccessRequest`, `decideAccessReviewItem`, `denyAccessRequest`, +17 more | mock | wait for API: identity.yaml |
| page `/admin/security-levels` (Issue security levels), `src/pages/admin-security-levels/` | not started | none in contract: F22 contract is a placeholder | mock | wait for API: F22 contract is a placeholder |
| page `/admin/security` (Workspace security), `src/pages/admin-security-policy/` | not started | none in contract: F22 contract is a placeholder | mock | wait for API: F22 contract is a placeholder |
| page `/admin/issue-types` (Issue types), `src/pages/admin-issue-types/` | not started | only designed (8): `archiveIssueType`, `createIssueType`, `getTeamIssueTypes`, `listIssueTypes`, `putTeamIssueTypes`, `restoreIssueType`, +2 more | mock | wait for API: issues.yaml, workflow.yaml |
| page `/admin/workflows` (Workflows), `src/pages/admin-workflows/` | done (ui#60) F06 workflows page; listWorkflows (no picker, opened by id), createWorkflow, versions and status deletion plans are not mounted and stay disabled. | mounted (12): `archiveWorkflow`, `discardWorkflowDraft`, `getStatusVisibility`, `getWorkflow`, `listGateTypes`, `patchWorkflowDraft`, +6 more<br>only designed (8): `cancelStatusDeletionPlan`, `createStatusDeletionPlan`, `createWorkflow`, `executeStatusDeletionPlan`, `getAllowedTransitions`, `getStatusDeletionPlan`, +2 more | mock | build now (generated client); the rest waits for the API (workflow.yaml) |
| page `/admin/statuses` (Statuses), `src/pages/inventory.js` (alias of `/admin/workflows?tab=statuses`) | done (ui#60) Statuses tab of the workflows page (F06). | mounted (2): `getStatusVisibility`, `putStatusVisibility`<br>only designed (4): `cancelStatusDeletionPlan`, `createStatusDeletionPlan`, `executeStatusDeletionPlan`, `getStatusDeletionPlan` | mock | build now (generated client); the rest waits for the API (workflow.yaml) |
| page `/admin/rules` (Rules and gates), `src/pages/admin-rules/` | not started | mounted (1): `ruleRegistry`<br>only designed (5): `deleteIncomingEndpoint`, `getIncomingEndpoint`, `listIncomingReceipts`, `putIncomingEndpoint`, `rotateIncomingSecret` | mock | build now (generated client); the rest waits for the API (webhooks-apikeys-oauth.yaml) |
| page `/admin/webhooks` (Webhooks), `src/pages/admin-webhooks/` | not started | only designed (14): `createWebhook`, `deleteWebhook`, `disableWebhook`, `enableWebhook`, `getDelivery`, `getWebhook`, +8 more | mock | wait for API: webhooks-apikeys-oauth.yaml |
| page `/admin/integrations` (Integrations), `src/pages/admin-integrations/` | not started | only designed (25): `chatActionPreview`, `connectIntegration`, `createChannelRoute`, `deleteChannelRoute`, `disconnectIntegration`, `getChannelRoute`, +19 more | mock | wait for API: integrations.yaml |
| page `/admin/api-keys` (API keys), `src/pages/admin-api-keys/` | not started | only designed (6): `createApiKey`, `getApiKey`, `listApiKeys`, `revokeApiKey`, `rotateApiKey`, `updateApiKey` | mock | wait for API: webhooks-apikeys-oauth.yaml |
| page `/admin/oauth-apps` (Applications), `src/pages/admin-oauth-apps/` | not started | only designed (11): `approveOauthApp`, `createOauthApp`, `deleteOauthApp`, `getOauthApp`, `listOauthApps`, `listOauthGrants`, +5 more | mock | wait for API: webhooks-apikeys-oauth.yaml |
| page `/admin/mcp` (MCP server), `src/pages/admin-mcp/` | not started | only designed (11): `createExplorerToken`, `getApiUsage`, `getCapabilities`, `getMcpSettings`, `getOAuthProtectedResourceMetadata`, `getOpenApiDocument`, +5 more | mock | wait for API: developer-platform.yaml |
| page `/admin/api-usage` (API usage), `src/pages/admin-api-usage/` | not started | only designed (2): `getUsageHistory`, `getWorkspaceUsage` | mock | wait for API: billing.yaml |
| page `/admin/import` (Import & export), `src/pages/admin-import/` | not started | none in contract: F21 contract is a placeholder | mock | wait for API: F21 contract is a placeholder |
| page `/admin/export` (Export), `src/pages/admin-export/` | not started | none in contract: F21 contract is a placeholder | mock | wait for API: F21 contract is a placeholder |
| page `/admin/audit` (Audit log), `src/pages/admin-audit/` | not started | none in contract: F22 contract is a placeholder | mock | wait for API: F22 contract is a placeholder |
| page `/admin/retention` (Retention), `src/pages/admin-retention/` | not started | none in contract: F22 contract is a placeholder | mock | wait for API: F22 contract is a placeholder |
| page `/admin/glossary` (Glossary and translation), `src/pages/inventory.js` (alias of `/admin/translation`) | not started | none in contract: translation contract is a placeholder (F24) | mock | wait for API: translation contract is a placeholder (F24) |
| page `/admin/sla` (SLAs), `src/pages/admin-sla/` | not started | only designed (37): `archiveSlaPolicy`, `createSlaCalendar`, `createSlaPolicy`, `deleteSlaCalendar`, `deleteSlaHoliday`, `exportSlaReport`, +31 more | mock | wait for API: sla.yaml |
| page `/admin/calendars` (Business calendars), `src/pages/inventory.js` (alias of `/admin/sla?tab=calendars`) | not started | only designed (15): `createSlaCalendar`, `deleteSlaCalendar`, `deleteSlaHoliday`, `getSlaCalendar`, `importSlaHolidays`, `listSlaCalendarAssignments`, +9 more | mock | wait for API: sla.yaml |
| page `/admin/escalations` (Escalations), `src/pages/inventory.js` (alias of `/admin/sla?tab=pause`) | not started | only designed (13): `archiveSlaPolicy`, `createSlaPolicy`, `getSlaEscalations`, `getSlaPolicy`, `getSlaPolicyVersion`, `listSlaPolicies`, +7 more | mock | wait for API: sla.yaml |
| page `/initiatives` (Initiatives), `src/pages/initiatives/` | not started | none in contract: no initiatives contract operations | mock | wait for API: no initiatives contract operations |
| page `/initiatives/:slug` (Initiative), `src/pages/initiative-detail/` | not started | none in contract: no initiatives contract operations | mock | wait for API: no initiatives contract operations |
| page `/admin/initiatives` (Initiatives), `src/pages/admin-initiatives/` | not started | none in contract: no initiatives contract operations | mock | wait for API: no initiatives contract operations |
| page `/admin/templates` (Issue templates), `src/pages/admin-templates/` | not started | only designed (4): `createTemplate`, `deleteTemplate`, `listTemplates`, `updateTemplate` | mock | wait for API: issues.yaml |
| page `/admin/project-statuses` (Project statuses), `src/pages/admin-project-statuses/` | not started | none in contract: no project-status contract operations | mock | wait for API: no project-status contract operations |
| page `/admin/project-labels` (Project labels), `src/pages/admin-project-labels/` | not started | only designed (4): `createProjectLabel`, `deleteProjectLabel`, `listProjectLabels`, `updateProjectLabel` | mock | wait for API: projects.yaml |
| page `/admin/project-updates` (Project updates), `src/pages/admin-project-updates/` | not started | only designed (4): `deleteProjectUpdate`, `editProjectUpdate`, `listProjectUpdates`, `postProjectUpdate` | mock | wait for API: projects.yaml |
| page `/admin/project-templates` (Project templates), `src/pages/admin-project-templates/` | not started | only designed (5): `createProjectTemplate`, `createTemplateFromProject`, `deleteProjectTemplate`, `listProjectTemplates`, `updateProjectTemplate` | mock | wait for API: projects.yaml |
| page `/admin/document-templates` (Document templates), `src/pages/admin-doc-templates/` | not started | only designed (5): `createDocTemplate`, `deleteDocTemplate`, `getDocTemplate`, `listDocTemplates`, `updateDocTemplate` | mock | wait for API: docs.yaml |
| page `/admin/asks` (Asks), `src/pages/admin-asks/` | not started | none in contract: no asks contract operations | mock | wait for API: no asks contract operations |
| page `/admin/notifications` (Notifications), `src/pages/admin-notifications/` | not started | none in contract: notifications-realtime contract is a placeholder (F17) | mock | wait for API: notifications-realtime contract is a placeholder (F17) |
| page `/admin/workspace/plan` (Usage & limits), `src/pages/admin-plan/` | not started | only designed (17): `cancelSubscription`, `createCheckoutSession`, `createPortalSession`, `getBilling`, `getEntitlements`, `getInvoice`, +11 more | mock | wait for API: billing.yaml |
| page `/preferences/connected-accounts` (Connected accounts), `src/pages/preferences-connected/` | not started | only designed (6): `authorizeReviewAccount`, `listMyConnectedAccounts`, `listReviewAccounts`, `startAccountLink`, `unlinkMyAccount`, `unlinkReviewAccount` | mock | wait for API: integrations.yaml, reviews.yaml |
| page `/settings` (Settings), `src/pages/inventory.js` (alias of `/preferences`) | not started | none (redirect to preferences) | mock | build now |
| page `/settings/planned/:item` (Planned settings page), `src/pages/settings-planned/` | not started | none (static planned-item page) | mock | build now |
| page `/preferences` (Preferences), `src/pages/preferences/` | not started | none in contract: preferences contract is a placeholder (shell, F26) | mock | wait for API: preferences contract is a placeholder (shell, F26) |
| page `/preferences/shortcuts` (Shortcuts), `src/pages/preferences-shortcuts/` | not started | none in contract: preferences contract is a placeholder (shell, F26) | mock | wait for API: preferences contract is a placeholder (shell, F26) |
| page `/preferences/notifications` (Notifications), `src/pages/preferences-notifications/` | not started | none in contract: notifications-realtime contract is a placeholder (F17) | mock | wait for API: notifications-realtime contract is a placeholder (F17) |
| page `/preferences/code-reviews` (Code & reviews), `src/pages/preferences-code/` | not started | only designed (2): `getReviewPreferences`, `updateReviewPreferences` | mock | wait for API: reviews.yaml |
| page `/preferences/account` (Security & access), `src/pages/preferences-account/` | not started | none in contract: preferences contract is a placeholder (shell, F26) | mock | wait for API: preferences contract is a placeholder (shell, F26) |
| page `/new` (Create (URL)), `src/pages/new-issue/` | not started | only designed (9): `createIssue`, `createTemplate`, `deleteDraft`, `findSimilarIssues`, `getCreateContext`, `listDrafts`, +3 more | mock | wait for API: issues.yaml |
| page `/onboarding` (Get started), `src/pages/onboarding/` | not started | none in contract: no onboarding contract operations | mock | wait for API: no onboarding contract operations |
| page `/403` (No access (403)), `src/pages/forbidden/` | not started | none (static error page) | mock | build now |
| page `/kb` (Knowledge base), `src/pages/kb/` | not started | only designed (44): `archiveKbArticle`, `cancelKbSchedule`, `createKbArticle`, `createKbCategory`, `createKbFeedback`, `createKbTranslation`, +38 more | mock | wait for API: kb.yaml |
| page `/kb/site` (Public site preview), `src/pages/kb-site/` | not started | only designed (11): `getKbPublicSite`, `publicKbArticle`, `publicKbArticles`, `publicKbCategories`, `publicKbEvents`, `publicKbFeedback`, +5 more | mock | wait for API: kb-public.yaml, kb.yaml |
| page `/docs` (Documents), `src/pages/docs/` | not started | only designed (41): `acquireEditLock`, `cancelEditRequest`, `createCollabTicket`, `createDocument`, `createDocumentComment`, `createDocumentShareLink`, +35 more | mock | wait for API: docs.yaml |
| page `/plan` (Usage & limits), `src/pages/inventory.js` (alias of `/admin/workspace/plan`) | not started | only designed (3): `getEntitlements`, `getUsageHistory`, `getWorkspaceUsage` | mock | wait for API: billing.yaml |
| page `/billing` (Billing), `src/pages/inventory.js` (alias of `/admin/billing`) | not started | only designed (14): `cancelSubscription`, `createCheckoutSession`, `createPortalSession`, `getBilling`, `getInvoice`, `listBillingEvents`, +8 more | mock | wait for API: billing.yaml |
| page `/instance` (Instance console), `src/pages/inventory.js` (stub, no page yet) | not started | only designed (4): `getInstanceHealth`, `getInstanceSettings`, `getInstanceUsage`, `updateInstanceSettings` | mock | wait for API: billing.yaml |
| page `/portal/tickets` (My tickets (customer)), `src/pages/portal-tickets/` | not started | only designed (2): `getMyTicketForm`, `listMyTickets` | mock | wait for API: customers.yaml |
| page `/portal/new` (New ticket (customer)), `src/pages/portal-new/` | not started | only designed (2): `getMyTicketForm`, `listMyTickets` | mock | wait for API: customers.yaml |
| page `/portal/kb` (Knowledge base (customer)), `src/pages/portal-kb/` | not started | only designed (7): `publicKbArticle`, `publicKbArticles`, `publicKbCategories`, `publicKbEvents`, `publicKbFeedback`, `publicKbSearch`, +1 more | mock | wait for API: kb-public.yaml |
| page `/admin/sync` (Sync connectors), `src/pages/admin-sync/` | not started | none in contract: sync admin has no contract operations | mock | wait for API: sync admin has no contract operations |
| page `/admin/translation` (Translation), `src/pages/admin-translation/` | not started | none in contract: translation contract is a placeholder (F24) | mock | wait for API: translation contract is a placeholder (F24) |
| page `/admin/billing` (Billing), `src/pages/admin-billing/` | not started | only designed (17): `cancelSubscription`, `createCheckoutSession`, `createPortalSession`, `getBilling`, `getEntitlements`, `getInvoice`, +11 more | mock | wait for API: billing.yaml |
| page `/instance/workspaces` (Workspaces), `src/pages/instance-workspaces/` | not started | only designed (16): `assignWorkspacePlan`, `createInstanceWorkspace`, `createManualDiscount`, `endWorkspaceDiscount`, `getInstanceWorkspace`, `getInstanceWorkspaceUsage`, +10 more | mock | wait for API: billing.yaml |
| page `/instance/licences` (Licences and trials), `src/pages/instance-licences/` | not started | only designed (3): `getLicense`, `installLicense`, `validateLicense` | mock | wait for API: billing.yaml |
| page `/instance/ban-preview` (Ban screen preview), `src/pages/instance-ban-preview/` | not started | none in contract: no ban-preview contract operations | mock | wait for API: no ban-preview contract operations |
| page `/instance/abuse` (Abuse flags), `src/pages/instance-abuse/` | not started | none in contract: no abuse contract operations | mock | wait for API: no abuse contract operations |
| page `/instance/automation` (Automation detections), `src/pages/instance-automation/` | not started | none in contract: no instance automation contract operations | mock | wait for API: no instance automation contract operations |
| page `/instance/vouchers` (Vouchers), `src/pages/instance-vouchers/` | not started | only designed (4): `createVoucher`, `getVoucher`, `listVouchers`, `updateVoucher` | mock | wait for API: billing.yaml |
| page `/instance/jobs` (Jobs and queues), `src/pages/instance-jobs/` | not started | none in contract: ops contract is a placeholder (F27) | mock | wait for API: ops contract is a placeholder (F27) |
| page `/instance/health` (Instance health), `src/pages/instance-health/` | not started | mounted (1): `getHealth`<br>only designed (1): `getInstanceHealth` | mock | build now (generated client); the rest waits for the API (billing.yaml) |
| page `/customers/requests` (Customer requests and demand), `src/pages/customer-requests/` | not started | only designed (9): `createCustomerRequest`, `deleteCustomerRequest`, `getCustomerRequest`, `linkRequestToIssue`, `listCustomerRequests`, `listCustomerRequestsForCustomer`, +3 more | mock | wait for API: customers.yaml |
| page `/support/csat` (CSAT results), `src/pages/support-csat/` | not started | none in contract: support-desk contract is a placeholder (F16) | mock | wait for API: support-desk contract is a placeholder (F16) |
| page `/support/canned` (Canned responses), `src/pages/support-canned/` | not started | none in contract: support-desk contract is a placeholder (F16) | mock | wait for API: support-desk contract is a placeholder (F16) |
| page `/support/macros` (Macros), `src/pages/support-macros/` | not started | none in contract: support-desk contract is a placeholder (F16) | mock | wait for API: support-desk contract is a placeholder (F16) |
| page `/portal/ticket/:id` (Ticket (customer)), `src/pages/portal-ticket/` | not started | only designed (1): `listMyTickets` | mock | wait for API: customers.yaml |
| page `/hub` (Review hub), `src/pages/hub/` | not started | none (static design docs) | mock | build now |
| page `/diagrams` (Diagrams and specs), `src/pages/diagrams/` | not started | none (static design docs) | mock | build now |
| page `/diagram/:id` (Diagram viewer), `src/pages/diagram-view/` | not started | none (static design docs) | mock | build now |
| page `/design-map` (Design map), `src/pages/design-map/` | not started | none (static design docs) | mock | build now |
| component `AccountStatusRow`, `src/ui-kit/AccountStatusRow/` | not started | none (no API) | n/a | build now |
| component `ActionChordMenu`, `src/ui-kit/ActionChordMenu/` | not started | none (no API) | n/a | build now |
| component `ActionMenu`, `src/ui-kit/ActionMenu/` | not started | none (no API) | n/a | build now |
| component `AgentBadge`, `src/ui-kit/AgentBadge/` | not started | none (no API) | n/a | build now |
| component `ArticleSuggestions`, `src/ui-kit/ArticleSuggestions/` | not started | none (no API) | n/a | build now |
| component `ArtifactTile`, `src/ui-kit/ArtifactTile/` | not started | none (no API) | n/a | build now |
| component `AttrRules`, `src/ui-kit/AttrRules/` | not started | none (no API) | n/a | build now |
| component `Avatar`, `src/ui-kit/Avatar/` | done (ui#40) | none (no API) | n/a | build now |
| component `Banner`, `src/ui-kit/Banner/` | done (ui#44) | none (no API) | n/a | build now |
| component `Board`, `src/ui-kit/Board/` | done (ui#48) Done in ui#48; virtualised columns, touch drag, autoscroll, drag overlay deferred. | none (no API) | n/a | build now |
| component `BottomTabBar`, `src/ui-kit/BottomTabBar/` | not started | none (no API) | n/a | build now |
| component `Breadcrumbs`, `src/ui-kit/Breadcrumbs/` | not started | none (no API) | n/a | build now |
| component `Button`, `src/ui-kit/Button/` | done (ui#40) | none (no API) | n/a | build now |
| component `CapacityBar`, `src/ui-kit/CapacityBar/` | not started | none (no API) | n/a | build now |
| component `Chart`, `src/ui-kit/Chart/` | not started | none (no API) | n/a | build now |
| component `ChartTypeSwitch`, `src/ui-kit/ChartTypeSwitch/` | not started | none (no API) | n/a | build now |
| component `Checkbox`, `src/ui-kit/Checkbox/` | done (ui#41) | none (no API) | n/a | build now |
| component `Checklist`, `src/ui-kit/Checklist/` | not started | none (no API) | n/a | build now |
| component `ChecksList`, `src/ui-kit/ChecksList/` | not started | none (no API) | n/a | build now |
| component `Chip`, `src/ui-kit/Chip/` | done (ui#40) | none (no API) | n/a | build now |
| component `CodeBlock`, `src/ui-kit/CodeBlock/` | not started | none (no API) | n/a | build now |
| component `CodeThemePicker`, `src/ui-kit/CodeThemePicker/` | not started | none (no API) | n/a | build now |
| component `ColorSwatchPicker`, `src/ui-kit/ColorSwatchPicker/` | not started | none (no API) | n/a | build now |
| component `CommentThread`, `src/ui-kit/CommentThread/` | done (ui#48) Done in ui#48; rich text, mentions, attachments, edit/replies deferred. | none (no API) | n/a | build now |
| component `CommitFilter`, `src/ui-kit/CommitFilter/` | not started | none (no API) | n/a | build now |
| component `ConsentDialog`, `src/ui-kit/ConsentDialog/` | not started | none (no API) | n/a | build now |
| component `ContrastCheck`, `src/ui-kit/ContrastCheck/` | not started | none (no API) | n/a | build now |
| component `ConversationThread`, `src/ui-kit/ConversationThread/` | not started | none (no API) | n/a | build now |
| component `DashboardWidget`, `src/ui-kit/DashboardWidget/` | not started | none (no API) | n/a | build now |
| component `DataTable`, `src/ui-kit/DataTable/` | done (ui#43) Done in ui#43; cell-level grid nav, inline edit, pinned/reorder columns deferred. | none (no API) | n/a | build now |
| component `DatePicker`, `src/ui-kit/DatePicker/` | done (ui#46) | none (no API) | n/a | build now |
| component `Dialog`, `src/ui-kit/Dialog/` | done (ui#42) Done in ui#42; LayerManager/two-modal limit, native dialog (U46), confirmClose deferred. | none (no API) | n/a | build now |
| component `DiffFileTree`, `src/ui-kit/DiffFileTree/` | not started | none (no API) | n/a | build now |
| component `DiffToolbar`, `src/ui-kit/DiffToolbar/` | not started | none (no API) | n/a | build now |
| component `DiffView`, `src/ui-kit/DiffView/` | not started | none (no API) | n/a | build now |
| component `DiffViewer`, `src/ui-kit/DiffViewer/` | not started | none (no API) | n/a | build now |
| component `DisplayOptions`, `src/ui-kit/DisplayOptions/` | not started | none (no API) | n/a | build now |
| component `DocTree`, `src/ui-kit/DocTree/` | not started | none (no API) | n/a | build now |
| component `DraftPublishBar`, `src/ui-kit/DraftPublishBar/` | not started Deferred in ui#56: sticky positioning is a host-layout decision (component CSS cannot set position). | none (no API) | n/a | build now |
| component `Drawer`, `src/ui-kit/Drawer/` | done (ui#42) | none (no API) | n/a | build now |
| component `Dropzone`, `src/ui-kit/Dropzone/` | not started | none (no API) | n/a | build now |
| component `EmptyState`, `src/ui-kit/EmptyState/` | done (ui#44) | none (no API) | n/a | build now |
| component `EntitlementLock`, `src/ui-kit/EntitlementLock/` | done (ui#56) | none (no API) | n/a | build now |
| component `FacetPanel`, `src/ui-kit/FacetPanel/` | not started | none (no API) | n/a | build now |
| component `FilterBuilder`, `src/ui-kit/FilterBuilder/` | not started | none (no API) | n/a | build now |
| component `FilterChips`, `src/ui-kit/FilterChips/` | done (ui#45) | none (no API) | n/a | build now |
| component `FormField`, `src/ui-kit/FormField/` | done (ui#41) | none (no API) | n/a | build now |
| component `GatePromptDialog`, `src/ui-kit/GatePromptDialog/` | not started | none (no API) | n/a | build now |
| component `GroupTotal`, `src/ui-kit/GroupTotal/` | not started | none (no API) | n/a | build now |
| component `GuideStatus`, `src/ui-kit/GuideStatus/` | not started | none (no API) | n/a | build now |
| component `HealthChip`, `src/ui-kit/HealthChip/` | not started | none (no API) | n/a | build now |
| component `HubCard`, `src/ui-kit/HubCard/` | not started | none (no API) | n/a | build now |
| component `HubHero`, `src/ui-kit/HubHero/` | not started | none (no API) | n/a | build now |
| component `HubSection`, `src/ui-kit/HubSection/` | not started | none (no API) | n/a | build now |
| component `Icon`, `src/ui-kit/Icon/` | done (ui#40) Done in ui#40 with a small path set; SVG generator deferred. | none (no API) | n/a | build now |
| component `IconButton`, `src/ui-kit/IconButton/` | done (ui#40) | none (no API) | n/a | build now |
| component `Input`, `src/ui-kit/Input/` | done (ui#41) | none (no API) | n/a | build now |
| component `InsightsChart`, `src/ui-kit/InsightsChart/` | not started | none (no API) | n/a | build now |
| component `IntegrationCard`, `src/ui-kit/IntegrationCard/` | not started | none (no API) | n/a | build now |
| component `IssueCard`, `src/ui-kit/IssueCard/` | done (ui#46) | none (no API) | n/a | build now |
| component `IssueFields`, `src/ui-kit/IssueFields/` | done (ui#46) | none (no API) | n/a | build now |
| component `IssueProperties`, `src/ui-kit/IssueProperties/` | done (ui#48) | none (no API) | n/a | build now |
| component `IssueRow`, `src/ui-kit/IssueRow/` | done (ui#46) | none (no API) | n/a | build now |
| component `Kbd`, `src/ui-kit/Kbd/` | done (ui#40) Done in ui#40; platform/keymap ChordHint is separate. | none (no API) | n/a | build now |
| component `LargeDoc`, `src/ui-kit/LargeDoc/` | not started | none (no API) | n/a | build now |
| component `MarkdownDoc`, `src/ui-kit/MarkdownDoc/` | not started | none (no API) | n/a | build now |
| component `MatrixTable`, `src/ui-kit/MatrixTable/` | not started | none (no API) | n/a | build now |
| component `Menu`, `src/ui-kit/Menu/` | done (ui#42) | none (no API) | n/a | build now |
| component `MergeControl`, `src/ui-kit/MergeControl/` | not started | none (no API) | n/a | build now |
| component `MermaidDiagram`, `src/ui-kit/MermaidDiagram/` | not started | none (no API) | n/a | build now |
| component `MilestoneList`, `src/ui-kit/MilestoneList/` | not started | none (no API) | n/a | build now |
| component `MiniRow`, `src/ui-kit/MiniRow/` | done (ui#45) | none (no API) | n/a | build now |
| component `NotificationRow`, `src/ui-kit/NotificationRow/` | not started | none (no API) | n/a | build now |
| component `OpenByUrlDialog`, `src/ui-kit/OpenByUrlDialog/` | not started | none (no API) | n/a | build now |
| component `PeekPanel`, `src/ui-kit/PeekPanel/` | not started | none (no API) | n/a | build now |
| component `PermissionGate`, `src/ui-kit/PermissionGate/` | done (ui#56) | none (no API) | n/a | build now |
| component `PermissionMatrix`, `src/ui-kit/PermissionMatrix/` | not started | none (no API) | n/a | build now |
| component `Picker`, `src/ui-kit/Picker/` | done (ui#46) Done in ui#46; virtualised list, grouping, creatable, chips trigger deferred. | none (no API) | n/a | build now |
| component `Popover`, `src/ui-kit/Popover/` | done (ui#42) | none (no API) | n/a | build now |
| component `PrChip`, `src/ui-kit/PrChip/` | not started | none (no API) | n/a | build now |
| component `PrefRow`, `src/ui-kit/PrefRow/` | done (ui#56) | none (no API) | n/a | build now |
| component `PresenceBar`, `src/ui-kit/PresenceBar/` | not started | none (no API) | n/a | build now |
| component `PreviewLinks`, `src/ui-kit/PreviewLinks/` | not started | none (no API) | n/a | build now |
| component `PriorityIcon`, `src/ui-kit/PriorityIcon/` | done (ui#45) | none (no API) | n/a | build now |
| component `ProgressBar`, `src/ui-kit/ProgressBar/` | done (ui#40) | none (no API) | n/a | build now |
| component `ProgressRing`, `src/ui-kit/ProgressRing/` | done (ui#45) | none (no API) | n/a | build now |
| component `PropertyRow`, `src/ui-kit/PropertyRow/` | done (ui#45) | none (no API) | n/a | build now |
| component `Prose`, `src/ui-kit/Prose/` | not started Partial overlap: platform/sanitize. | none (no API) | n/a | build now |
| component `ProviderIcon`, `src/ui-kit/ProviderIcon/` | not started | none (no API) | n/a | build now |
| component `ProviderLabels`, `src/ui-kit/ProviderLabels/` | not started | none (no API) | n/a | build now |
| component `PullRequestCard`, `src/ui-kit/PullRequestCard/` | not started | none (no API) | n/a | build now |
| component `QueryEditor`, `src/ui-kit/QueryEditor/` | not started | none (no API) | n/a | build now |
| component `QuickFilter`, `src/ui-kit/QuickFilter/` | not started | none (no API) | n/a | build now |
| component `Radio`, `src/ui-kit/Radio/` | done (ui#41) | none (no API) | n/a | build now |
| component `Rating`, `src/ui-kit/Rating/` | not started | none (no API) | n/a | build now |
| component `RefreshIndicator`, `src/ui-kit/RefreshIndicator/` | not started | none (no API) | n/a | build now |
| component `ReplyComposer`, `src/ui-kit/ReplyComposer/` | done (ui#48) | none (no API) | n/a | build now |
| component `ResultList`, `src/ui-kit/ResultList/` | not started | none (no API) | n/a | build now |
| component `ReviewChecklist`, `src/ui-kit/ReviewChecklist/` | not started | none (no API) | n/a | build now |
| component `ReviewDisplayMenu`, `src/ui-kit/ReviewDisplayMenu/` | not started | none (no API) | n/a | build now |
| component `ReviewNotifSettings`, `src/ui-kit/ReviewNotifSettings/` | not started | none (no API) | n/a | build now |
| component `ReviewStepper`, `src/ui-kit/ReviewStepper/` | not started | none (no API) | n/a | build now |
| component `ReviewSubmitBar`, `src/ui-kit/ReviewSubmitBar/` | not started | none (no API) | n/a | build now |
| component `ReviewThread`, `src/ui-kit/ReviewThread/` | not started | none (no API) | n/a | build now |
| component `RichTextEditor`, `src/ui-kit/RichTextEditor/` | not started | none (no API) | n/a | build now |
| component `RiskScore`, `src/ui-kit/RiskScore/` | not started | none (no API) | n/a | build now |
| component `RowListEditor`, `src/ui-kit/RowListEditor/` | not started | none (no API) | n/a | build now |
| component `RuleBlock`, `src/ui-kit/RuleBlock/` | not started | none (no API) | n/a | build now |
| component `ScatterChart`, `src/ui-kit/ScatterChart/` | not started | none (no API) | n/a | build now |
| component `ScopeSeriesChart`, `src/ui-kit/ScopeSeriesChart/` | not started | none (no API) | n/a | build now |
| component `SearchBar`, `src/ui-kit/SearchBar/` | done (ui#44) | none (no API) | n/a | build now |
| component `SearchResultRow`, `src/ui-kit/SearchResultRow/` | not started | none (no API) | n/a | build now |
| component `SectionCard`, `src/ui-kit/SectionCard/` | done (ui#56) | none (no API) | n/a | build now |
| component `SecurityLevelChip`, `src/ui-kit/SecurityLevelChip/` | done (ui#45) | none (no API) | n/a | build now |
| component `Select`, `src/ui-kit/Select/` | done (ui#41) Done in ui#41; multi-select/search is Picker's job. | none (no API) | n/a | build now |
| component `SettingRow`, `src/ui-kit/SettingRow/` | done (ui#56) | none (no API) | n/a | build now |
| component `SettingsNav`, `src/ui-kit/SettingsNav/` | not started | none (no API) | n/a | build now |
| component `ShareDialog`, `src/ui-kit/ShareDialog/` | not started | none (no API) | n/a | build now |
| component `SharePanel`, `src/ui-kit/SharePanel/` | not started | none (no API) | n/a | build now |
| component `ShortcutRow`, `src/ui-kit/ShortcutRow/` | not started Deferred in ui#56: platform prefs-ui has its own ShortcutRow; kit version needs already-formatted key labels. | none (no API) | n/a | build now |
| component `SimpleTable`, `src/ui-kit/SimpleTable/` | done (ui#43) | none (no API) | n/a | build now |
| component `SiteFrame`, `src/ui-kit/SiteFrame/` | not started | none (no API) | n/a | build now |
| component `SizeChip`, `src/ui-kit/SizeChip/` | not started | none (no API) | n/a | build now |
| component `Skeleton`, `src/ui-kit/Skeleton/` | done (ui#40) | none (no API) | n/a | build now |
| component `SlaCountdown`, `src/ui-kit/SlaCountdown/` | done (ui#45) Done in ui#45; built-in ticker and Intl.DurationFormat deferred. | none (no API) | n/a | build now |
| component `SmartValueInput`, `src/ui-kit/SmartValueInput/` | not started | none (no API) | n/a | build now |
| component `SnoozeMenu`, `src/ui-kit/SnoozeMenu/` | not started | none (no API) | n/a | build now |
| component `SortableList`, `src/ui-kit/SortableList/` | done (ui#43) Partial overlap: platform/dnd hooks. | none (no API) | n/a | build now |
| component `SourceBadge`, `src/ui-kit/SourceBadge/` | done (ui#56) | none (no API) | n/a | build now |
| component `SplitPane`, `src/ui-kit/SplitPane/` | done (ui#44) Done in ui#44; draggable divider and sticky side pane deferred. | none (no API) | n/a | build now |
| component `Stack`, `src/ui-kit/Stack/` | done (ui#40) | none (no API) | n/a | build now |
| component `StackBar`, `src/ui-kit/StackBar/` | not started | none (no API) | n/a | build now |
| component `StatTile`, `src/ui-kit/StatTile/` | done (ui#45) | none (no API) | n/a | build now |
| component `StateFlow`, `src/ui-kit/StateFlow/` | not started | none (no API) | n/a | build now |
| component `StatusIcon`, `src/ui-kit/StatusIcon/` | done (ui#45) | none (no API) | n/a | build now |
| component `StatusScreen`, `src/ui-kit/StatusScreen/` | done (ui#44) Partial overlap: platform/errors/ErrorFallback. | none (no API) | n/a | build now |
| component `Switch`, `src/ui-kit/Switch/` | done (ui#41) | none (no API) | n/a | build now |
| component `SyncStatus`, `src/ui-kit/SyncStatus/` | not started | none (no API) | n/a | build now |
| component `Tabs`, `src/ui-kit/Tabs/` | done (ui#46) | none (no API) | n/a | build now |
| component `TextConditions`, `src/ui-kit/TextConditions/` | not started | none (no API) | n/a | build now |
| component `Textarea`, `src/ui-kit/Textarea/` | done (ui#41) | none (no API) | n/a | build now |
| component `Timeline`, `src/ui-kit/Timeline/` | not started | none (no API) | n/a | build now |
| component `TimerButton`, `src/ui-kit/TimerButton/` | not started | none (no API) | n/a | build now |
| component `Toast`, `src/ui-kit/Toast/` | done (ui#44) Done in ui#44; Mod+Z binding, persistent/progress, stack collapse deferred. | none (no API) | n/a | build now |
| component `Tooltip`, `src/ui-kit/Tooltip/` | done (ui#40) | none (no API) | n/a | build now |
| component `TreeView`, `src/ui-kit/TreeView/` | done (ui#43) Done in ui#43; virtualisation deferred. | none (no API) | n/a | build now |
| component `TriageRow`, `src/ui-kit/TriageRow/` | not started | none (no API) | n/a | build now |
| component `TvFrame`, `src/ui-kit/TvFrame/` | not started | none (no API) | n/a | build now |
| component `UpdateFeed`, `src/ui-kit/UpdateFeed/` | not started | none (no API) | n/a | build now |
| component `UsageMeter`, `src/ui-kit/UsageMeter/` | not started | none (no API) | n/a | build now |
| component `VersionList`, `src/ui-kit/VersionList/` | not started | none (no API) | n/a | build now |
| component `VirtualList`, `src/ui-kit/VirtualList/` | done (ui#43) | none (no API) | n/a | build now |
| component `WidgetGrid`, `src/ui-kit/WidgetGrid/` | not started | none (no API) | n/a | build now |
