Session: MANISH. Date: 2026-12-24.

Superseded for tracking by `MOCK-TO-REAL-TRACKER.md` (generated, living). This file keeps the Dec 24 findings.

# Gap list: draqen-ui (origin/main df75831) vs draqen-mock-ui COMPONENTS.md

## 1. Mock components present in draqen-ui ui-kit
None by the mock's layout (`src/ui-kit/<Name>/`). Real ui-kit holds only scaffolding:
- `ui-kit/ime/use-ime-safe-enter.js` (+ test, story): IME-safe Enter hook (F26-U44). Not a mock component.
- `ui-kit/index.js`, `ui-kit/README.md`, and empty `.gitkeep` dirs: components, primitives, patterns, tokens, styles, icons/svg, docs, test.
- Related UI that exists outside ui-kit (platform, not a kit equivalent): command menu (`platform/command`), shortcut help (`platform/chrome/ShortcutHelp.jsx`), menus (`platform/menus`: Workspace/User/Help), reorder kit (`platform/dnd`), error boundaries/fallbacks (`platform/errors`), shell Sidebar/TopBar (`platform/shell`), perf HUD, sanitize, AuthGate screens (`features/auth/gate/screens.jsx`).
- Closest partial overlaps (platform, different API): StatusScreen ~ `errors/ErrorFallback.jsx`; SortableList ~ `dnd/*` hooks; Kbd ~ `keymap/ChordHint.jsx`; ShortcutRow ~ `keymap` chord utils; Prose/sanitize ~ `platform/sanitize`.

## 2. Missing (all 142 mock components, no kit folder)
Summary: 142 of 142 missing as kit components.
Primitives: Button, IconButton, Icon, Input, Textarea, Select, Checkbox, Radio, Switch, FormField, Kbd, Chip, Avatar, Stack, Skeleton, ProgressBar, ProgressRing, Tooltip, Popover, Menu, Dialog, Drawer, Tabs, Toast, Banner, Breadcrumbs, DatePicker, Picker, SectionCard, EmptyState.
Data/lists: DataTable, SimpleTable, VirtualList, SortableList, TreeView, Board, IssueRow, IssueCard, MiniRow, NotificationRow, TriageRow, StatTile, Chart, WidgetGrid, DashboardWidget, Timeline.
Issue domain: IssueFields, IssueProperties, PropertyRow, StatusIcon, PriorityIcon, SlaCountdown, SecurityLevelChip, CommentThread, ConversationThread, ReplyComposer, FilterBuilder, FilterChips, QueryEditor, TextConditions, RowListEditor, GatePromptDialog, RichTextEditor, Prose, MarkdownDoc, LargeDoc, MermaidDiagram.
Admin/settings: SettingsNav, SettingRow, SourceBadge, PrefRow, MatrixTable, PermissionMatrix, PermissionGate, EntitlementLock, DraftPublishBar, StateFlow, RuleBlock, SmartValueInput, IntegrationCard, UsageMeter, ShareDialog, SharePanel, VersionList.
Code review (F29): DiffView, DiffViewer, DiffFileTree, DiffToolbar, CommitFilter, ReviewThread, ReviewSubmitBar, ReviewStepper, ReviewChecklist, ReviewDisplayMenu, ReviewNotifSettings, PullRequestCard, MergeControl, ChecksList, StackBar, SizeChip, RiskScore, ProviderIcon, ProviderLabels, PreviewLinks, OpenByUrlDialog, SnoozeMenu, ArtifactTile, HubCard, HubHero, HubSection, GuideStatus, AttrRules, AgentBadge, AccountStatusRow, ConsentDialog.
Misc: SyncStatus, PresenceBar, SplitPane, PeekPanel, StatusScreen, BottomTabBar, TvFrame, SiteFrame, DocTree, ArticleSuggestions, SearchBar, SearchResultRow, CodeBlock, CodeThemePicker, ColorSwatchPicker, ContrastCheck, ActionChordMenu, ShortcutRow, MilestoneList, UpdateFeed, HealthChip, CapacityBar, Checklist, Dropzone, Rating, RefreshIndicator.
Note: tokens/styles dirs are empty, so mock CSS has nothing to land on; theme lives in `platform/theme`.

