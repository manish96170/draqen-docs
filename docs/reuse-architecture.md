# Reuse architecture: shared building blocks, duplication rules, and the build-first list

Status: proposal v1 for the integrator. Scope: reduce code volume by making every admin/work page a composition of shared blocks and every backend feature a plug-in into shared engines. Nothing here changes product behaviour; it changes **who owns the code**.

Method and honesty note. The feature docs total about 4.5 MB, so this was built by (1) reading `design-system.md` sections 4-5 and 7, F00 sections 8 and 10, `data-model/00-conventions.md`, `ui/admin.md`; (2) extracting the section 8 and 9 headings and the section 10 unit tables of F01..F28; (3) extracting every PascalCase component name from every section 9 (936 name/feature pairs) and grouping them by role; (4) reading the specific backend sections where two docs looked alike (F03 8.4/8.7, F06 8.4, F07 8.2/8.5, F13 8.3, F19 8.4, F20 8.2, F24 8.3/8.7, F25 8.2/8.3/8.7, F15 8.2, F18 8.8, F23 8.7, F17 8.4/8.5, F21 8.12, F22 8.2). Usage counts below are "features whose section 9 or section 8 names or implements this thing"; they are a lower bound (names vary, behaviour repeats). Items marked **(verify)** were inferred from headings and units, not read line by line.

Ground rules used: `design-system.md` (JS + JSDoc, no TypeScript, `src/ui-kit/{primitives,components,patterns}`) and F00 (`internal/platform/*`) are the two existing homes for shared code. This doc adds blocks to those homes; it does not create a third.

---

## Part A. Frontend

### A.0 What already exists (do not rebuild, only use)

`design-system.md` already specifies these; features must import them from `@/ui-kit` and may not re-spec them.

| Layer | Existing (design-system ref) |
|---|---|
| Primitives (section 4) | LayerManager/Portal, FocusScope, Positioner, DnD engine, Virtualisation, Announcer, Shadow-DOM test harness |
| Components (section 5) | Button, IconButton, Chip/Badge, Avatar/AvatarStack, Tooltip, Popover, **Picker** (5.8), Menu/ContextMenu, Dialog, Sheet/Drawer, Peek, Toast+Undo, Tabs, Sidebar, Breadcrumbs, Command menu, **Filter builder** (5.18), Query editor, VirtualList, VirtualTable, Board, Timeline, Graph, Property row, Rich-text editor chrome, Date/Time pickers, Composer, Empty state, Skeleton, Banner, Progress, Form controls, **Matrix table** (5.34), Charts primitives, **Diff viewer** (5.36) |
| Patterns (7.1 mentions only) | `PropertyGroup`, `IssueRowShell`, `FormSection` (named, not specified) |

Observed gap: the design system stops at generic components. The feature docs then re-invent the **domain-shaped** layer above them (28 different pickers, 14 banners, 12 badges, 15 tables, 5 wizards). That layer is what Part A catalogues. Also observed: none of F02 (RoleMatrixPage), F06 (FieldConfigMatrixPage, TransitionMatrix), F25 (PlansMatrixPage), F17 (prefs grid) cite design-system 5.34 Matrix table (grep count 0 in all four), and F15 U22 says "matrix keyboard nav" for its own policy editor.

### A.1 Layered catalogue

Naming: `FE-<layer><nn>`. Layers: **H** hooks/contexts (no markup), **C** composites (domain-neutral, props-driven), **X** patterns (compose several composites + data wiring contract), **T** page templates, **R** registries (data tables that drive the above).
Location: H/C in `src/ui-kit/composites/`, X in `src/ui-kit/patterns/`, T in `src/ui-kit/templates/`, R in `src/platform/registries/` (aggregated, see C.4).
"Used by" lists feature IDs; `n` = count of features. Page counts are in A.3.

#### A.1.1 Hooks and contexts (H)

| ID | Name | Props / signature sketch | Used by (n) |
|---|---|---|---|
| FE-H01 | `useCan(atom, scope?)`, `<Can>` | returns `{allowed, reason}`; reads `me_permissions` store; scope `{team,project,customer,field,...}` | all 25 UI features (F02 9.7 owns the store) |
| FE-H02 | `useEntitlement(key)` | `{enabled, limit, used, requiredPlan, lockMode}` (F25 9.3 signature) | F25, F18, F23, F13, F14, F15, F12, F07, F02, F03, F10, F21, F24, F16 (14) |
| FE-H03 | `useSetting(key, scopeRef?)` | resolved value + `source` + `locked`; one subscription | F03, F05, F09, F10, F11, F13, F14, F15, F16, F17, F18, F23, F24, F26 (14) |
| FE-H04 | `useUrlState(schema)` | typed query-string state with defaults, replace vs push, debounce | F07, F08, F22, F13, F14, F16, F18, F21, F23, F10 (10) |
| FE-H05 | `useDraft(domain, subjectId)` | RTK Query wrapper over `config_drafts`: `{draft, version, status, save(op), validate, publish, discard, diff}` | F02, F03, F06, F15, F18, F25 (6; F03-21 "config-drafts kit" already exists, promote it) |
| FE-H06 | `useSurface()` / `<SurfaceProvider surface="staff|customer|public|tv">` | switches density, terminology source, visible chrome, link targets, i18n bundle; replaces the "customer variant" of each component | F14, F13, F16, F10, F11, F17, F23, F26, F05 (9) |
| FE-H07 | `useNowTicker(granularity)` | single shared interval, pauses on hidden tab (F15 9.2 `useNowTicker`) | F15, F11, F10, F17, F18, F23, F16 (7) |
| FE-H08 | `useJob(jobId)` | SSE/poll progress, cancel, result links, batched renders (F21 9.4 rule) | F21, F03, F06, F02, F11, F14, F22, F24, F25 (9) |

#### A.1.2 Composites (C)

| ID | Name | Props sketch | Replaces (found in docs) | Used by (n) |
|---|---|---|---|---|
| FE-C01 | `EntityPicker` | `kind` (registry key), `value`, `multi`, `scope`, `filter`, `allowCreate`, `onChange`; async search + recents + keyboard from Picker 5.8; presets `PrincipalPicker` (user/group/team/org/customer/role) | AssigneePicker, StatusPicker, PriorityPicker, LabelPicker, ProjectPicker, CyclePicker, EstimatePicker, TeamPicker, LeadPicker, HealthPicker, CustomerPicker, KbPicker, FieldPicker, ScopePicker, TargetPicker, SecurityLevelPicker, RealmPicker, GranteePicker, AddMembersPicker, VersionPicker, RunAsPicker, TemplatePicker, SnoozePicker, SmartValuePicker, CannedPicker, ColumnPicker, AudienceScopePicker, DefaultHomePicker (28 named) | F02, F04, F05, F06, F07, F08, F09, F10, F11, F13, F14, F15, F16, F17, F18, F20, F22, F23 (18) |
| FE-C02 | `TreePicker` | `nodes`, `selectionMode`, `disabled(id)->reason`, virtualised > 100 | ReparentDialog parent pick, TeamTree move, KB category/scope tree, project templates, org tree | F03, F13, F12, F10, F02 (5) |
| FE-C03 | `DataTable` | `columns` (from ColumnRegistry), `source` (keyset query), `selection`, `rowActions`, `bulkActions`, `density`, `emptyState`, `onOpen`; built on VirtualTable 5.21 | MembersTable, InvitationsTable, CustomerMembersTable, GrantsTable, AuditTable, RunTable, RulesTable, RepoLinksTable, InvoiceTable, LedgerTable, OverridesTable, EntryTable, CustomerTable, ReviewItemsTable, DnsRecordsTable, DeliveryList, QueueList, TrashList (18 named) | F01, F02, F03, F06, F10, F13, F14, F16, F18, F19, F20, F21, F22, F23, F24, F25, F28 (17) |
| FE-C04 | `FilterBar` | `entity`, `value` (filter AST), `fields` (FilterFieldRegistry), `presets`, URL-synced; wraps FilterBuilder 5.18 + chips + "save as view" | F07 FilterBar, AuditFilterBar, ArticleListFilters, F14 customer filters, F16 QueueViewTabs filters, F18 runs filters, F10 project filters, F15 list filters, F23 FilterListWidget/FilterAstEditor | F07, F08, F10, F13, F14, F15, F16, F18, F20, F22, F23 (11) |
| FE-C05 | `ConfirmDialog` | `tone: danger|warn|info`, `title`, `impact` (slot or counts query), `typeToConfirm`, `onConfirm`, `undoToast` | ArchiveDialog, RestoreDialog, RemoveDialog, RevokeDialog, CancelDialog, SuspendDialog, DeclineDialog, DeleteIssueDialog, StatusDeleteDialog, RollbackDialog, OwnershipTransferDialog, KeyChangeDialog (type-to-confirm), ApproveDialog, RecalcPreviewDialog (shell) | F02, F03, F04, F06, F09, F11, F13, F14, F15, F16, F19, F20, F21, F22, F25 (15) |
| FE-C06 | `FormDialog` + `useFormSubmit` | `schema|fields`, `initial`, `submit(values)->Promise`, maps 422 `validation_failed` to field errors, 409 to conflict banner, dirty guard, `Mod+Enter` | every Create*/Edit*/Add*/Invite*/Move*/Save* dialog (about 60 named) | all 25 UI features |
| FE-C07 | `SchemaForm` | `schema` (JSON Schema + `x-ui` hints), `registry`, `layout`; renders switch/number/select/entity/json/duration/colour/cron controls | F03 SettingRow control switch, F20 provider config forms, F24 provider settings, F21 field-set editor, F25 plan matrix editor, F16 email provider forms, F19 webhook form, F22 SinkDialog (kind-specific forms) | F03, F16, F19, F20, F21, F22, F24, F25, F14 (9) |
| FE-C08 | `SettingRow` / `SettingsPanel` / `SourceBadge` / `LockToggle` / `OverridesIgnored` | F03 9.2 contract (`def`, `value`, `scope`, `canEdit`, `onChange`, `onReset`, `onLock`) | F03 own, plus every "Settings tab" and "X settings panel": F10 SettingsTab, F14 SettingsTab, F09 TriageSettingsPanel, F24 PrivacyPanel, F01 SecurityPolicyPanel, F05 settings keys, F11, F13 site settings, F15 policy settings, F16 queue settings, F18 limits, F26 prefs | F03, F01, F05, F09, F10, F11, F13, F14, F15, F16, F17, F18, F24, F26 (14) |
| FE-C09 | `EnumBadge` | `registry` key + `value` -> `{label key, tone, icon}`; always icon+text | StatusBadge (KB), AudienceBadge, HealthBadge, RuleStatusBadge, EmailBadge, HookStatusBadge, SourceBadge, SharedByBadge, UpgradeBadge, WipBadge, VerificationBadge, LockChip, SlaStatePill (13 named) | F02, F03, F08, F13, F14, F15, F16, F18, F20, F22, F25 (11) |
| FE-C10 | `NoticeStack` + `NoticeRegistry` | notices declared as `{id, when(state), tone, titleKey, action}`; placement top of page template | OverLimitBanner, QuotaBanner, LimitBanner, RateLimitBanner, StaleBanner, DriftBanner, MergedBanner, CollisionBanner, RoomBanner, AutoDisableBanner, CertificateExpiryBanner, OfflineBanner, TranslationBanner, ViewAsBanner (14 named) | F01, F02, F12, F16, F18, F19, F21, F23, F24, F25, F26 (11) |
| FE-C11 | `UsageMeter` / `MeterList` | `{metric, used, limit, state}`; states ok/warn/over; same visuals for seats, issues, API, storage, rules, translation | UsageMeter (F18), MeterRow/MeterList (F25), SeatMeter (F02), ApiUsagePanel (F19), UsageDrawer (F06), terminology "3 of 14", Free caps | F25, F02, F03, F06, F18, F19, F24, F23, F21 (9) |
| FE-C12 | `EntitlementGate`, `LockedFeature`, `UpgradeBadge`, `UpgradeDialog` | F25 9.3 contract, plus global 402 interceptor | F25 owns; used by every gated page (see FE-H02 list) | 14 |
| FE-C13 | `SecretRevealDialog` | `secret`, `format`, `copy`, `download`, `ack` checkbox, auto-clear on close | SecretOnceDialog (F01), KeyRevealDialog + SecretRevealDialog (F19), RecoveryCodesDialog (F01), RotatePanel (F20), BI credentials (F23), invitation links/share token (F02, F07, F10, F12) | F01, F02, F07, F10, F12, F19, F20, F23 (8) |
| FE-C14 | `ImpactPreview` | `{counts[], blockers[], warnings[], diff?}` from a `preview` endpoint; debounced; blocks confirm when blockers | PreviewPanel (F03/F14/F20), RecalcPreviewDialog (F15), ReparentDialog, KeyChangeDialog, ApplyWizard MergePreviewTree, MergeDialog preview, rollback preview (F21), DeleteIssueDialog impact (F04), BulkSetLevel impact (F22) | F02, F03, F04, F06, F14, F15, F20, F21, F22 (9) |
| FE-C15 | `SortableList` | `items`, `renderItem`, `onReorder(id, beforeId)`, drag + keyboard + menu alternative (design-system 4.4), fractional keys | StatusList, StepList, OrderList, DelayList, GroupList (order), TeamTree reorder, favorites, sidebar layout, board column order, field order | F06, F18, F03, F09, F08, F26, F13 (7) |
| FE-C16 | `StatTile` | `{label, value, delta, sparkline, state, onDrill}` | dashboard widgets, cycle stats, customer health, usage tiles, KB stats, SLA stats | F23, F11, F14, F25, F13, F15, F10 (7) |
| FE-C17 | `ChartCard` | frame + title + range + refresh + "show as table" + export + drill; takes a chart spec for charts 5.35 | BurndownChart, CycleCharts, UsageHistoryChart, BurnupChart, widget charts, KB analytics | F23, F11, F10, F25, F13, F15 (6) |
| FE-C18 | `RichTextField` | `profile: comment|description|doc|article|notes|canned|email|update`, `value`, `onChange`, `mentions`, `attachments`; one TipTap wrapper (F12-U17 `src/shared/editor` already exists as "parity" package; promote it) | RichEditor (F05), DocEditor (F12), ArticleEditor (F13), ReleaseNotesEditor (F11), CannedEditor/MacroEditor/TemplateEditor (F16), project UpdateCompose (F10), EditorToolbar (F23), TemplateEditor (F20) | F05, F10, F11, F12, F13, F16, F20, F23 (8) |
| FE-C19 | `ScheduleEditor` | `value {kind: cron|interval|relative, expr, tz}`, validates min interval, shows next 5 fire times (server preview) | F18 schedules, F23 ScheduleDialog, F21 export schedules, F13 publish schedule, F14 CRM sync schedule, F16 CSAT timing, F10 reminders | F18, F23, F21, F13, F14, F16, F10 (7) |
| FE-C20 | `FileDropzone` | presigned multipart + progress + type/size rules + `composedPath()` handling | import upload (F21), attachments (F05), branding logos (F03), license upload (F25), bulk invite CSV (F02), glossary import (F24), CSV customers (F14) | F02, F03, F05, F14, F21, F24, F25 (7) |
| FE-C21 | `ColumnMapper` | source columns -> targets with confidence chips, preview rows | F21 CSV mapper, F02 bulk invite, F24 glossary CSV import, F14 CSV import | F02, F14, F21, F24 (4) |
| FE-C22 | `CopyField` / `CodeBlock` | value + copy + masked/reveal; DNS record rows, webhook URLs, signing secrets (masked), API base URLs | DnsRecordsTable, DomainVerifyCard, webhook info (F20 WebhookInfoPanel, F18 IncomingWebhookPanel), explorer snippets (F28), realm callback URLs (F01) | F01, F03, F16, F18, F19, F20, F28 (7) |
| FE-C23 | `TestPanel` | `run()` -> steps with pass/fail/skip + details; reuses TraceDrawer rows | ProviderTestPanel (F16), RealmTestPanel (F01), TesterPanel (F24), TestRunPanel (F18), webhook test (F19), route test (F20), CRM test (F14), SIEM sink test (F22) | F01, F14, F16, F18, F19, F20, F22, F24 (8) |
| FE-C24 | `StateBoundary` | `{status: loading|empty|error|forbidden|offline|locked}` -> Skeleton / EmptyState / error+retry / request-access link / offline note / LockedFeature; one place for the "all states" rule in `_CONVENTIONS-v2` | every feature section 9 lists these five states | all 25 UI features |
| FE-C25 | `InlineEditable` | click-to-edit text/number/select with Esc/Enter, optimistic, conflict toast | TitleEditor (F05), name/description edits in admin pages, board card quick edit, project title | F05, F08, F10, F11, F14, F03, F06 (7) |