## 3. src/features: real data vs placeholder
Method: `git ls-tree` + grep for fetch/api/rtk/sync in origin/main.
- 75 feature folders. 73 contain only `README.md` (spec stub, no code, no data): access-tools, admin-*, api-explorer, api-usage, attachments, audit, automation, billing, blueprints, bulk, comments, config-drafts, customer-*, customers, cycles, dashboards, docs, fields, filters, gates, home, inbox, instance-*, integrations, issue-*, kb, my-issues, navigation, notifications, oauth-consent, org-sharing, preferences, projects, releases, retention, rich-text, roadmap, search, security-levels, settings-kit, sla*, support-*, translation, triage, views, worklog.
- `features/_example`: sample feature (counter.js, static); fixture only.
- `features/auth/gate`: AuthGate + screens + `session-service.js`; identity comes from `mock-provider.js` (in-memory, no network; email picks outcome). Placeholder until F01-U21 real auth API.
- Real-data-capable plumbing (platform, no feature consumes it yet): `platform/api/http.js` + `rtk-base.js` (RTK Query base, `api/generated/` empty), `platform/host/host-token.js`, `platform/store`, `platform/sync/engine` (IDB schema/hydrate/memory only).
- Not present: `platform/sync/client.js`, rpc, adapters (empty), bootstrap/delta, `platform/query` (empty), `prefs-ui` (empty), `pwa` (empty), `responsive`.
- Verdict: zero features run on real API/sync data today. One placeholder (auth mock), one fixture (_example), 73 unbuilt.

## 4. Next 8 unbuilt F26 units (board order: docs CEO-BOARD UI lane + F26 unit table)
Board: UI lane row "F26 remainder, F01-U21 login views, F26-U22 prefs UI, U21 rail and settings, sync chain": not started, no PR (Dec 11). Merged: U42, U44, U45, U53, U54, U57, U10, U25, U07 (ui #17-26). Shell/menus/router/theme/i18n/keymap/command/store (U02-U09) are in main. Claims dir (docs/build/claims) has F26 claims only for those merged units; none for the units below. Boot chunk headroom rule: lazy-load every new shell piece.

| # | Unit | Depends on | State |
|---|---|---|---|
| 1 | F26-U11 Engine host: worker, RPC, crash restart | U10 (merged) | READY (no claim) |
| 2 | F26-U12 Adapter registry + metadata/Notification adapters | U10 (merged) | READY (no claim) |
| 3 | F26-U13 Bootstrap protocol (manifest, chunks, resume) | U11, U12, F17-U31 (api manifest) | BLOCKED on U11, U12, F17-U31 |
| 4 | F26-U14 Delta, poll loop, apply, tombstones | U13 | BLOCKED |
| 5 | F26-U15 Issue adapter, Redux materialisation, useEntity hooks | U12, U16 | BLOCKED on U12, U16 |
| 6 | F26-U16 Engine host for query-engine + vectors | U01 (merged), F07-U18 (api) | BLOCKED on F07-U18 (F07 has only U01/U02/U08 claims) |
| 7 | F26-U17 Planner, indexes, live queries | U15, U16 | BLOCKED |
| 8 | F26-U18 Mutation queue, overlay, idempotency | U14, U15 | BLOCKED |

Also open but outside the sync chain, board "remainder": U21 rail/customise/customer layout (deps U04-U06, U09 all merged: READY, partial in main), U22 prefs UI (needs U21 stubs, U26/U27 or mock: READY with mock), U23 responsive (needs U21), U43 text-scale tokens (needs U02: READY), U33 locale normaliser (needs U06: READY). Critical path: U11+U12 (ready now) -> U13 (needs F17-U31) -> U14 -> U18.