#### A.1.3 Patterns (X)

| ID | Name | Composition and contract | Replaces | Used by (n) |
|---|---|---|---|---|
| FE-X01 | `DraftPublishKit` | `DraftBar` (status, validate, diff, publish, discard, history, plan fallback "Save") + `PublishDialog` (comment, resolutions) + `ConflictResolver` (per JSON-pointer live/draft/edit) + `ValidationList`; driven by FE-H05; domain supplies `renderEntity` for diffs | F03 DraftBar/PublishDialog, F02 matrix publish, F06 draft UI (F06-28), F15 publish bar (F15-U27), F18 PublishDialog, F11 publish dialogs (release notes), F13 PublishDialog (article publish) | F02, F03, F06, F15, F18 (draft/publish domains: 5) + F11, F13 (publish dialogs: 2) = 7 |
| FE-X02 | `VersionHistoryDrawer` | version list (who/when/comment) + `DiffViewer` (modes config/richtext/table/json) + restore; source is a `versions` endpoint | VersionHistory (F03), VersionHistoryDrawer (F02), VersionsDrawer (F18), VersionDrawer + VersionDiffView (F13), HistoryDrawer + DiffView (F12), DescriptionHistoryDrawer (F05), ViewVersionsPanel (F07), DiffView (F06), notes versions (F11) | F02, F03, F05, F06, F07, F11, F12, F13, F18 (9) |
| FE-X03 | `ShareDialog` | tabs People (grantees + role + expiry) / Link (create, expiry, revoke, copy, "token shown once" via FE-C13) / Audience (public, customers, org); `target {type,id}`; server = grants engine (BE-12) | ShareDialog (F02, F23), ShareViewDialog (F07), ShareRoadmapDialog (F10), ShareWithCompanyMenu + SharedByBadge (F02), release share link (F11), doc share (F12-U25), TV token dialog (F23) | F02, F07, F10, F11, F12, F23 (6) |
| FE-X04 | `ActivityFeed` | event stream by entity, grouped (same actor+minute), filter chips, `EventRendererRegistry` (FE-R06), "show N more"; internal/public toggle | HistoryTab (F05), ActivityTab (F14), UpdatesTab (F10), AuditTable rows (F22, as DataTable), notification rows (F17), customer timeline (F14), triage notes | F05, F10, F14, F17, F22, F16, F09 (7) |
| FE-X05 | `RunHistory` | list of runs (status, started, duration, trigger, counts) + `RunDetailDrawer` (steps, error, retry/redeliver) over any `*_runs` endpoint | RunHistoryPage + RunTable + DelayList (F18), RunHistory (F20), ImportHistoryPage + JobErrorsTab (F21), DeliveryDrawer (F19), ScheduleRunsPanel (F23), sync runs (F21/F14), CSAT sends (F16) | F14, F16, F18, F19, F20, F21, F23 (7) |
| FE-X06 | `TraceDrawer` | explain result as ordered steps with allow/deny/skip reasons and "what-if" slot | ExplainDrawer + ExplainerTab (F02), ExplainerDrawer (F18), SLA trace (F15 resolver trace), gate failure details (F06), visibility "why can't I see" (F22/S1), translation tester (F24 TesterPanel) | F02, F06, F15, F18, F22, F24 (6) |
| FE-X07 | `Wizard` | step machine (`steps[]`, `validate`, `async onNext`), dirty-confirm, `aria-current=step`, result step with links, resumable (server job) | ApplyWizard (F03), ImportWizard + ConnectorWizard (F21), GitConnectWizard + ChatConnectWizard (F20), CRM connect (F14-U42), bulk invite (F02), cancel flow (F25), CompleteCycle flow (F11) | F02, F03, F11, F14, F20, F21, F25 (7) |
| FE-X08 | `ProviderConnect` | JSON provider descriptor (F20-U03 shape) -> connect form (FE-C07) + `TestPanel` + status chip + rotate + disconnect + `WebhookInfo`; one UI for every external provider | F20 git/chat, F16 email providers, F24 translation providers, F14 CRM, F21 sync connectors, F25 billing/Stripe (hosted), F22 SIEM sinks, F19 webhooks (partially), F01 realms (SSO providers) | F01, F14, F16, F19, F20, F21, F22, F24, F25 (9) |
| FE-X09 | `TransferDialog` | Import/Export dialog skeleton: format, scope, options, progress (FE-H08), download | ImportDialog (F03, F18, F24), ExportDialog (F03, F21), AuditExportDialog (F22), CSV menu (F23), roadmap export (F10), role export/import (F02), access review CSV (F02) | F02, F03, F10, F18, F21, F22, F23, F24 (8) |
| FE-X10 | `MergeFlow` | pick target, preview (FE-C14), choose survivor fields, run job, undo window banner | MergeDialog in F02 (members), F14 (customers), F16 (issues), plus MergedBanner | F02, F14, F16 (3, plus F04 duplicates) |
| FE-X11 | `MatrixEditor` | FE Matrix table 5.34 + row/col bulk menu + legend + diff against published + FE-X01 + `cells()` adapter per domain | RoleMatrixPage (F02), FieldConfigMatrixPage + TransitionMatrix (F06), PlansMatrixPage (F25), notification prefs grid (F17), SLA policy target matrix (F15 U22), project role defaults (F10 RoleDefaultsEditor, F06 RoleDefaultsEditor) | F02, F06, F10, F15, F17, F25 (6) |
| FE-X12 | `IssueCollection` | the F08 list/board/table/timeline host with a `viewSpec` + `scopeFilter`; header, group-by, display menu, bulk bar, peek, keyboard map | IssueListHost (F08), IssueList (F09, F10), IssueBoard (F10), IssueListBoard (F11), tickets tab (F14), project issues tab (F10), queue (F16), FilterListWidget (F23), search results (F07), cycle issues tab (F11) | F07, F08, F09, F10, F11, F14, F16, F23 (8) |
| FE-X13 | `PropertyPanel` / `EntityHeader` | property rows from FieldRegistry + inline edit + source badges; title/breadcrumb/status/actions header | issue details sidebar (F05), project sidebar (F10), cycle header (F11), customer overview (F14), MemberPanel (F02), ArticleMetaPanel (F13), release header (F11) | F02, F05, F10, F11, F13, F14, F15 (7) |
| FE-X14 | `CommentThread` | list + `Composer` 5.28 + reactions + resolve + visibility toggle (internal/public) + edit/delete/undo | CommentsTab (F05), CommentsPanel (F12), UpdatesTab compose (F10), desk reply composer (F16), ReviewNoteTab (F11), ArticleFeedback (F13, light) | F05, F10, F11, F12, F13, F16 (6) |
| FE-X15 | `CommandSource` bundle | each feature exports `{commands[], sources[]}` into the command menu and settings search (F26 `command/sources`); no feature edits the menu | F07 providers, F08 action registry, F21 entries, F26, F03 settings search, F09 nav | all 25 UI features (via FE-R04) |

#### A.1.4 Page templates (T)

All templates provide: route + lazy chunk, `StateBoundary`, `NoticeStack`, breadcrumbs, title + actions slot, keyboard scope registration, responsive collapse, URL state, i18n namespace, permission/entitlement gate in **one** `access: {atom, entitlement}` prop (so no page hand-writes forbidden/locked views).

| ID | Template | Slots / spec | Built from | Pages that use it (count in A.3) |
|---|---|---|---|---|
| FE-T01 | `ListPage` | `entity`, `columns`, `filters`, `rowActions`, `bulkActions`, `createAction`, `emptyState`, `detail: peek|route|drawer` | DataTable + FilterBar + NoticeStack + FormDialog/ConfirmDialog | 31 |
| FE-T02 | `DetailPage` | `header` (EntityHeader), `tabs[]` (lazy), `sidebar` (PropertyPanel), `peek` mode, deep-link tab | Tabs + PropertyPanel + ActivityFeed + CommentThread | 14 |
| FE-T03 | `SettingsPage` | `sections[]` of SettingsPanel keys or custom blocks, sticky save bar or DraftPublishKit when `draft: domain`, source/inherit badges, search index entries | SettingRow + DraftPublishKit + UsageMeter | 26 |
| FE-T04 | `MatrixEditorPage` | `rows`, `columns`, `cells`, `states`, `draft: domain`, side panel | MatrixEditor | 5 |
| FE-T05 | `WizardPage` | `steps[]`, route per step, job result | Wizard | 6 |
| FE-T06 | `DashboardPage` | `layout`, `widgets` (WidgetRegistry), global filter bar, refresh/TV/share/schedule | StatTile + ChartCard + FilterBar + ShareDialog + ScheduleEditor | 4 (F23 list, viewer, shared page, TV) + F09 Home + F17 customer centre widgets = 6 |
| FE-T07 | `EditorPage` | canvas slot + header + side panels + DraftPublishKit | RichTextField / rule step list / workflow graph; used where the main body is an editor | 10 |
| FE-T08 | `PortalPage` | customer/public chrome via Surface, simplified nav, branding | `SurfaceProvider('customer'|'public')` + the same ListPage/DetailPage | 9 |

#### A.1.5 Registries (R): the config-driven layer

Each registry is a map `key -> descriptor`, contributed per feature from a file `src/features/<f>/registry/<kind>.js` and aggregated by the generator (C.4). Server-owned registries are fetched once and cached by epoch (F07 `GET /v1/filters/registry`, F03 `setting_defs`, F18 `/rules/registry`, F23 widget registry, F26 `shortcuts.json`).

| ID | Registry | Descriptor | Drives |
|---|---|---|---|
| FE-R01 | `FieldRegistry` | `{key, type, label, cell, editor, filterOps, sortable, groupable, picker, i18n}` for built-in + custom fields; server merges custom fields (F06) | DataTable cells, PropertyPanel, FilterBar, CSV mapper, SchemaForm, F23 FilterAstEditor |
| FE-R02 | `ColumnRegistry` | `{id, field, width, align, render, hideBelow, requires}`; F08 `display/columns.ts` generalised to all entities | DataTable, F08 column picker |
| FE-R03 | `FilterFieldRegistry` | server `GET /v1/filters/registry?entity=` (F07 owns; F04 U17, F10, F14 register) | FilterBar, QueryEditor |
| FE-R04 | `ActionRegistry` | `{id, labelKey, icon, atom, entitlement, shortcut, enabled(ctx), run(ctx), confirm?}` (F08 9.9, F26 command menu) | row menus, bulk bars, context menus, command menu, toolbar buttons |
| FE-R05 | `EntityKindRegistry` | `{kind, fetch(search,scope), byId, icon, renderOption, renderChip, searchFields}`: **the thing that makes 28 pickers one component** | EntityPicker, mentions, chips in rich text, FilterBar value editors |
| FE-R06 | `EventRendererRegistry` | `{eventType -> {summaryKey, params, icon, link}}` (events catalogue as key) | ActivityFeed, notifications list (F17), audit table summary, webhook sample titles |
| FE-R07 | `EnumRegistry` | `{enum -> value -> {labelKey, tone, icon, helpKey}}` (health, audience, rule status, email status, hook status, SLA state, ...) | EnumBadge, FilterBar enum editors, charts legends |
| FE-R08 | `NoticeRegistry` | see FE-C10 | NoticeStack |
| FE-R09 | `AdminMenuRegistry` | `{group, id, route, atom, entitlement, labelKey, searchTerms}` (replaces hand-written `ui/admin.md` menu and F03 `AdminSettingsLayout` filtering) | settings layout, settings search, locked item rendering |
| FE-R10 | `SettingsRegistry` (server) | `setting_defs` (F03) with `x-ui` hints (control, group, order, helpKey, dependsOn) | SettingsPanel, SchemaForm, settings search |
| FE-R11 | `WidgetRegistry` | `{type, configSchema, dataSource, render, sizes}` (F23 8.4 server + UI twin) | DashboardPage, AddWidgetPanel, Home widgets (F09) |
| FE-R12 | `ProviderDescriptorRegistry` | `{key, category, configSchema (JSON Schema + x-ui), secrets[], capabilities, steps[], webhookInfo, docsUrl}` (F20-U03 "adapter descriptor", extended) | ProviderConnect, F16/F24/F14/F21/F25 provider pages |
| FE-R13 | `PageSpecRegistry` | JSON `PageSpec` (A.2) for declarative admin pages | ListPage/SettingsPage/DetailPage renderers |

Counts: hooks 8, composites 25, patterns 15, templates 8, registries 13 = **69 new shared FE blocks** (plus 40 existing design-system components that must be used, not rebuilt).

### A.2 Config-driven UI proposal

Idea: an admin page that is "a table of things with create/edit/delete and a few settings" is described by a `PageSpec` JSON that a generic renderer (`FE-T01/T03 + FE-R13`) turns into the screen. Hand-built screens remain for the ten genuinely custom surfaces (A.4). Spec is data, validated by JSON Schema in CI, and carries all strings as i18n keys.

```jsonc
// src/features/admin-webhooks/pages/webhooks.page.json   (aggregated into PageSpecRegistry)
{
  "id": "admin.webhooks", "template": "ListPage", "route": "/settings/webhooks",
  "access": { "atom": "webhook.read", "entitlement": "webhooks" },
  "i18n": "admin.integrations",
  "entity": { "kind": "webhook", "endpoint": "/v1/webhooks", "idField": "id",
              "order": ["created_at desc"], "keyset": true },
  "columns": [ "name", "url", {"id":"state","enum":"hook_status"}, "last_delivery_at", "failure_rate" ],
  "filters": [ "state", "team_id" ],
  "rowActions": [ "webhook.edit", "webhook.test", "webhook.rotate_secret", "webhook.disable", "webhook.delete" ],
  "createAction": { "id": "webhook.create", "form": "webhook.form" },
  "detail": { "mode": "drawer", "tabs": [ { "id": "deliveries", "pattern": "RunHistory", "source": "/v1/webhooks/{id}/deliveries" }, { "id": "settings", "pattern": "SchemaForm", "schema": "webhook.form" } ] },
  "notices": [ "auto_disabled", "rate_limited" ],
  "empty": { "key": "webhook.empty", "cta": "webhook.create" }
}
```

```jsonc
// settings page example (source/inherit badges, locks, draft/publish come from the template)
{ "id": "admin.team.triage", "template": "SettingsPage", "route": "/settings/teams/:key/triage",
  "access": { "atom": "team.settings.triage.edit" },
  "scope": "team", "draft": null,
  "sections": [ { "titleKey": "triage.section.workflow", "keys": ["triage.enabled","triage.default_status","triage.sla_hint"] },
                { "titleKey": "triage.section.decline", "keys": ["triage.decline_template","triage.notify_requester"] } ] }
```

Action, column, field, picker and badge references above are **ids into registries**, so a feature contributes: one `*.page.json`, one `registry/*.js` per kind, and only the screens that are custom. Renderer contract:

| Concern | Provided by the template, never by a page |
|---|---|
| Loading/empty/error/forbidden/offline/locked | StateBoundary |
| Create/edit forms | FormDialog from `form` schemas (server JSON Schema where it exists: `contract/*.yaml` request bodies; the generator extracts `x-ui`) |
| Pagination | keyset `first/after` through one `useKeysetQuery` |
| Bulk/row actions, confirm, undo | ActionRegistry + ConfirmDialog |
| URL state, saved filters | useUrlState + FilterBar |
| Keyboard | list roving focus, `X` select, `Enter` open (design-system 4.5), registered per template |
| a11y/Shadow DOM | inherited from kit components |
| Customer vs staff | `surface` + `access` |

Escape hatches: `"render": {"component": "X"}` for a cell or tab, `"slot"` names on templates. A page that needs more than 2 escape hatches is a hand-built page, not a spec.

### A.3 Page inventory -> template mapping (from `ui/admin*.md`, `13-ui-pages-inventory.md`, and F-doc section 9 page lists)

"Spec" = can be fully expressed as `PageSpec` (estimate, based on component lists; **(verify)** per page when implementing).

| Template | Pages (feature) | n | Spec |
|---|---|---|---|
| ListPage | Members, Invitations, Groups, Organisations, Customer people (F02); Teams list (F03); Workflows, Issue types, Field catalogue (F06); Triage queue (F09); Projects, Project templates (F10); Cycles, Releases (F11); Docs trash (F12); KB articles, Categories, Feedback inbox (F13); Customers, Requests (F14); SLA policies, Calendars (F15); Queues/macros/canned/CSAT (F16, 4); Rules, Run history (F18); Webhooks, API keys, Applications (F19); Integrations, Repo links (F20); Import history, Sync connectors, Exports (F21, 3); Audit log (F22); Dashboards (F23) | 31 | 24 spec, 7 partly custom (Triage queue, KB articles, Projects, Cycles, Releases, Customers, Audit) |
| SettingsPage | Workspace General, Terminology, Regional, Branding, Domains, Workspace security, Danger (F03, 7); Team tabs (F03, ~8); Realms, Security & access (F01, 2); Triage settings (F09); Notification defaults (F17); Translation providers/privacy/scope (F24, 3); Retention (F22); Usage & limits, Billing (F25, 2) | 26 | 21 spec |
| MatrixEditorPage | Roles x permissions (F02), Field configuration (F06), Plans x entitlements (F25 console), Notification prefs (F17), Transition matrix (F06) | 5 | 3 spec |
| WizardPage | Import wizard (F21), Sync connector wizard (F21), Git connect (F20), Chat connect (F20), Blueprint apply (F03), CRM connect (F14) | 6 | 4 spec |
| DashboardPage | Dashboards viewer, shared page, TV (F23); Home (F09); Customer centre (F17) | 6 | 0 (registry-driven but custom layout) |
| DetailPage | Customer, Project, Cycle, Release, Member panel, Realm drawer, Article (reader), Issue full page, Rule run detail, Integration detail, Team settings shell, Document page | 14 | 3 spec |
| EditorPage | Workflow editor, Rule editor, SLA policy editor, Calendar editor, Article editor, Document editor, Release notes editor, Field editor, Blueprint editor, Template editor | 10 | 2 spec |
| PortalPage | Customer portal home/tickets/ticket/KB/roadmap/release notes, public KB site (server-rendered, separate), notification centre | 9 | 5 spec |

Totals: about 107 page instances, about 62 expected to be pure specs (about 58 percent). Hand-built list in A.4.

### A.4 What stays hand-built (do not try to generalise)

Issue list/board rendering core (F08 virtualised rendering and DnD semantics), issue detail rich sections (F05), collaborative editor client (F12-U20), roadmap timeline and graph (F10 U-F10-24/23), workflow/rule/step canvas editors (F06-20/21, F18-22), dashboard grid editor (F23), shell and sync engine (F26), SLA countdown rendering (F15 SlaCountdown stays; it is a leaf used through EnumRegistry/cell renderers), public KB site templates (F13, server-rendered).

### A.5 Frontend duplication/inconsistency list found

| # | Finding | Evidence | Resolution |
|---|---|---|---|
| FD-1 | 28 per-entity pickers, each specced separately | names in section 9 of F02, F04, F06, F07, F08, F10, F11, F13, F14, F15, F16, F17, F18, F20, F22, F23 | FE-C01 + FE-R05 |
| FD-2 | 18 domain tables re-specified (columns, selection, keyset, empty) | `*Table`, `*List` in section 9 of 17 features | FE-C03 + FE-R02 |
| FD-3 | 14 banner components | `*Banner` list in A.1.2 | FE-C10 |
| FD-4 | 13 badge components | `*Badge`, `LockChip`, `SlaStatePill` | FE-C09 |
| FD-5 | Draft/publish UI specced 5 times: F03 DraftBar, F02-27/28, F06-28, F15-U27 (own draft slice `slaDraft` in `sessionStorage`), F18-23 | F03 9.2, F15 9.5, F02 units | FE-X01 + FE-H05; F15 drops its own slice |
| FD-6 | Version history + diff specced 9 times | `VersionHistory`, `VersionHistoryDrawer`, `VersionsDrawer`, `VersionDrawer`, `HistoryDrawer`, `DescriptionHistoryDrawer`, `ViewVersionsPanel`, `DiffView`, `DiffViewer`, `VersionDiffView` | FE-X02 over design-system 5.36 |
| FD-7 | Matrix editors do not use design-system 5.34 | grep count 0 in F02, F06, F25, F17 | FE-X11 |
| FD-8 | Secret shown-once dialogs 5 variants | `SecretOnceDialog`, `KeyRevealDialog`, `SecretRevealDialog`, `RecoveryCodesDialog`, `RotatePanel` | FE-C13 |
| FD-9 | Share UIs 6 variants | `ShareDialog` (F02, F23), `ShareViewDialog`, `ShareRoadmapDialog`, `ShareWithCompanyMenu`, release link, doc share | FE-X03 |
| FD-10 | Wizards 7 variants, each its own stepper | F03, F20 (2), F21 (2), F14, F02 | FE-X07 |
| FD-11 | Usage meters 6 names (`UsageMeter`, `MeterRow`, `MeterList`, `SeatMeter`, `ApiUsagePanel`, `UsageDrawer`) | F18, F25, F02, F19, F06 | FE-C11 |
| FD-12 | Language/tooling conflict: design-system section 7 "no TypeScript, JS + JSDoc"; F03 units list `*.tsx`, F06 `fold.ts`, F08 `display/columns.ts`, F10 `GraphTab.tsx`, F12 `*.ts`, F25 TS signatures | unit tables | one rule: `.jsx/.js` + JSDoc (design-system wins); component names and signatures in feature docs are treated as pseudo-TS |
| FD-13 | Two filter-bar implementations implied: F07 FilterBar vs F22 AuditFilterBar vs F13 ArticleListFilters vs F16 QueueViewTabs | section 9 lists | FE-C04 |
| FD-14 | Component library location ambiguity: F03 `src/features/settings-kit`, `config-drafts`; F12 `src/shared/editor`; F21 "UI foundation: shared components" (F21-U23); KB-19 "shared pieces"; F15 `sla` shared | unit tables | everything cross-feature moves to `src/ui-kit/{composites,patterns,templates}`; features keep only domain leaves |
| FD-15 | Explain/trace UIs 6 variants | F02, F18, F15, F06, F22, F24 | FE-X06 |
| FD-16 | Customer-vs-staff variants implemented as separate components (`GateDialogCustomer`, `CustomerSlaDue`, customer shell in F14, portal in F16/F17) | F14 9.3, F06/F14 | FE-H06 Surface |

---

## Part B. Backend

### B.1 Shared package inventory

Home: `internal/platform/<pkg>`. Status column: **F00** = already a F00 unit, **partial** = exists in F00 but incomplete or duplicated elsewhere, **new** = proposed.
Notation: `BE-nn`. "Needed by" counts features whose section 8 or unit list implements or consumes it.

| ID | Package (API sketch) | Responsibility | Needed by (n) | Status / home unit |
|---|---|---|---|---|
| BE-01 | `crud` : `crud.Resource[T]{Table, Cols, Atoms, Events, Entitlement, Version, Validate}` -> `Get/Create/Patch/Delete/Restore` handlers, each doing: authz -> `WithTx` -> `expected_version` CAS -> row write -> `events.Unit.Emit` -> audit -> `Idempotency-Key` honoured -> sparse fields | the "generic CRUD scaffold" for the roughly 120 plain entities (webhooks, API keys, groups, labels, milestones, canned responses, calendars, holidays, glossaries, routes, templates, ...) | 20+ (F02, F03, F06, F10, F11, F13, F14, F15, F16, F18, F19, F20, F22, F23, F24, F25, ...) | **new** (SB-04) |
| BE-02 | `listquery` : `listquery.Endpoint{Entity, Filters (FilterFieldRegistry), Orders (registry), Visibility (visibility.Composer), Fields (sparse), Count}`; internals = F07 `Compile`, `CompileOrder`, `Keyset`, cursor codec, `Page[T]` | generic list endpoint with filter AST + keyset + visibility predicate + sparse fields + `include=` | F07, F04, F10, F14, F02, F13, F16, F18, F19, F20, F21, F22, F23, F24, F25 (15) | **partial** (F00 `router/page.go`, `cursor.go`; F07-U04/U06 hold the real code) -> SB-03 |
| BE-03 | `versioning` : `versioning.CAS(tx, table, id, expected)`, `ETag(row)`, per-field etag for rich text (F05) | optimistic concurrency, 409 body with current object | all 28 | **F00** (U17 `versioning/check.go`), extend |
| BE-04 | `config` drafts/publish engine (F00-U21) with domain plug-in `Domain{Snapshot,Validate,Apply,EntitlementKey}` | one engine for Workflow, Fields, Roles matrix, Rules, Blueprints, SLA policies, Terminology | F03, F06, F02, F18, F15, F10 templates (6) | **F00** (U21); F03-07 duplicates it (D-2) |
| BE-05 | `settings` resolver + registry sync (F00-U20) | scope chain, locks, `inherit_group`, epochs | F03 and every feature with a registry (F05, F09, F10, F11, F13, F14, F15, F16, F17, F18, F23, F24, F26) (14) | **F00** (U20); F03-04/05 duplicates (D-3) |
| BE-06 | `visibility` composer + layer providers (F00-U11); provider registration per entity via `entities.yaml` | one visibility predicate builder (internal/customer/L1b security level/L1c org grants/L3 permission) | F04, F05, F07, F10, F13, F14, F17, F19, F22, F23, F24 (11) | **F00** (U11); F13 KB-04 duplicates (D-4) |
| BE-07 | `authz` + `router/mw_auth` + `x-permission` route metadata | permission middleware | all | **F00** (U10, U09) |
| BE-08 | `entitlements` + `usage` + `quota` : `quota.Check(ctx, key, delta)` returning typed `limit_reached` (402) with `lockMode` | entitlement/quota guard | F25, F02 (seats), F18 (quota meter), F19 (limits), F21 (limits), F23, F10, F13, F24, F15, F03 (11) | **F00** (U18); F25-U03/U04 duplicates (D-5); `quota.Check` **new** |
| BE-09 | `events` : `Unit`, outbox, `EmitDetached`, change_log, sync id | outbox emitter | all | **F00** (U12, U40) |
| BE-10 | `jobs`, `scheduler`, `claim` : `claim.Due(table, dueCol, limit, lease)` generic `FOR UPDATE SKIP LOCKED` claimer; `jobs.Register(kind, handler, retryPolicy)` | job runner and due-row ticks | all with ticks: F10, F11, F13, F14, F16, F17, F18, F19, F21, F23, F25 (11 repeat the claim SQL) | **F00** (U14, U16); `claim` **new** (SB-09) |
| BE-11 | `notify` : `notify.Send(tx, Notification{Type, Recipients|Resolver, Params, Channels, Dedupe})`, `notify.Resolver` registry; F17 recipients + prefs + dispatch behind it | notification fan-out for every system message | F17 (owner), F02 (invites), F09 (decline), F11 (announce), F13, F15 (SLA warnings), F16 (CSAT, desk), F18 (notify action), F20 (chat routes), F21 (export ready), F23 (reports), F25 (limits) (12) | F17-U03/U04/U09 exist; public `notify.Send` facade **new** |
| BE-12 | `grants` : `grants.Engine{Target, GranteeKind (user/group/team/org/customer/email/link), Level, ExpiresAt, Revoke, Audit}`; link tokens = 32 random bytes, sha256 at rest, shown once, tick-expiry, 404 on invalid | share-grant engine: issue_shares, org_grants, share_links (view, roadmap, release, doc, dashboard/TV), saved-view shares, invitation shares | F02, F07, F10, F11, F12, F14, F23 (7) | **new** (SB-10) |
| BE-13 | `retention` : `retention.Register(Target{Table, AgeCol, PurgeFn, SupportsImportance, Batch, Partitioned})` + `purge.Batched(tx, sql, batch, pause)` + metrics | retention/importance purge engine; every purge job becomes a registered target | F22 (owner), F04, F05, F10, F11, F12, F13, F16, F17, F18, F19, F21, F24, F25 (14) | F22-U-9/U-10/U-11 exist (4 targets); generalise (SB-11) |
| BE-14 | `transfer` : `export.Stream(ctx, Source, Encoder, Sink)`, encoders CSV (RFC 4180, formula neutralisation, BOM option), NDJSON, JSON, zip; `csvin.Detect/Read` (encoding, delimiter, headers); presigned download; expiry | import/export streaming | F21 (owner), F02, F10, F14, F15, F22, F23, F24 (8) | F21-U20 has encoders; promote (SB-12) |
| BE-15 | `richtext` : schema_v1, `Validate`, `Normalize`, `ToText/ToHTML(profile)/ToMarkdown/FromMarkdown`, `Extract` mentions/links/files, `Segments` (protect/restore tokens for translation), `Diff` | rich-text pipeline | F05 (owner), F12, F13, F16, F21 (adf, markdown), F24 (segments), F11 (notes), F10 (updates), F17 (summaries) (9) | F05-U? owns; F13 KB-03 and F12 add pieces; F24-U03/U04 own segmenter |
| BE-16 | `ratelimit` : inbound `Limiter.Admit/Settle`; generic `ratelimit.Take(ctx, key, n, per)` for feature-level caps; outbound `Governor` (BE-21) | rate limiter | F00 (owner), F19, F17, F20, F21, F16, F01 (7) | **F00** (U19); F19-02/03 duplicates (D-1); `Take` **missing** |
| BE-17 | `apperr` + contract `Problem` + `contract/_shared.yaml` | error mapping and shared OpenAPI components (Problem, Page, ListParams, headers) | all 28 contracts | **F00** (U02, U04); contracts copy the Problem enum (D-12) |
| BE-18 | `ids`: UUIDv7, `fracindex`, `keys.Resolve` (issue/project/customer/doc identifiers, aliases, redirects) | ID/key resolver + fractional index | F04 (keys), F07, F16, F20, F21, F28, F08 (sortkey), F12, F10 (8) | fracindex **F00** (U01); keys F04-U04; `sortkey` F08 duplicates (D-8) |
| BE-19 | `history` : `audit.Record` (F22 chain), `versions.Store` (generic `*_versions` table access: append, list, get, diff, restore, prune) and `events.Unit` audit hook | history/audit recorder | F22 (audit), F03 (config_versions), F07 (saved_view_versions), F12 (doc versions), F13 (kb_article_versions), F11 (notes), F18 (rule versions), F05 (issue_events grouping), F10 (updates) (9) | audit **F22-U-?**; `versions.Store` **new** |
| BE-20 | `sign` : `sign.Token{kid, exp, claims}` (HMAC/ed25519 with key ring, rotation), `sign.Webhook(secret, body, ts)`, `inbound.Verify(provider, req)` with replay window + dedupe via idempotency | webhook signer, ticket/cursor/impact-token minting, provider signature verification | F19, F07 (cursor), F12 (ticket), F21 (impact token, Linear/Jira signature), F16 (SNS/SendGrid/Mailgun), F20 (GitHub/GitLab/Bitbucket/Slack/Teams), F25 (Stripe), F28 (SDK verifies), F01 (tokens) (9) | **new** (SB-06); F19-06 has signer |
| BE-21 | `adapters/provider` : `Descriptor{Key, Category, ConfigSchema, Secrets, Capabilities}`, `Registry`, `Instance` (`Test`, `Connect`, `Disconnect`), outbound `Client` (BE-25), breaker, `Governor`, webhook edge, health | provider adapter framework for Git/Slack/Teams/email/CRM/translators/billing/import sources/SIEM | F20 (owner of descriptor), F14 (CRM), F16 (email), F17 (push/chat), F21 (sources/sync), F22 (SIEM sinks), F24 (translators), F25 (billing), F19 (outbound webhooks), F01 (SSO providers) (10) | F20-U03 is the seed; F20-U37 already says "framework reuse"; promote (SB-08) |
| BE-22 | `secrets` : `Seal/Open(ctx, ws, purpose, plaintext)` envelope KMS (DEK per record), rotate, rewrap, `Redacted` type; per-workspace derived keys for HMAC | secrets/KMS wrapper | F20 (Vault), F24, F19, F16, F14, F23 (BI), F25 (licence), F01, F07 (cursor key) (9) | **missing in F00**: F01 and F24 consume `secrets.Seal` which only F20-U04 implements (D-9); promote (SB-05) |
| BE-23 | `timecal` : `Cron/Interval/Relative` next-fire with tz+DST rules, `Calendar` (business hours, holidays, DST-safe `Advance/Work`), `Window` (quiet hours, digest), `Period` (month/day buckets), `Duration` ISO | time/calendar arithmetic | F15 (owner of clock), F18, F23, F21, F17 (quiet hours, digest), F10/F11 (cycle/roadmap dates, auto-create), F13 (scheduled publish), F14 (undo days, health) (8) | F15-U02/U03 clock is SLA-only; cron lives separately in F18/F23 (D-10); promote (SB-07) |
| BE-24 | `rollup` : `rollup.Counter{Event->delta fn, Table, Key}`, buffered upsert (`bufwrite.Batcher`: size/time/shutdown flush), reconcile job, daily snapshot | counters/rollups/usage buffers | F10, F11, F14, F23, F13 (stats), F04 (team counters), F25 (meter), F00 (usage, ratelimit), F19 (last_used batching) (9) | partial (F00 usage buffer; each feature writes its own consumer) (D-11) |
| BE-25 | `outbound` : SSRF-safe `http.Client` (private-range block, DNS pin, size caps, TLS only, timeouts), retry/backoff with jitter, per-host `Governor` | outbound HTTP | F19, F20, F21, F24, F14, F25, F16, F18 (webhook.call action), F23 (renderer fetch), F07? (8) | F19-06 `ssrf.go`, F24 own, F21 Governor, F14-U40 wrapper (D-6) |
| BE-26 | `merge` : `merge.Registry` (each module registers `Preview/Apply/Undo(source,target)`), job with undo window, tombstone redirects | entity merge | F02 (member), F14 (customer), F16/F04 (issue), F03 teams (reparent/merge) (4) | F02-21 registry exists; F14 has own job; unify (SB-13) |
| BE-27 | `syncprov` : `syncprov.Entity{Table, Cols, Visibility, Tombstone, Lite/Full, Scope}` generating the F17/F26 bootstrap+delta provider | sync provider scaffold | F02-38, F03-34, F04-U33, F05-U28, F06-31, F07-U31, F10-29, F11-31, F14 U-33/U-?, F17-U15, F20-U33, F09 (12 units today each hand-write one) | **new** (SB-14) |
| BE-28 | `diff` : JSON (RFC 6902 with id-keyed arrays), text/words/blocks, richtext block diff, `Checksum` (RFC 8785) | diff engine | F03 (jsondiff), F00 (evanphx), F12 (`internal/docs/diff`), F13 (`richtext/diff.go`), F05 (history), F22 (before/after), F11 (notes) (7) | duplicated (D-7); promote (SB-02) |
| BE-29 | `testkit/suites` : parameterised tenant-isolation, IDOR, injection (filter/cursor/sort), visibility matrix, contract examples, pseudo-locale, derived from the route table | shared security/contract test suites | every feature has its own "contract tests" + "security tests" unit (about 55 units) | F00-U27/U29 provide harness; per-feature units shrink to fixtures |
| BE-30 | `files` : presign/complete/download/scan/purge; `files.Put(ctx, purpose, bytes)` | blob service | F05 (owner), F02, F03, F13, F21, F23, F16, F12 (8) | F05-U05 owns; ok, ensure single API |

**30 shared backend blocks**: 11 are already F00 units (BE-03 to BE-10, BE-16, BE-17, BE-29 harness) but need extension or are duplicated elsewhere; 8 exist inside a feature doc and must be promoted to `platform/` (BE-02, 11, 13, 14, 15, 19-audit, 21, 30); 11 are new (BE-01, 12, 19-versions, 20, 22, 23, 24, 25, 26, 27, 28).

### B.2 Duplicates and inconsistencies found between F docs

"Winner" = the doc/unit whose design is kept; losers shrink to a call or registration.

| # | Topic | Doc A | Doc B (and C) | Difference / risk | Resolution |
|---|---|---|---|---|---|
| D-1 | Rate limiting | F00 8.10 / U19 `platform/ratelimit` (leaky bucket, `Admit/Settle`, flush 1 s or 25 req) | F19-02/03 `internal/ratelimit/{limiter,bucket,cost,config,headers,batcher}` (3 dims, plan multipliers 1/1/2/5/10, same leak math); F17 8.4 `platform.RateLimit.Take("notify:email:{user}",1,20/h)`; F20 `ratelimit.Take("route:..")`; F01-U19 integration | two implementations of the same limiter; `Take` is called by F17/F20 but F00 exposes no `Take` | F00 owns the limiter; F19-02/03 deleted, F19 keeps only `GET /v1/api/usage` + doc; add `Take` (BE-16) |
| D-2 | Draft/publish engine | F00 8.8 / U21 `platform/config` (`Domain` plug-in, evanphx/json-patch, RFC 8785 checksum, three-way rebase, `Applied`) | F03-07 `drafts/{service,publish,rebase,validate,versions,diff,adapters,store}` (id-keyed `jsondiff`, `ApplyEffects{Jobs}`, `PublishDirect`); F06-04/05 `workflow/draft`, `workflow/publish`; F02-12 matrix draft/validate/diff/impact/publish/versions/restore services; F18-08 rule `draft`/`publish`; F15 policy publish bar | three-plus engines; different diff representation; F03 `refs` registry (F03-33) is a gap in F00 (INTEGRATION-REPORT B3) | F00-U21 is the only engine; F03-07 becomes "domain adapters for teams/terminology/branding"; F06/F02/F18/F15 supply `Domain` implementations only |
| D-3 | Settings resolver | F00 8.7 / U20 (`settings.Load`, one map per `(workspace, settings_epoch)`, 60 s cache, drop on `setting.updated`) | F03-04/05 `settings/{resolver,cache,store,validate}`, `{service,lock,scopehooks}` (resolver code with `inherit_group` team-hop, epoch cache) | duplicate packages and two cache invalidation stories (60 s TTL vs epoch) | F00-U20 holds the code; merge F03 8.4 algorithm (inherit_group) into it; F03 keeps HTTP + scope hooks |
| D-4 | Visibility predicate | F00 8.4 / U11 `visibility/{composer,l1..l3,temp_join,override}` | F13 8.3 / KB-04 `kb/visibility/predicate.go` ("single implementation" for KB, 60 s cache per viewer class); F14 `VisibilityFilter` fragment (INTEGRATION-REPORT 22: two spellings); F10 share renderer clause; F19 8.3 payload projection; F23 8.6 hidden-count envelope | five visibility implementations; F13 claims to be the single one | KB, customers, shares register **providers** into the composer; payload projection and hidden-count are consumers of `composer.Explain` |
| D-5 | Entitlement + usage | F00-U18 `entitlements/{service,resolve,cache,alias}`, `usage/{meter,buffer,flush,thresholds}` | F25-U03 "Entitlement resolver and errors", F25-U04 "Usage meter, flush, thresholds" (8.2/8.3 pseudo-code; flush every 5 s/200 increments); F02-05 seats check; F18-10 quota meter; F19 `webhook.limit_reached`; F21 RULE-52 limits | same unit twice; different flush cadences (F00 5 s vs F25 5 s/200) | F25 keeps billing, plans, licence, UI; resolver/meter live in F00; per-feature caps call `quota.Check` |
| D-6 | Outbound HTTP safety and retry | F19-06 `webhooks/ssrf.go` (flag `webhooks.allow_private_targets`) | F24 8.7 own SSRF guard (flag `translation.allow_private_endpoints`) and retry 2 tries 250/800 ms; F21 `Governor` (retry <=12/<=6) and public path client (8.7); F14-U40 "Shared rate-limit + backoff client wrapper"; F20 | 4 retry policies, 3 SSRF flags, 2 wrappers | BE-25 `outbound`, one instance flag `outbound.allow_private_targets` plus per-integration override |
| D-7 | Diff | F03 8.7 RFC 6902 via `jsondiff` | F00 8.8 `evanphx/json-patch`; F12 8.7 `internal/docs/diff/{blocks,words}`; F13 KB-03 `richtext/diff.go` and KB-08; F05 description history; F22 JSON tree diff | 3 Go diff packages, 2 JSON-patch libs | BE-28, one library choice |
| D-8 | Fractional index | F00-U01 `fracindex.Between` | F08 8.2 `internal/sortkey` (alphabet, TS twin "byte-identical"); F12 "fractional sort keys"; F10/F09 ordering columns | two packages with possibly different alphabets: sort order incompatibility if both write `sort_key` | one package (F08 alphabet spec is the more precise) generated to TS |
| D-9 | Secrets/KMS | F00 8.12: secrets from SSM, "never from instance_config plaintext" (no `secrets` package in F00 layout) | F01 2 / F24 2 consume `secrets.Seal/Open` as "06/F3"; F20 8.2 `Vault.Seal` envelope (KMS DEK, AAD ws+id+type, cache 5 min); F07 per-workspace HMAC key "from the secrets store"; F19 secret handling; F23 BI credentials | consumed interface nobody in F00 provides; F20 provides a specialised variant | BE-22 promoted from F20-U04 into F00 layout |
| D-10 | Cron/schedule/DST | F18 8.8 `robfig/cron/v3` + tz, relative windows | F23 8.7 `cron.Next` + RULE 33 (min 60 min, DST gap/overlap rule); F21 export schedules (min 1 h, own `next_run_at` claim); F13 scheduled publish; F15 8.2 DST-aware calendar math; F17 quiet hours/digest windows | rules stated in several places (DST gap/overlap defined only in F23), min interval 60 min repeated | BE-23 `timecal`, F23 DST rule becomes the platform rule |
| D-11 | Counters/rollups | F10-U14 counters consumer + snapshots + reconcile | F11-07/12 rollups consumers; F14 8.5 demand counters; F23 8.3 rollup writers + watermarks (U9); F04 team counters; F13 stats buffer drain (KB-11); F19 batched `last_used`; F00 usage/ratelimit buffers | each repeats consume -> delta -> upsert -> reconcile | BE-24 |
| D-12 | Problem schema in contracts | `contract/platform.yaml#/components/schemas/Problem` (F00 4) | F16 contract line ~609, F20 ~620, F21 ~694 copy the error `code` enum inline | enum drift risk (new code added in one contract only) | all contracts `$ref` shared components (BE-17); generator fails on inline `code` enum |
| D-13 | Cursor format | F00 8.5: `base64url(json{v,k:[sort,id],o,dir,f:fnv64})`, "HMAC-less" | F07 8.5: `{v,o,d,fh,n,id}` + HMAC-SHA256 per workspace, max 512 bytes, relative-date `n` | two incompatible cursors; F07 additionally needs relative-date freeze | F07 superset becomes F00 `cursor.go` (signed, `n` optional) |
| D-14 | Keyset builder | F00 8.5 `Pagination.Keyset(columns...)` simple tuple compare | F07 8.5 `Keyset(o OrderSQL, c, dir)` with NULL phases and mixed directions; F02-07 "both order modes"; F14 8.2 list; F10 roadmap queries | the simple tuple compare is wrong for nullable/mixed orderings | F07 algorithm only |
| D-15 | Filter -> SQL compiler | F07 8.2 `Compile(ctx, Entity issue\|project\|customer, ...)` | F10-U07 "Filter compiler for project AST" (`filter_compile.go`); F10-U18 roadmap `filter_compile.go`; F14 8.9/U-13 customer filter compile + `filterCost` | F07 already supports project/customer entities; F10 builds a second compiler | F10-U07/U18 become registrations of project fields in FilterFieldRegistry |
| D-16 | Share tokens/links | F10 RULE-55..57 (32 bytes, sha256, shown once, default expiry 30 d, 404 on any failure, `tick-expiry`) | F07-U15 view share links; F11-16 release link; F12-U16 doc share links; F23-U15 dashboard/TV tokens; F02-14 issue shares; F02-40 org grants (own expiry job) | 5 implementations of one lifecycle; `share_link.*` event reuse noted in F12 addendum | BE-12 `grants` |
| D-17 | CSV writers/readers | F21-U20 encoders | F23 8.x RULE 32 (formula neutralisation, BOM option); F22-U-5; F02 (access review CSV, role export, formula neutralisation in security tests); F14 U-15 CSV adapter; F24-13 glossary CSV; F10 roadmap export; F15-U16 reports export | 7 CSV code paths; formula neutralisation tested in 3 features separately | BE-14 |
| D-18 | Retention/purge | F22 8.2/U-9..U-11: `retention_targets` seeds only `audit_log`, `notifications`, `files`, `email_messages` | purge logic hand-built in F04 (23 mentions), F05-U05, F11-18, F12 trash, F13, F16, F17-U11, F18-20, F19 deliveries, F21 `export.expire_files`, F24-17, F25 | one engine for 4 tables, bespoke code for about 10 more | BE-13; each feature registers a `Target` instead of writing a job |
| D-19 | Rich text owner/naming | F05 8.1 owns `internal/richtext` (`schema_v1.go`, `Normalize`) | F13 2 attributes `richtext.ToText/ToHTML/Validate` to "F07 rich text" (stale numbering); F13-KB-03 adds html/excerpt/diff there; F12 8 has `richtext/{validate,text}` under docs; F21 `richtext/adf.go`; F24-04 own extractor | ownership unclear, three entry points to validate | BE-15 single package, F05 owner, others add files via PR to it |
| D-20 | Idempotency API spelling | F00 `idem.Begin/Complete/Release` | F04 `idempotency.Begin(actor,key)`; F18 `idempotency.Claim(ctx,scope,key,ttl)`; F19/F25 `idempotency.Do(ctx,scope,key,ttl,fn)` | 3 call shapes for 2 semantics (route-level replay vs consumer-level dedupe) | F00 exposes exactly `Begin/Complete/Release` (HTTP) and `Do` (consumer); `Claim` becomes an alias in the alias table |
| D-21 | Provider adapter shapes | F20-U03 adapter registry + descriptor | F14 8.8 `crm.Connector{Key,Capabilities,FieldMap,Pull,Push,ParseWebhook}`; F24 8.7/U05 `providers` registry + chain + breaker; F16-U11 email provider adapters; F25-U06 billing provider interface; F21 source adapters (canonical item); F17 push/chat | 6 registries, 6 config/test/health shapes, 6 admin pages | BE-21 + FE-X08 |
| D-22 | Inbound webhook verification | F20 RULE-18 (GitHub, GitLab, Bitbucket, Slack, Teams) | F16 RULE-57 (SNS cert, SendGrid ECDSA, Mailgun HMAC); F21 RULE-41 (Linear, Jira HMAC, 60 s window); F25 8.7 Stripe; F18-15/F19-11 incoming webhooks; F28 RULE-19 | replay window 60 s repeated; dedupe scope strings differ (`ext:linear`) | BE-20 `inbound.Verify` |
| D-23 | HMAC/ticket minting | F07 cursor HMAC | F12 collab ticket (kid, exp 30 s); F21 `impact_token`; F01 signing keys (U05); F02 invitation token compare; F16 etc. | four ad-hoc key rings | BE-20 `sign.Token` with key ring |
| D-24 | Sync providers | each of F02, F03, F04, F05, F06, F07, F09?, F10, F11, F14, F17, F20 has its own "Sync provider for X" unit | same shape: scope, lite/full, visibility, tombstones | 12 hand-written providers | BE-27 |
| D-25 | Merge | F02-21 merge registry/preview/job | F14 8.6 merge job (undo_days, finalize), F16 `OnMerge/OnUndo`, F04 issue merge | undo window semantics repeated (F14 RULE-42) | BE-26 |
| D-26 | Notification delivery paths | F17 8.4 dispatch (email/slack/teams/push via queues `notify-*`) | F20 8.5 chat processing + channel routes with ledger/dedupe (RULE-32) and its own post path; F18-12 `notify` action; F11-16 announce; F16-U18 CSAT send | possible two Slack/Teams post paths (F17 `notify-slack` vs F20 channel route posting) **(verify)** | `notify.Send` (BE-11) chooses channel; F20 adapter provides `Post` only |
| D-27 | Issue key parsing | F04-U04 `keys.Resolve` | F16 RULE-44 regex + `team_key_alias`; F20 branch/PR key parsing; F21 `ResolveKey`; F28-U24 MCP resolver; SDK `identifiers` | 4 regex copies | `keys.Parse/Resolve` (BE-18) |
| D-28 | Matrix draft services | F02-12 role matrix services; F02-37 field matrix (`authz/fieldmatrix.go`) | F06-13 field config matrix API/cells/publish; INTEGRATION-REPORT 11 (B2: `authz.FieldMatrix` not provided) | two matrix computations of "field visible/editable by role" | one `fieldcfg` resolver (F06) feeding authz; F02-37 deleted |
| D-29 | Entity/permission lookups in tests | each feature has "Contract tests", "Security tests", "Seed" units (about 55 units) | identical harness code (tenant isolation, IDOR, injection corpora) | repeated | BE-29 |
| D-30 | Contract boilerplate | each F doc section 4 repeats list params, Page, headers, Problem | about 28 contracts x same fragments | spec size, drift | `contract/_shared.yaml` + `$ref` (BE-17) |

**30 duplicates/inconsistencies** (D-1..D-30) on the backend plus **16** frontend (FD-1..FD-16): **46 total**.

---

## Part C. Duplication rules, enforcement, migration

### C.1 Rules

1. **Rule of three, with a twist.** Second occurrence: copy but add `// DUP-CANDIDATE <block id>` and a ticket. Third occurrence: extract into `ui-kit` / `platform` **in the same PR**, and the PR migrates the first two. Exception: anything in the A.1 or B.1 catalogue is a shared block from day one; writing it locally is a review blocker even for the first occurrence.
2. **Shared first.** Before writing a handler, hook, dialog, table, or job, search the catalogue ids (this doc, `ui-kit/docs`, `platform/doc.go`). A feature doc section 8/9 must contain a **"Shared blocks used"** table (block id, config) and may only add a leaf when no block fits ("Leaf justification" line).
3. **Feature code is data + leaves.** A feature contributes: registry entries (`registry/*.js`, `internal/<m>/registry/*.yaml`), `PageSpec`s, `Domain`/`Target`/`Entity` implementations, and genuinely custom components. It never edits a shared file.
4. **One owner per block**, listed in CODEOWNERS. Changing a block's API requires its owner plus one consuming feature owner. Blocks are versioned by the generated registry schema, not by copies.
5. **No parallel versions.** A block with two implementations is a bug; fix by deleting the loser in the same PR that adds the better one.
6. **Registry files per feature, never barrel edits.** Aggregation is generated (C.4); a hand-edited barrel/registry fails CI.
7. **Contracts reference, never copy** (`$ref` shared components); generated types only.
8. **Tests share too**: security/contract suites are generated from the route table (BE-29); a feature adds fixtures, not test code.

### C.2 Enforcement: frontend

| Mechanism | Config |
|---|---|
| `jscpd` | `jscpd --min-tokens 70 --min-lines 8 --threshold 2 src/` (global ceiling 2 percent); **new-code gate** `jscpd --min-tokens 60 --threshold 0` on files changed in the PR (git diff list); ignore `__mocks__`, `*.stories.jsx`, generated; JSON reporter uploaded as CI artifact; fails build |
| ESLint `no-restricted-imports` | features may import only `@/ui-kit`, `@/platform`, their own folder, and other features' **`index.js` public barrel** (no deep imports); `ui-kit` never imports features |
| ESLint custom `dq/no-local-picker` | file in `features/**` whose default export name matches `/Picker$/` and which imports `Popover`/`Picker` primitives fails: use EntityPicker + `registry/entities.js` |
| ESLint custom `dq/no-local-table` | `features/**` importing `VirtualTable` directly fails (use DataTable); same for `Dialog` + `<form>` (use FormDialog), `Banner` (use NoticeStack), `window.confirm`/`alert` |
| ESLint custom `dq/registry-only` | `features/**/registry/*.js` must default-export a plain object validated by a JSON Schema; no side effects, no imports from other features |
| ESLint custom `dq/no-raw-fetch` | `fetch`/`XMLHttpRequest` outside `platform/http` |
| ESLint custom `dq/state-boundary` | a page component under `features/**/pages` must render through a template or `StateBoundary` (static check on the template import) |
| Size/small-file rule | existing design-system 7.3 limits stay; shared blocks get a budget row in `check-size.mjs` |
| Storybook/VRT | every shared block has a story per state; features need no stories for registry-driven pages (spec snapshot test instead) |
| PageSpec lint | `scripts/check-pagespec.mjs` validates specs vs JSON Schema, registry ids exist, i18n keys exist |

### C.3 Enforcement: backend

| Mechanism | Config |
|---|---|
| `dupl` via golangci-lint | `dupl: threshold: 100` tokens (about 15 lines); tests excluded at 150; gate on changed packages with `--new-from-rev=origin/main` set to 0 findings; allow-list file `tools/lint/dupl.allow` same rules as `smallfiles.allow` (reason, owner, must not grow) |
| `depguard` | `internal/<module>` may import `internal/platform/*` and other modules' `port` packages only; `net/http.Client`, `robfig/cron`, `crypto/hmac`, `encoding/csv`, `evanphx/json-patch`, `aws-sdk kms` imports allowed only inside their platform package |
| new lints in `tools/lint/` (same harness as smallfiles/authzlint) | `listlint` (a handler file containing `ORDER BY` + `LIMIT` outside `platform/listquery` or an `.sql` query registered as hot path), `cursorlint` (`base64` + JSON cursor construction outside `platform/listquery`), `purgelint` (`DELETE FROM ... WHERE ... < now()` in `jobs/` without `retention.Register`), `claimlint` (`FOR UPDATE SKIP LOCKED` outside `platform/claim` and `queue`), `signlint` (`hmac.New` outside `platform/sign`), `httplint` (outbound `http.Client{}`/`http.Get` outside `platform/outbound`), `contractlint` (inline `code:` enum in `contract/*.yaml`; `Problem` redefinition) |
| `rawsqllint`, `authzlint`, `visibilitylint` | unchanged; `visibilitylint` entities.yaml lists providers, forbids a second predicate composer package |
| Unit shape check | `internal/<module>/registry/*.yaml` validated by JSON Schema (`permissions`, `settings`, `events`, `retention_targets`, `rollups`, `syncprov`, `provider_descriptors`); F00-U41 generator extended |
| Code review checklist (PR template) | 1. Does a block in `reuse-architecture.md` cover this? Which? 2. Did I register instead of implement (Target/Domain/Entity/Descriptor)? 3. Any new `*_versions`, `*_shares`, `*_runs`, `*_history`, `next_run_at`, cursor, CSV, HMAC, outbound HTTP code? 4. Contract uses `$ref` shared components? 5. UI: page spec or template; no local picker/table/banner/dialog skeleton; 6. Tests: only fixtures added to generated suites? 7. jscpd/dupl report clean for the diff? |

### C.4 Registry files per feature, auto-aggregated

Already specified: F00-U41 (`tools/gen/registries`, backend) and F26-U09 (`scripts/gen-feature-registry.mjs`, UI barrel generation). Extend both:

| Side | Per-feature file | Aggregated output | Failure modes |
|---|---|---|---|
| API | `internal/<m>/registry/{permissions,settings,events,retention,rollups,syncprov,providers,jobs}.yaml` | `internal/gen/registries_gen.go` (F00-U41) | duplicate key across modules, unknown atom/event, schema violation |
| UI | `src/features/<f>/registry/{fields,columns,filters,actions,entities,events,enums,notices,widgets,admin-menu}.js` and `pages/*.page.json` | `src/features/index.generated.js` + `src/platform/registries/*.gen.js` (F26-U09) | duplicate id, missing i18n key, dangling registry reference |
| Both | `contract/<m>.yaml` | merged `openapi.yaml` + `contract/_shared.yaml` refs (F28 `tools/contract/merge`) | inline Problem enum, unknown `x-permission` |

### C.5 Migration path: unit -> shared block

Rule: a unit listed here keeps its ID and acceptance tests but its **files to create** shrink to "registration + leaf" and its **depends on** adds the shared unit (SB-xx from Part D). IDs use each doc's own prefix. "Delete" = remove unit; "Shrink" = reduce scope.

| Unit ID(s) | Today | Re-point to | Action |
|---|---|---|---|
| F19-02, F19-03 | own `internal/ratelimit` | BE-16 / F00-U19 | Delete core; keep `GET /v1/api/usage` handler only (F19-03 shrinks) |
| F01-U19 | rate limiting integration | BE-16 | Shrink to route annotations |
| F03-07 | draft/publish engine | BE-04 / F00-U21 | Shrink to domain adapters (teams, terminology, branding) |
| F03-04, F03-05 | settings resolver + write path | BE-05 / F00-U20 | Shrink: algorithm moved into F00-U20, F03 keeps HTTP (F03-06) and scope hooks |
| F03-33 | refs registry/remapper | BE-04 (F00 gap B3) | Move into `platform/config/refs` (SB-02) |
| F06-04, F06-05 | workflow draft/publish | BE-04 | Implement `config.Domain` only |
| F02-12, F02-36 | role matrix draft/publish services/handlers | BE-04 + BE-01 | `Domain` implementation + handlers generated |
| F02-37 | field access matrix | D-28 / F06-10,13 | Delete; consume `fieldcfg` |
| F18-08 | rule draft/publish service | BE-04 | `Domain` for rules |
| F15 (publish path, U-?), F15-U27 | policy draft/publish + own slice | BE-04 + FE-X01 | Use `config` drafts; drop `slaDraft` slice |
| F25-U03, F25-U04 | entitlement resolver, usage meter | BE-08 / F00-U18 | Delete core; keep plan data, `quota` hooks (F25-U37 issue cap uses `quota.Check`) |
| F02-05 | seats check | BE-08 | Shrink to a `quota` key `seats` |
| F18-10 | quota meter | BE-08 | Shrink to a `quota` key `rules` |
| KB-04 | KB visibility predicate | BE-06 / F00-U11 | Shrink to a provider registered for entity `kb_article` |
| F14 U-32 | customer visibility fragment provider | BE-06 | Keep (it is the provider), delete duplicate fragment API spelling |
| F07-U04, F07-U06 | compiler core, ordering+keyset+cursor | BE-02 | Move packages into `platform/listquery` (rename only); F07 keeps registry + HTTP |
| U-F10-07, U-F10-18 (filter parts) | project filter compiler | BE-02 / F07 Entity `project` | Delete; register project fields |
| F14 U-13 (customer filter compile) | customer filter | BE-02 | Register customer fields |
| F08 (sortkey, 8.2) | `internal/sortkey` + TS twin | BE-18 / F00-U01 | Merge algorithm into `fracindex`; TS twin generated |
| F20-U04 | Vault | BE-22 | Move to `platform/secrets`; F20 keeps integration-specific rotate/rewrap |
| F24-09 (secrets part), F19-06 (secret part), F01 (secrets.Seal consumer) | consumers | BE-22 | Depend on SB-05 |
| F19-06 | SSRF-safe sender, signing | BE-25 + BE-20 | Move ssrf/sign into platform; F19 keeps `sender` wiring |
| F24-07 (SSRF/retry), F21-U (Governor/public client), F14-U40 | own retry/SSRF/governor | BE-25 | Delete local; configure `outbound` |
| F24-05..08, F24-12 | provider registry/adapters/admin | BE-21 + FE-X08 | Keep adapters (leaves); registry/chain/breaker moved |
| F16-U11 | email provider adapters + webhooks | BE-21 + BE-20 | Keep adapters; signature verify via `inbound.Verify` |
| F25-U06, F25-U07 | billing provider interface, Stripe | BE-21 | Interface replaced by descriptor `category: billing` |
| F14 (CRM connector 8.8, U-41, U-42) | `crm.Connector` | BE-21 + FE-X08 | Keep CRM adapters; F20-U37 becomes the single framework unit |
| F20-U03 | adapter registry + descriptor | BE-21 | Promote (SB-08) |
| F21-U17 (sync adapters), F21-U10..U13,U31 (sources) | per-source adapters | BE-21, BE-25, BE-20 | Keep leaf code; governor/verify shared |
| F20 RULE-18, F21 RULE-41, F16 RULE-57, F25-U (Stripe webhook) | per-provider verify | BE-20 | `inbound.Verify` |
| F07-U15, F10 U-F10-19, F11-16, F12-U16, F23 U15 | share links/tokens | BE-12 | Shrink to `grants` target registration + renderer |
| F02-14, F02-40, F02-41, F02-42 | issue shares, org grants | BE-12 | Targets of the engine (org grants keep L1c visibility provider) |
| F22 U-9, U-10, U-11 | retention service/tick/importance | BE-13 | Generalise (SB-11) |
| F04-U11 (purge), F05-U05 (files purge), F11-18, F13 (retention jobs), F17-U11 (retention), F18-20 (purge), F19 (deliveries purge), F24-17 (cache purge), F21-U22 (expire) | bespoke purge jobs | BE-13 | Replace by `retention.Register` rows |
| F21-U20, F21-U21 | exporter core, workspace export | BE-14 | Promote encoders/streaming; F21 keeps entity-specific sources |
| F23 U14 (CSV), F22 U-5, F02-19 (CSV), F10-U18 (export), F15 U16 (export), F24-13 (CSV), F14 U-15 (CSV adapter), F02-09 (bulk CSV) | per-feature CSV | BE-14 | Use encoders/reader |
| F18-14, F23-U17, F21-U22 (schedules), F13 (publish schedule) | cron/schedule claim | BE-23 + BE-10 | `timecal.Next` + `claim.Due` |
| F15-U02, F15-U03 | clock (business hours) | BE-23 | Move to `platform/timecal`; F15 keeps SLA engine |
| F10-U-F10-14, F11-07, F11-12, F14 (demand 8.5), F23-U9, KB-11, F04 counters | counters consumers | BE-24 | Register `rollup.Counter` |
| F02-21, F14 (merge job), F16 (OnMerge) | merge | BE-26 | `merge.Registry` |
| F02-38, F03-34, F04-U33, F05-U28, F06-31, F07-U31, F10-29, F11-31, F14 U-33, F17-U15 (provider part), F20-U33 | sync providers | BE-27 | Entity descriptors |
| F12-U08, KB-03 (diff), KB-08, F05 (history diff) | diff services | BE-28 | One library |
| F13 KB-03 (richtext additions), F12 (richtext), F24-04, F21 (adf/markdown) | rich-text helpers | BE-15 | Add files to `internal/richtext` |
| F04-U04, F16 (key parsing), F20 (key parse), F28-U24 | key parsing | BE-18 | `keys.Parse` |
| F02-31/32, F03-29/30, F06-17, F10 U-F10-27, F11-19, F19-21/22, F21-U28, F24-25, KB-25 and other "Contract tests" and "Security tests" units | per-feature suites | BE-29 | Shrink to fixtures |
| F02-24..30, F03-22..27, F06-20..26, F09-16..22, F10 U-F10-20..26, F11-21..27, F13 KB-19..23, F14 UI units, F15 U22/U24, F16-U25, F18-21..25, F19-16..19, F20-26/27, F21-U24/26/27, F22 U-20/22, F23 U20/23, F24-21/22, F25 U18/21/22 | admin/work UI units | FE-T01..T08 + FE-C/X blocks | `files to create` becomes `PageSpec` + leaves; depends on SB-U* |
| F03-20, F03-21 | settings-kit, config-drafts kit | FE-C08, FE-H05, FE-X01 | Move into `ui-kit` (SB-U03, SB-U05) |
| F12-U17 | shared editor package | FE-C18 | Move into `ui-kit/composites/RichTextField` |
| F21-U23, KB-19, F15 U20 | feature-local "shared components" | FE-C/X | Delete, consume kit |
| F25 U18 lock components (9.3) | `EntitlementGate`, `LockedFeature` | FE-C12 | Move to ui-kit (SB-U06) |

### C.6 Expected effect (estimate, not measured)

Unit-count effect: about 55 "contract tests / security tests / seeds" units shrink to fixtures; about 30 backend units shrink or are deleted (rows above); about 60 UI units change from "build screens" to "write a spec + leaves". A reasonable planning assumption is 25 to 35 percent fewer lines of feature code outside the shared kit, at the cost of front-loading about 150 days of shared-block work (Part D) before Wave 1 feature units start. Treat as a hypothesis to re-measure after Wave 1 with jscpd and `cloc`.

---

## Part D. Build the shared blocks first (inserted after Wave 0)

Wave 0 (F00-U00..U32 plus U40/U41, F26 foundation, design-system primitives) stays as is. The units below become **Wave 0.5**, blocking Wave 1 feature units only where listed under "unblocks". Sizes use F00 convention: S <= half day, M <= 1 day, L <= 2 days of one focused session.

### D.1 Backend (SB = shared build)

| ID | Title | Block | Maps to existing unit | Size | Depends on | Unblocks (main consumers) |
|---|---|---|---|---|---|---|
| SB-01 | `contract/_shared.yaml` + generator `$ref` enforcement + `contractlint` | BE-17, BE-29 | F00-U04, F28 merge tool (extend) | S | F00-U04 | every contract unit |
| SB-02 | `platform/diff` + `config/refs` (reference registry/remapper) + drop duplicate JSON-patch lib | BE-28, BE-04 gap | F00-U21 (extend), F03-33 | M | F00-U21 | F03, F06, F02, F18, F12, F13 |
| SB-03 | `platform/listquery`: cursor (signed, relative-date `n`), `Keyset` with NULL phases, `Page`, ordering registry, filter `Compile/Validate/Evaluate` for entities, sparse fields | BE-02 | F00 `router/page.go`+`cursor.go` (rewrite), F07-U04, F07-U06 (move) | L | F00-U08, U11 | F07 and all list endpoints (F04, F10, F14, ...) |
| SB-04 | `platform/crud` scaffold (Resource[T], CAS, idempotency, events, audit, handlers generated from `x-crud` in contract) | BE-01 | new; F00-U17 (uses `versioning`) | L | SB-01, SB-03, F00-U12, U17 | about 20 features' simple entities |
| SB-05 | `platform/secrets` (Seal/Open, rotate, rewrap, derived HMAC keys) | BE-22 | F20-U04 (move) | M | F00-U05 | F01, F19, F20, F24, F07 |
| SB-06 | `platform/sign` (Token with key ring, webhook sign, `inbound.Verify` for GitHub/GitLab/Bitbucket/Slack/Teams/SNS/SendGrid/Mailgun/Linear/Jira/Stripe) | BE-20 | F19-06 (sign part), F12 tickets, F21 impact token | M | SB-05 | F19, F20, F21, F16, F25, F12 |
| SB-07 | `platform/timecal` (Cron/Interval/Relative + DST rules, Calendar/Advance/Work, windows, periods) | BE-23 | F15-U02, F15-U03 (move), F18-14 schedule core | M | F00-U01 | F15, F18, F23, F21, F17, F10, F11, F13 |
| SB-08 | `platform/adapters/provider` + `outbound` (SSRF, retry, governor, breaker, descriptor, test/health) | BE-21, BE-25 | F20-U03, F19-06 (ssrf), F21 Governor, F14-U40 | L | SB-05, SB-06 | F20, F16, F24, F14, F21, F25, F22 |
| SB-09 | `platform/claim` (Due claimer, lease) + `rollup`/`bufwrite` | BE-10, BE-24 | F00-U14, F00 usage buffer (reuse) | M | F00-U14 | F10, F11, F14, F23, F18, F21, F13, F17 |
| SB-10 | `platform/grants` (engine + link tokens + expiry tick + events/audit) | BE-12 | F02-14, F02-40 (core), F10 RULE-55..57 | L | SB-06, SB-09, F00-U12 | F02, F07, F10, F11, F12, F23 |
| SB-11 | `platform/retention` generalised (Register Target, `purge.Batched`, importance, preview) | BE-13 | F22 U-9, U-10, U-11 | M | SB-09 | F22 and about 10 purge jobs |
| SB-12 | `platform/transfer` (stream encoders CSV/NDJSON/zip, CSV reader detect, presigned download, expiry) | BE-14 | F21-U20 (encoders part) | M | F00-U05 | F21, F22, F23, F02, F14, F24, F15, F10 |
| SB-13 | `platform/merge` registry + job + undo window | BE-26 | F02-21 | S | F00-U14 | F02, F14, F16 |
| SB-14 | `platform/syncprov` scaffold | BE-27 | F17-U15 (contract), F26 adapters | M | F17-U14, F00-U12 | 12 sync-provider units |
| SB-15 | `platform/versions` generic `*_versions` store + `history` facade (audit hook) | BE-19 | F03-07 (versions part), F07 saved_view_versions, KB-08, F12-U07 | M | SB-02 | F03, F07, F12, F13, F18, F11 |
| SB-16 | `platform/notify` facade (`Send`, resolver registry, dedupe) over F17 | BE-11 | F17-U03, U04, U09 | M | F17-U03/U09 | F09, F11, F13, F15, F16, F18, F20, F21, F23, F25 |
| SB-17 | Lint pack: `listlint cursorlint purgelint claimlint signlint httplint contractlint` + dupl config + PR template | C.3 | F00-U25 (extend) | M | F00-U25 | enforcement for all |
| SB-18 | `richtext` consolidation (owner F05) + `keys.Parse`; add html/diff/segments entry points | BE-15, BE-18 | F05 richtext unit, F13 KB-03, F24-04, F04-U04 | M | F05 rich unit | F05, F12, F13, F16, F21, F24 |
| SB-19 | Security/contract suites generated from route table (tenant isolation, IDOR, injection, visibility matrix) | BE-29 | F00-U27, U29 (extend) | M | F00-U29 | all "contract/security" units |
| SB-20 | `quota.Check` + `ratelimit.Take` + idempotency alias table | BE-08, BE-16, D-20 | F00-U18, U19, U17 (extend) | S | F00-U17..U19 | F02, F17, F18, F19, F20, F21 |

Backend subtotal: 20 units: S x 3 (SB-01, 13, 20), M x 13 (SB-02, 05, 06, 07, 09, 11, 12, 14, 15, 16, 17, 18, 19), L x 4 (SB-03, 04, 08, 10). About 1.5 + 13 + 8 = 22.5 days of one focused session, about 10 days with 3 parallel sessions.

### D.2 Frontend (SB-U)

| ID | Title | Blocks | Maps to existing unit | Size | Depends on | Unblocks |
|---|---|---|---|---|---|---|
| SB-U01 | Registries runtime + generator (`registries/*.gen.js`, PageSpec schema + lint, EntityKind/Field/Column/Action/Enum/Notice registries) | FE-R01..R13 shells | F26-U09 (extend) | M | F26-U09 | all UI units |
| SB-U02 | Hooks: `useCan`, `useEntitlement`, `useSetting`, `useUrlState`, `useNowTicker`, `useJob`, `useSurface`, `useKeysetQuery` | FE-H01..H08 | F02-30 (`me_permissions` store), F26-U09, F25-U18 | M | SB-U01 | all UI units |
| SB-U03 | `StateBoundary`, `NoticeStack`, `EnumBadge`, `StatTile`, `CopyField`, `InlineEditable` | FE-C24, C10, C09, C16, C22, C25 | design-system 5.29/5.31 | M | SB-U01 | all |
| SB-U04 | `EntityPicker` + `TreePicker` + presets (principals, statuses, priorities, labels, teams, projects, customers, versions, templates, fields) | FE-C01, C02, R05 | F04-U22, F08-U11, F10-U20 pickers | L | SB-U01, design-system Picker | F04, F08, F10, F11, F14... |
| SB-U05 | `DataTable` + `ColumnRegistry` + `FilterBar` + `ListPage` template | FE-C03, C04, T01 | F07-U19 (FilterBar), F08-U16 (TableView) | L | SB-U02..U04 | all list pages (31) |
| SB-U06 | `FormDialog`, `ConfirmDialog`, `SchemaForm`, `ImpactPreview`, `SecretRevealDialog` | FE-C05, C06, C07, C14, C13 | F03-20 (settings-kit), F01 (SecretOnce), F19 Key reveal | L | SB-U01, SB-U02 | all dialogs |
| SB-U07 | Settings kit: `SettingRow`, `SettingsPanel`, `SourceBadge`, `LockToggle`, `SettingsPage` template + `AdminMenuRegistry` + settings search | FE-C08, T03, R09, R10 | F03-20, F03-22 | L | SB-U06 | 26 settings pages |
| SB-U08 | Draft kit: `useDraft`, `DraftPublishKit`, `VersionHistoryDrawer`, `DiffViewer` modes (config/table/richtext) | FE-H05, X01, X02 | F03-21, F06-28, F02-28, F15-U27 | L | SB-U06, design-system 5.36 | F02, F03, F06, F15, F18 |
| SB-U09 | `MatrixEditor` + `MatrixEditorPage` | FE-X11, T04 | F02-27, F06-25 (core), F25-U21 | M | SB-U08, design-system 5.34 | F02, F06, F17, F25, F15 |
| SB-U10 | `Wizard` + `WizardPage` + `TransferDialog` + `FileDropzone` + `ColumnMapper` + `JobProgress` | FE-X07, T05, X09, C20, C21 | F21-U23, F21-U24 (wizard shell), F03-27 | L | SB-U06 | F21, F20, F03, F02, F14, F24 |
| SB-U11 | `ProviderConnect` + `TestPanel` + `ProviderDescriptorRegistry` | FE-X08, C23, R12 | F20-U26, U27 (shell), F24-21 | M | SB-U06, SB-U10, SB-08 | F20, F16, F24, F14, F21, F25, F22 |
| SB-U12 | Locks: `EntitlementGate`, `LockedFeature`, `UpgradeBadge`, `UpgradeDialog`, `UsageMeter`, 402 interceptor | FE-C12, C11 | F25 U18 (9.3 portion) | M | SB-U02 | all gated pages |
| SB-U13 | `ShareDialog`, `RunHistory`, `TraceDrawer`, `ActivityFeed`, `CommentThread` | FE-X03..X06, X14 | F02-30, F07-U21, F18-24, F05-U22 | L | SB-U06 | F02, F07, F10, F11, F12, F18, F19, F20, F21, F23 |
| SB-U14 | `DetailPage`, `EditorPage`, `PortalPage`, `DashboardPage` templates + `PropertyPanel`/`EntityHeader` | FE-T02, T07, T08, T06, X13 | F26 shell, F05, F10, F14 | L | SB-U05, SB-U07 | detail/editor/portal pages |
| SB-U15 | `IssueCollection` host extracted from F08, `MergeFlow`, `SortableList`, `ChartCard`, `RichTextField`, `ScheduleEditor` | FE-X12, X10, C15, C17, C18, C19 | F08-U09..U16 (host), F12-U17, F11-25 | L | SB-U05 | F08, F09, F10, F11, F14, F16, F23, F12, F13 |
| SB-U16 | ESLint rule pack + jscpd config + PageSpec lint + PR template | C.2 | F26 dev tooling, design-system 7.3 | S | SB-U01 | enforcement |

Frontend subtotal: 16 units: S x 1, M x 5, L x 10 (about 0.5 + 5 + 20 = 25.5 days; the UI blocks are the long pole, so start SB-U01..U03 immediately after F26-U09).

### D.3 Ordering

```
Wave 0 (F00, F26-U09, design-system primitives)
  -> SB-01, SB-05, SB-07, SB-20, SB-U01 (parallel)
  -> SB-02, SB-03, SB-06, SB-09, SB-U02, SB-U03
  -> SB-04, SB-08, SB-10, SB-11, SB-12, SB-13, SB-14, SB-15, SB-16, SB-18, SB-19, SB-17,
     SB-U04, SB-U05, SB-U06
  -> SB-U07, SB-U08, SB-U09, SB-U10, SB-U11, SB-U12, SB-U13, SB-U14, SB-U15, SB-U16
Wave 1 feature units start per feature as soon as the blocks in "Unblocks" are done; F03/F06/F02 UI wait for SB-U07+U08, F07/F08 for SB-03+SB-U05.
```
Minimum viable subset if time is short (covers about 70 percent of the benefit by usage count): SB-03, SB-04, SB-09, SB-17, SB-20 on the backend and SB-U01..U06 on the frontend (list/settings/dialog/picker skeleton).

### D.4 Open decisions for the integrator

| ID | Question | Recommended default | Impact if wrong |
|---|---|---|---|
| D-reuse-1 | Where do SB units live: new "F-S Shared" feature doc, or inside F00/F26? | Back-end blocks as F00 addendum units U42..U61, UI blocks as F26 units U40..U55 | Ownership confusion and duplicated work units |
| D-reuse-2 | Is config-driven `PageSpec` accepted for admin pages (A.2)? | Yes for ListPage/SettingsPage only in Wave 1; others later | If rejected, FE-T01/T03 remain as templates with JSX props; 25 percent of the UI saving lost |
| D-reuse-3 | `crud` scaffold generated from contract `x-crud` vs written as generics | Go generics (`Resource[T]`) first; codegen later | Slightly more boilerplate per entity |
| D-reuse-4 | One instance flag for private outbound targets | `outbound.allow_private_targets` replacing the two feature flags | F19 and F24 docs need a one-line change |
| D-reuse-5 | Hand-editing existing F docs vs a patch list | Patch list (C.5 table) executed by each feature owner; this doc is the source | Docs drift if not applied |
