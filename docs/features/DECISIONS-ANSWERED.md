# Feature-doc decisions answered by the product owner (running log)

Applied by a patch pass over the F docs, design-system, ci-cd and data model after all batches. Source list: `DECISIONS-FDOCS.md`.

## Batch 1 (Nov 17)
| ID | Answer | Patch required |
|---|---|---|
| D-F27-5 / D-F17-1 / D-F26-1 | **Hybrid realtime**: push (SSE/stream) for the open issue, inbox and active comment thread; everything else polls within seconds. | F17, F26, F27, 15-performance-budget (propagation target: < 1 s for subscribed objects, < 5 s lists), ADR-012, cost model uses hybrid |
| D-ds-4 | **First-load budget raised to 180 KB gzip** | design-system.md 7.5, 15-performance-budget.md, F26 bundle table, CI budget |
| D-F27-2 | Region **configurable per deployment; our production is multi-region, primarily us-west-2** | F27 (CDK context `primaryRegion=us-west-2`, secondary regions list, global tables/replication strategy needed: Aurora Global DB or cross-region read replica / S3 replication / CloudFront; verify costs), ci-cd.md, data residency note; image-gen/Bedrock is us-west-2 too |
| D-F27-13 / D-F23-5 | **Build the PNG/PDF renderer (container Lambda with headless Chromium) but default OFF** (`reportsRenderer: off`); enabled per deployment/workspace when someone pays | F23, F27 add unit + entitlement `reports.snapshots` + usage meter |
| D-F27-10 / D-ci-7 | RPO 5 min, RTO 4 h standard; **automatic failover available as a switchable profile** (`failover: manual|auto`, enabled whenever wanted) | F27 profiles (`haReplica`, `autoFailover`), ci-cd runbook, cost table per profile |

## Batch 2 (Nov 17)
| ID | Answer | Patch required |
|---|---|---|
| D-F25-1 | Prices set later in data (USD first) | none |
| D-F13-1 | Knowledge base = Plus and above (public site too) | 16, 06 matrix confirm |
| D-F18-2 | Scheduled rules count one evaluation per fire | none (default) |
| D-F25-3 | Self-hosted with no licence = **30-day Enterprise trial, then Free** | F25 licence state machine |
| D-F25-4 + new requirements | **Expired/ended trial lifecycle: 30 days trial, then 30 days grace, then BAN (no read-only by default).** Superadmin can grant read-only access per workspace/team/project, or re-enable the whole account (e.g. after payment). **Banned accounts: no export, no import, no API/UI/browser data egress.** API/AI responses for banned scope carry machine-readable flags (`account_banned: true`, `data_extraction_prohibited: true`, plain-language instruction that the data must be deleted). **Automation/bot detection on banned accounts** (headless browser, CDP/devtools-style tools, scripted clients): track, block, notify the superadmin. **Per-deployment superadmin page** with a default superadmin user created at deploy time (password prompted at deployment). The page shows **trial-abuse flags**: new trial accounts that resemble an expired/banned one (company name, domain, emails, billing details, IP/device fingerprints) | F25 (state machine, ban lock, read-only exceptions, superadmin console pages and flags), F01 (deploy-time superadmin bootstrap, ban enforcement at authz and authorizer), F19/F28 (banned error payload with flags), F21 (export/import blocked), F26 (UI ban screen), F27 (deploy prompt for superadmin password), F22 (audit of ban/unban and bot detections) |

### Caveats recorded with the ban requirement (planner notes, not decisions)
1. **Legal:** for self-hosted/on-prem installs the customer runs the servers and owns their data; a technical ban cannot be enforced by us, and blocking a data subject's export of personal data can conflict with GDPR portability/access rights. The ban lock is therefore specified for **deployments we host**; for customer-hosted installs the licence only gates features and updates, plus a documented personal-data export path on request. Get legal review before shipping the ban text.
2. **Automation detection is best-effort** (signals: `navigator.webdriver`, headless UA, CDP/devtools indicators, impossible interaction timing, non-browser clients on UI routes, API access patterns). It cannot be made reliable against a determined actor; the real control is server-side denial of every data endpoint for a banned scope. Detections are logged and sent to the superadmin.
3. **"AI sees a flag in the response"**: the denial payload includes `data_extraction_prohibited` and a human-readable instruction; it is advisory text for well-behaved agents, not a technical barrier.
4. Trial-abuse matching (company name/domain/email/payment fingerprint) must follow privacy law: store hashed identifiers, document purpose, retention limits.

## Batch 3 (Nov 17): security and identity
| ID | Answer | Patch required |
|---|---|---|
| D-F01-5 | Auto-link accounts by email only from trusted issuers / domain-verified realms; otherwise confirm | none (default) |
| D-F01-8 | IP allow-list applies to API keys and OAuth tokens **by default; admin can switch it off for app tokens/API keys** (workspace setting `security.ip_allowlist_applies_to_tokens`, default true) | F01, F19, 03 settings registry, 01 security_policy |
| D-F02-6 | Customer admins invite customer users only; staff promote admins (policy `can_grant_admin` default false) | none (default) |
| D-F14-7 | Customer admins may invite only addresses on verified customer domains; **instance superadmin can enable "any address" per workspace** | F14/F02 setting `customers.invite_any_domain` (default false, only instance admin can change), audit |
| D-F01-4 | Break-glass: superadmin one-time recovery link from CLI, off by default (`auth.break_glass_enabled`); ties to the deploy-time superadmin user | F01, F25, F27 |

## Batch 4 (Nov 17): customers, support, issues
| ID | Answer | Patch required |
|---|---|---|
| D-F10-3 | Roadmap share to one org shows only projects linked to that org (`customer_projects`). **New requirement: cross-company authorisation**: in cross-company mode company A can authorise company B to see A's items at issue/team/project level; company C sees nothing | New `organization_grants(grantor_org, grantee_org, scope_type issue/team/project, scope_id, level view/comment, expires_at, granted_by)` in 01 (+predicate layer L1c extension), F02 admin UI + API, F14, F10 (roadmap/project sharing), F22 audit, events `organization_grant.created/revoked`, permissions `org.grant.manage`; default off; Enterprise |
| D-F13-3 | KB review optional, switchable (`kb.require_review`) | none |
| D-F16-2 | Customer emails sent from support address/team name; **staff names can be enabled per team or project** | F16 setting `service_desk.email.sender_name_mode` scope team/project (`address`/`agent_first_name`), 03 registry |
| D-F04-7 | Delete with sub-issues: keep children, ask in a dialog (cascade opt-in) | none (default) |
| D-F15-1 | Cancelled tickets excluded from SLA compliance **by default; setting `sla.cancelled_in_compliance` (default false) can include them** | F15/05 setting, 04 rollup |

## Batch 5 (Nov 17): integrations, API, migration
| ID | Answer | Patch required |
|---|---|---|
| D-F20-2 | Replies in Slack/Teams threads become **internal** comments by default; **a message starting with `#internal` becomes internal and one starting with `#customer` or `#external` becomes an external comment** (tag stripped, requires the author to be internal staff and the link to allow external replies; unknown/ambiguous -> internal) | F20 (parser rules, tag stripping, permission check `issue.comment.external`, audit), F16 composer parity, i18n |
| D-F20-1 | One shared Slack app and one shared Teams app per instance; workspaces may register their own (instance setting `integrations.custom_chat_apps`, always for on-prem) | none (default) |
| D-F21-3 | Jira Cloud via API **and** Jira Server/DC via both an export file and a direct REST adapter (A and B) | F21 adds REST adapter unit (PAT auth, pagination, rate limits) |
| D-F21-11 | Two-way sync built now, **enabled for our workspace first** (flag `f21.sync_two_way`), others one-way until soaked | none (default) |
| D-F28-3 | Public API reference and guides; interactive explorer behind login | none (default) |

## Resolved by earlier decisions (no new question needed)
D-F18-1 = yes every evaluation counts (D-auto-1); D-ds-8 = TipTap spike first (user approved test-first, Nov 16); D-F12-5 / D-ci-5 = collab transport decided by Wave 0 spike with lock fallback; D-F25-2 = Free members are admins (Linear model, 16 note).

## Batch 6 (Nov 17): plans and billing details
| ID | Answer | Patch required |
|---|---|---|
| D-F03-2 | Sub-team depth: **Plus 1 level, Enterprise 5 levels** (raise the 01 cap from 3 to 5) | 01 trigger/closure depth, F03 plan check, 16 |
| D-F03-4 | **Only the instance super admin creates workspaces**; self-service signup flag exists but is off | F03, F25 console |
| D-F03-5 / D-F06-6 | Free-plan customisation limits **same as Linear: no extra limits** beyond Linear's Free plan (2 teams, 250 issues, 10 MB uploads); remove terminology/workflow/gates/custom-field caps on Free | F03, F06 addenda, 06 matrix, 16 |
| D-F25-9 | **Archived issues DO count** toward the Free 250-issue limit (differs from Linear) | F25 issue-count query, 06 `issues.max` basis, UI quota meter text |
| D-F25-5 | No credit for removed seats mid-term (flag `billing.credit_removed_seats=false`) | none (default) |

## Batch 7 (Nov 17)
| ID | Answer | Patch required |
|---|---|---|
| D-F17-3 | SLA breach alerts bypass quiet hours (admin can change per workspace) | none (default) |
| D-F19-7 | Webhook auto-disable after 5 exhausted deliveries, configurable 3-20 | none (default) |
| D-F23-1 | TV/share tokens are guest-safe; internal walls use a kiosk login | none (default) |
| D-F23-9 | **Time logged per person visible to anyone with analytics access for the team** (not own-only) | F23 (decision A), no extra atom |
| D-F24-5 | **Translation can be switched off per customer and per security level** (in addition to the workspace switch) | F24, 04/05 columns `no_external_translation` on customers and security_levels (data-model patch), F22 S1 doc, i18n |

## Accepted defaults without interview (technical or already covered by plan alignment)
D-F15-6 (SLA from Plus per Linear alignment; Pro has none), D-F14-12 (customers.max per 05 proposal), D-F16-7 (no Gmail/Graph API in v1), D-F28-2 (MCP DCR built but off), D-F28-6 (deprecation 180 days and 2 minor releases), D-ci-6 (budgets dev $30, staging $60, prod $150), D-ds-7 (indigo default accent), D-ds-20 (evergreen browsers, Safari 16.4+), D-test-10 (external pen test before launch, then yearly).

## Batch 8 (Nov 17)
| ID | Answer | Patch required |
|---|---|---|
| D-i18n-2 | **UI languages mirror the existing dashboard repo** (`UI/dashboard/src/translations`: `en`, `en_AU`, `en_GB`, `en_US`, `es`, `es_MX`, `fr`, `fr_CA`): ship `en` (+ regional `en-AU`, `en-GB`, `en-US`), `es`, `es-MX`, `fr`, `fr-CA` at launch; add more later; regional variants fall back to base language; use BCP-47 ids (`en-AU`) with a mapping from the dashboard's `en_AU` style; reuse existing translated strings where terms overlap (importer for dashboard translation files is optional) | i18n-keys.md, F24, F26 i18n runtime, data-model 03 languages seed |
| D-F14-5 | **Native CRM connectors at launch (Salesforce and HubSpot)** behind the `Upserter` interface (plus CSV and batch upsert) | F14 units (OAuth, field mapping, sync schedule, conflict policy), 06 integrations types, F20 shared adapter framework |
| D-F25-12 | Usage limits pause the feature and notify; no overage billing in v1 | none (default) |
| D-F02-9 | Roles are workspace-wide at launch (no org-owned roles) | none (default) |
| D-F22-2 | Audit streaming sinks at launch: S3 and webhook; Splunk and syslog right after | none (default) |

## Batch 9 (Nov 20): tenancy, hosting, database defaults
| ID | Answer | Patch required |
|---|---|---|
| D-MC tenancy tier | **Pooled (shared Postgres + RLS) is the default** tier; dedicated DB tier for large/regulated companies; schema-per-company deferred to wave 2 | none beyond ADR-013 default |
| Launch adapter (hosting) | **AWS Lambda is the primary launch target** (other shapes per ADR-014 stay as planned/optional) | none |
| Default database | **Neon is the default database for all environments including production** (`dbAccess=neon`); RDS and RDS Proxy stay as selectable modes | ADR-011 section 5, ADR-001 appendix, F00 DB layer defaults, F27 stacks/cost model/idle-cost table, ci-cd.md, pricing-and-cost-model.md (Neon plan fees, free tier limits, scale-to-zero, region choice), multi-company-deployment.md (Neon projects/branches per tier, project-per-silo), spikes S4/S8 (Neon parity now REQUIRED, needs NEON_API_KEY), HANDOFF.md |

## Batch 10 (Nov 20)
| ID | Answer | Patch required |
|---|---|---|
| Seat policy (D-PRC-1) | **Everyone counts** (staff, customers, guests are paid seats): the earlier rule is KEPT. Risk recorded: about 4.5x Jira Service Management at 5 customers per agent, 15.6x at 20 (pricing-and-cost-model.md). `seat_policy` stays a per-plan setting so `internal_only` / customer allowance can be enabled later without code change | pricing doc: present as chosen policy with the risk; 16-editions note |
| Superadmin support access | **Audited, time-limited grant only**; no standing read access to company data | none (ADR-013 default) |
| Extra spikes | **Run S9 (tier move with logical replication) and S10 (fair queueing across companies)** with the AWS spikes | write briefs `docs/spikes/S9-*.md`, `S10-*.md`, add to README and HANDOFF |
| Neon prerequisites | **Neon later**: owner has not created a Neon project/key yet. Spikes S4/S8 run with RDS arms first; Neon rows stay PENDING until the owner provides `NEON_API_KEY` and a project (never pasted in chat) | adjust S4/S8 plan wording: Neon primary arm PENDING |

## Batch 11 (Nov 20): API conventions conflicts
| ID | Answer | Patch required |
|---|---|---|
| D-F21-15 | **`bypass_gates` is OFF by default; allowed only under an audited, time-limited import grant** (issued by superadmin or admin, explicit expiry, team scope, reason; every bypassed gate logged to audit) | F21 section 17, 12 sections 14/18/19/20, F06 RULE-24, F04 BulkWriter, catalog addenda F21 (atom `import.bypass_grant.manage`; events `import_bypass_grant.issued|revoked|expired`, `gate.bypass_recorded`); data-model 06 table `import_bypass_grants` (10.6, plus child `import_bypass_grant_teams` 10.7) and setting `import.bypass_grant.max_hours` (03 3.29) DONE Nov 20 |
| X4 | **Add signed `Draqen-Delivery-Attempt` header** (attempt number, covered by the signature); body timestamp stays stable across retries (D-F19-5); consumers use delivery id + attempt for dedupe and replay detection. Signing string chosen as `delivery.attempt.timestamp.body`. **Owner confirmed (Nov 20): keep this wider signing string as is.** | F19 4.4/8.5, 12 section 9, F28 RULE-19 and SDK verify helpers, testing-strategy vectors, docs-site samples |
| X7 | **Include multiplier applies per parent object; computed cost over the 10,000 cap is rejected before execution** with `cost_exceeded`; `first=250` with a to-many include is now rejected (250 x 53 = 13,250) | 12 section 8, F19 RULE-45, F28 RULE-35a, F04 error row, i18n `errors.cost_exceeded.message` |


## Batch 12 (Nov 20): UI design set, Goldfish review follow-up (22 items, owner: "take your picks", binding)
Source: `review/ui-design/DECISIONS-NEEDED.md` (N1-N22). Each item takes the recommendation written there, with the clarifications below. Unit effects are from `tools/work-units/build.py` after the edit: **1,103 to 1,096 units, critical path 22.5 to 22.0 days (16 units, now through F29; the F26 engine chain ends at day 16.5), F26 47 to 43 launch units (58.0 to 50.0 session-days), F17 36 to 33 units (36.0 to 33.5 days).**
| ID | Answer | Patch required (done unless marked follow-up) |
|---|---|---|
| N1 | **C: partial local-first**, A's code structure kept. Engine for metadata, `Notification` and the windowed `Issue` set; everything else server-first. Typical and p90 issue counts still owner TBD (`ui/README-ui-set.md`) | ADR-012 Decision section (scope decision C, status Accepted, alternatives kept); F26 sections 1, 8.3, 8.6a, 8.8, units U10-U20 reduced (U11 M to S, U12 L to M, U13 L to M, U14 L to M); U40 deferred |
| N2 | **Option 2** launch slice: moved out of launch U24, U35, U36, U40, the iframe bridge part of U03, tiers T2-T5, realtime admin pages (F17-U39), F17-U32 and F17-U36; U34 kept and extended; U38 kept as a small poll-only unit (S) | F26 10.1 deferred table, F17 10.1, `ui/README-ui-set.md` (launch slice, size assumption, success metrics, owner TBD marks), admin-teams and admin-workspace Realtime sections marked post-launch, responsive-pwa |
| N3 | **b + three font steps**: `.dq-root` em anchor, 0.875 / 1 / 1.125, row and control heights scale with `--dq-font-scale`, 62.5% host test | design-system 1.5, F26-U43 and 9.6 note; no schema change |
| N4 | **a**: no user custom themes; `user_prefs.custom_theme` stays a nullable, unused column | design-system 3.1, 3.4; F26 PrefsValues and 9.10, U05/U22; `ui/preferences.md`. Schema follow-up done (addendum below) |
| N5 | **b**: block sign-out and membership removal with an "N unsynced changes" prompt; `mutations` and `blobs` in a separate small database never touched by the eviction ladder; (c) server draft parking not done | F26 RULE-24, U10, U18, U20; ADR-012 scope decision |
| N6 | **a + per-platform bindings + `shortcuts.json` generating the 08 tables.** Deviation: editor link is `Mod+;` then **`L`** (not `K`), because `K` already inserts a KB article in the support composer; checklist toggle `Mod+;` then `X` | 08-keyboard-shortcuts (Editor, conflict rows resolved, new generated-tables section), F26-U07 (M to L). `Mod+;` on AZERTY, QWERTZ, Nordic stays unverified until U07 fixtures pass |
| N7 | **44 px** coarse-pointer hit target, one table (design-system 2.8) | design-system 6.10 and 2.13 CSS, `ui/responsive-pwa.md` |
| N8 | **c**: cached head pointer `GET /v1/sync/head` (`last_sync_id` + ETag), then measure, long-poll later | F17 section 4.1 note, F17-U37 (S to M), F26-U34 (M to L) |
| N9 | **a**: per-tab engine with Web Lock leader election; follower mutation forwarding prototyped in U20 | F26 RULE-25, U20 |
| N10 | **c**: inline engine dropped; worker or server-only mode with banner; (b) only if a target host's CSP blocks workers | F26 RULE-27, D-F26-7, 9.8.4, U11 |
| N11 | **Libraries** for DnD, charts, diff after a one-day spike each; own code kept for router and `idb`. Spikes run Nov 20: **SL1 NO-GO (own DnD engine kept, saving 0)**; **SL2 charts GO-WITH-FALLBACK (d3-shape + d3-array, saving about 0.25 d, not booked), graph libraries NO-GO (own layered layout)**; **SL3 jsdiff engine GO, viewer stays own code (saving about 0.5 d, not booked)**. Unit-day savings (4 to 6) were not realised | `spikes/SL1-dnd-library.md`, `SL2-charts-library.md`, `SL3-diff-library.md`, `spikes/README.md`, design-system 4.4, 5.35, 5.36, F26-U45 |
| N12 | **a + b**: state the host-trust threat model; `storage="memory"` attribute for embedded | F26 attribute table, RULE-23, `ui/responsive-pwa.md`, U20 |
| N13 | **ADR-003 alternatives table added, then ADR-003 and ADR-012 marked Accepted**; decisions not changed. Iframe focus-trap bridge question decided only if iframe mode ships | `adr/003-ui-embedding.md`, `adr/012-ui-sync-engine.md` |
| N14 | **c + design-system component layers + fix mock `localStorage` and `Alt+Left/Right` in docs only**; mock code not edited, to-do list in `review/ui-design/MOCK-TODO.md` | design-system 5.37 (11 components, layering rule, settings page template), nine admin specs get a pattern note (full text slimming is a follow-up) |
| N15 | **a** with per-token result cache, per-widget timeout and rate limit; (b) second rollup series deferred | F23 rule 28, U15 acceptance, R-F23-6 settings (`dashboards.link_cache_ttl_s`, `dashboards.link_widget_timeout_ms`), `ui/dashboards.md` |
| N16 | **b**: manual resolution when the base is older than 1 h; default is a setting (`sync.manual_conflict_after_minutes`, 60) | F26 RULE-31, U19, R-F26-1, `browser-database.md` settings table (`setting_defs` data row, no schema change) |
| N17 | **c**: client re-mints expired ids with server time, "recreated" state | F26 section 2.3 note, U18 |
| N18 | **c + jitter**: additive schema changes migrate in place, wipe only for breaking changes; client jitter on re-bootstrap | F26-U10, U13 |
| N19 | **Both**: corrected palette values from the mock recorded (only `danger-9 #D13438` was corrected there; proposed values for triage, started, warning, chart yellow computed to 3:1 and marked as proposals) and a CI contrast check unit | design-system 2.1 (chart palette 2.4), F26-U05 (`contrast-pairs.json` in CI) |
| N20 | **Defer the rest**: embedded deep links = `route` channel plus `?peek=`, `?filter=`, `/new?title=`; TV, share, public KB and portal pages deferred | F26 9.4, `ui/shell.md`, `ui/dashboards.md` |
| N21 | **Relax**: pages need layout, states, actions, data access, shortcuts; i18n keys and analytics at build time; component checklist and integration specs scoped to kit and platform | `ui/README-ui-set.md` section 4 |
| N22 | **b then sequence F17-U31 before F26-U13**: F17-U31 is now a dependency of F26-U13; `sync.force_partial` flag in U17 until deployed | F26-U13, U17, F17-U31 acceptance and parallel column, R-F26-1 |
| Low priority | F27 poll cost recomputed at 5 s (5.5M requests/month, about $7.7, hybrid about $9.0; the 12.7M and +$6.6 figures withdrawn) | F27 6.7 and the `poll` mode row |

### Batch 12 addendum (Nov 20): N4 schema follow-up applied
Owner: themes are only light and dark for now; architect so custom themes can be adopted later without breaking changes. `user_prefs.theme` CHECK is now (`light`,`dark`,`system`,`host`): `custom` removed, `system` kept as follow-OS, `host` kept as follow-embedding-app. `user_prefs.custom_theme` stays nullable, documented reserved/unused in v1. Extension path (data-model/03 3.34 note, design-system 3.1): migrate the CHECK or use a lookup table, bump the `PrefsValues` schema version, server rejects unknown values, client falls back to `system`, token whitelist and contrast guard enforced when enabled, flag `ui.user_custom_themes` (default off, new registry row). Workspace-admin custom theme (D-ds-18) unchanged.

## Batch 13 (Nov 20): keyboard keys and layouts, archive tiering and sizing, theme sweep (owner decisions, binding)
Docs only (plus the mock to-do list `review/ui-design/MOCK-TODO.md` rows 11-14; mock code not edited). Units 1,096 to **1,111** (+15 F30), session-days 1,334.5 to **1,354.5**, critical path unchanged at 22.0 days (16 units). Tables 361 to **364**, permission atoms 437 to **438**, events 810 to **815**, job kinds 235 to **240**.

### Task 1: keys
| # | Decision | Applied in |
|---|---|---|
| K1 | **Never override a browser or OS default.** A Linear binding that a mainstream browser or OS takes first is not bound; Draqen ships a replacement on every platform (no per-platform arrays needed for these rows). Exceptions only for in-page editing keys that are active while the relevant focus region has focus (`Mod+K`, `Mod+F`, `Mod+B`, `Mod+I`, `Mod+Z`, `Mod+A`, `Mod+S`) | `08-keyboard-shortcuts.md` binding rules |
| K2 | Replacements: `Mod+Shift+O` to **`Shift+O`** (sub-issue), `Mod+Shift+M` to **`Shift+M`** (move to team), `Mod+Shift+A` to **`Shift+A`** (attach file), `Mod+Shift+P` to **`Shift+U`** (set parent), `Mod+Shift+S` to **`Shift+W`** (subscribers; strikethrough via toolbar and `~~x~~`), `Mod+J` to **`G J`** (agent chat), `Alt+F` to **`Shift+F`** (favourite), `Mod+Alt+M` to **`Shift+Q`** (inline comment). Checked for collisions against all of 08 and F-docs (`Shift+O` in reviews is a disjoint scope; `Shift+M` in documents likewise) | 08, F04, F05, F08, F09, F10, F12, ui/issue-detail, issue-create, shell, catalogs/permissions.md, events.md, design-system |
| K3 | **Leader `Mod+;` replaced by `Mod+Shift+Space`**, matched by `event.code === 'Space'`. Reason: `;` needs Shift on German, Nordic, Spanish and Italian layouts, and `event.code` `Semicolon` is `M` on AZERTY (Cmd+M minimise), `S` on Dvorak (save) and `P` on Colemak (print). Rejected: `Mod+.` (Safari and Firefox stop loading, macOS cancel; Shift on AZERTY), `Mod+/`, `Mod+,` (macOS Preferences), `Mod+Backquote`, `Mod+Space`. Shift+letter bindings match `event.key` | 08 Layout check, F05, F07, F12, F13, F16, F24, F26, design-system, ui/customers-support, catalogs |
| K4 | Test: `docs/tools/keymap-layouts/layout-test.mjs` (9 layouts x 3 platforms, 301 assertions, all pass). **Synthetic only: real OS layouts unverified.** Manual checklist in 08 Layout check (U07 acceptance) is the only open item | 08, F26 |

### Task 2: archive tiering and sizing
| # | Decision | Applied in |
|---|---|---|
| B13-A1 | Sizing: median about **2,000** issues; p90 about **100,000 over 5 years** (100,000 to 130,000 including archived). Interpreted as total issues, most archived | ui/README-ui-set.md, browser-database.md, ADR-012 |
| B13-A2 | **Archive tiering**: issues closed more than `archive.after_days` (default **365**, range **90..1825**) move daily from Neon to object storage; feature flag `features.archive` **default off**, admin-enabled; entitlement `archive_tiering` (Plus and above, default D-F30-6). Stub row stays in `issues` (`storage_tier`); restore-on-read, read-only, Archived badge, admin unarchive; excluded from sync and local store and from live search (include-archived option; stubs searchable by title, key and every source id, body search not: **D-F30-3 resolved Nov 20, see the batch 13 addendum**); legal hold, retention and GDPR erasure reach archives (tombstone, rewrite within 30 days); encrypted, per-tenant prefix, API-only; checksum verification before any hot delete; idempotent job | `features/F30-archive-tiering.md`, `data-model/06` section 31, `jobs-and-schedulers.md` 4.9a, `catalogs/addenda/F30-*.md`, `pricing-and-cost-model.md` 2.6, `spikes/S12-archive-restore-latency.md` (brief) |
| B13-A3 | Concurrent users 15 and offline writes "issues only" are **assumptions** (owner TBD); success metrics still TBD | ui/README-ui-set.md |
| B13-A4 | N1 reassessed, **decision C unchanged**: scale alone would allow B for the median; recommendation to keep C (new owner question N23, default policy c) | ADR-012 Sizing check, DECISIONS-NEEDED N1 note and N23 |

### Task 3: theme sweep
`user_prefs.theme` CHECK was already (`light`, `dark`, `system`, `host`). Swept all `features/*.md`, `ui/*.md`, catalogues, data-model, design-system, mock docs and `draqen-api`: no remaining user-theme value `custom` except the reserved column `custom_theme`, the reserved flag `ui.user_custom_themes`, the reserved i18n label `prefs.theme.custom` and the extension-path text; no change needed (the stale copies under `draqen-ui/egm-review/` are a frozen review snapshot, left alone).

### Batch 13 addendum (Nov 20): D-F30-3 resolved (searching archived issues)
Owner decision, binding. **D-F30-3 resolved:** at launch archived issues are **not** full-text searchable. Stubs in Postgres stay searchable by **title**, **Draqen key** and **every external or source id** the issue has from migration (Jira key such as `ABC-123`, Linear identifier such as `ENG-45` and Linear uuid, GitHub or GitLab issue refs, any other importer source id; an issue can have several, for example migrated from Jira and from Linear). Full-text and body search works only after an issue is opened and restored (restore-on-read, as already planned). **D-F30-6 (plan gate Plus and above) still stands**; nothing in this decision contradicts it.

| # | Decision | Applied in |
|---|---|---|
| B13-S1 | **Stub search** by title, Draqen key and all source ids; archived results labelled **Archived**, limited filters, restore on open; `include_archived` search parameter; new lookup `GET /v1/issues/by-external-id?source=&id=` (also accepted by `GET /v1/issues/{ref}` after key and `old_key`) | F30 RULE-11, RULE-24, section 4; F07 RULE-22; `ui/views-search-home.md` section 2 |
| B13-S2 | **New tables (2):** `issue_external_ids` (child table, one row per source id, unique `(workspace_id, source, external_id)`, `id_kind` key/uuid/ref/number, exact lower-case index and trigram GIN `ix_iei_trgm` for key and prefix lookup; a lookup projection of `external_refs`, written in the same transaction, backfilled by `0042`) and `issue_archive_search` (1:1 per stub: settings version and optional excerpt with a partial GIN). jsonb was rejected for the ids because the unique constraint per source and the trigram index need real columns | `data-model/06` 31.9, 31.10, 31.1, 31.7 (A6, A7), 31.8; DDL FKs in the fix-pass block; explorer rebuilt |
| B13-S3 | **Setting `archive.stub_search_fields`** (workspace, JSON 31.11): title, Draqen key and source ids always on and not removable; optional facets assignee, labels, status, project, team, created and closed dates (defaults **on**, they cost nothing because the stub columns already exist); optional short excerpt of the description (**default off**, N default **200**, 50 to 1000). Editable later by admins with `archive.manage`; `version` bumps on each change | `data-model/06` 31.6, 31.11; `data-model/03` registry (four `archive.*` rows added); F30 RULE-22, D-F30-10 |
| B13-S4 | **Rebuild job** `archive.rebuild_stubs` (job kinds 240 to **241**) starts on any change. Cost, stated plainly: facet changes are metadata only; enabling the excerpt or raising N reads every archived frame once (one ranged GET plus decrypt per issue, about 100,000 GETs and 5 invocations for a 100,000-issue workspace, about USD 0.04 of requests at list price, **unverified**, S12 H9 measures); lowering N or turning the excerpt off is database-only; the admin sees an estimate before saving; results use the old version until done | `jobs-and-schedulers.md` 4.9a; F30 section 4 (`rebuild_estimate`), RULE-22; events `archive.stub_search_changed`, `archive.stub_rebuild_completed` (events 815 to **817**) |
| B13-S5 | **Migration wizard** gets the step "What stays searchable after archive" (between Mapping and Dry run; only with archive entitlement and `archive.manage`); the draft rides in `import_jobs.options.stub_search_fields` and is applied at Start if the workspace has not set it. **Importer writes external ids for all sources** (Jira key and numeric id plus moved keys, Linear identifier and uuid, GitHub ref and node id, CSV id column), multi-source imports **add** rows and never replace | F21 RULE-57, R-F21-13, 9.1, units F21-U35 and F21-U36; `ui/admin-data.md` section 1 |
| B13-S6 | **Excerpt privacy**: plaintext in Postgres, off by default, visibility predicate applies, deleted with an erasure tombstone and on unarchive, never in sync, webhooks or list responses | F30 RULE-23, F22 note, A7 |
| B13-S7 | **Local store**: archived stubs and source ids are not synced; local search never finds archived issues, server search does | `browser-database.md`, `browser-db/spec.json` (D-BDB-16 text, setting row), F26 unchanged |
| B13-S8 | **Spike S12** gets H9 (stub search latency on 700,000 stubs and 1.2M external ids, excerpt query, rebuild GET count); brief 1.5 to 1.75 days | `spikes/S12-archive-restore-latency.md`, `spikes/README.md` |
| B13-S9 | **i18n** namespace `archive` (24 keys, inventory 828 to 852 keys in 15 namespaces); atoms unchanged (438, `archive.manage` covers settings and wizard step) | `i18n-keys.md`, `catalogs/addenda/F30-permissions.md`, `F30-events.md` |

Counts after this addendum: tables 364 to **366** (+2), columns 5,176 to **5,196** (+20), indexes 807 to **814**, explicit FKs 587 to **590**; units 1,111 to **1,116** (+3 F30-U16..U18, +2 F21-U35, U36), session-days 1,354.5 to **1,359.0**; critical path unchanged at **22.0 days (16 units)**; permission atoms **438**; events 815 to **817**; job kinds 240 to **241**. Open: D-F30-6 explicit owner confirmation, S12 not run, N23.

### Batch 13 addendum 2 (Nov 20): N23 resolved, SL spike follow-ups applied
Owner decisions, binding.

| # | Decision | Applied in |
|---|---|---|
| N23 | **Keep partial local-first (option C)** after the sizing check (median 2,000 issues, p90 hot set about 30,000 after archive tiering). ADR-012 sizing check note: "confirmed by owner". Default policy (c) stays: `sync.offline_enabled` per workspace, size-based bootstrap; no unit change | `review/ui-design/DECISIONS-NEEDED.md` N23, `RESOLUTION.md`, `adr/012-ui-sync-engine.md`, `ui/README-ui-set.md` |
| SL-1 | SL spike verdicts (N11): **SL1 NO-GO, keep own pointer-events engine** (dnd-kit rewrite 31.9 KB gz and document listeners). **SL2 charts: `d3-shape` + `d3-array` with own scales, GO-with-fallback (own prims)**; graph layout libraries NO-GO, keep own layered layout. **SL3: jsdiff engine GO, own viewer** (no library fits 15 KB). Savings not booked (0 / 0.25 / 0.5 unit-day); no unit size changed | `spikes/README.md`, `spikes/PATCH-LOG.md` |
| SL-2 | **Chart palette contrast fix (N19), SUPERSEDED in batch 16 by the final 8-colour palette (design-system 2.4)**: amber `#F2B01E` to `#C2890B` (1.91 to 3.05:1), cyan `#0DA5C2` to `#0DA1BD` (2.93 to 3.07:1), orange `#F76B15` to `#F7660D` (2.97 to 3.06:1); the other five already pass 3:1; all eight pass on `#141517`. Computed with `tools/chart-palette/contrast.py`. "Colour-blind safe" replaced by mandatory marker/dash/pattern redundancy. CI contrast check (F26-U05) includes the chart pairs. Mock code NOT edited; listed as MOCK-TODO item 15 | `design-system.md` 2.4, 2.1 table, `features/F26` U05, `review/ui-design/MOCK-TODO.md` |
| SL-3 | **Graph cycle handling** (DFS back-edge reversal, self-loops, long-edge dummy nodes, 0.6 KB gz measured) | `design-system.md` 5.24 |
| SL-4 | **F29-U31 acceptance**: jsdiff `maxEditLength`/`timeout` guard test (5,000-line rewrite < 300 ms), `rowgroup` ARIA axe test, no window/document listeners, SL3 fixtures; **default highlighter was Lezer or highlight.js-core (superseded in batch 16: Shiki kept after SL3b)** (D-F29-8, U32); follow-up spike SL3b written then (run later, see batch 16) | `features/F29-code-reviews.md` U31, U32, D-F29-8, `spikes/SL3b-shiki-cold-start.md` |
| SL-5 | File-ownership conflicts: `build.py` reports **0 exact and 0 glob-overlap conflicts** at the time of this pass (F30, F07, F21 already clean); nothing to move | `19-build-order.md` section 7 |

Counts: units **1,116** (unchanged), session-days **1,359.0**, critical path **22.0 days (16 units)**, 0 problems, 0 conflicts.


### Batch 14 (Nov 20): data-model naming and browser database decisions

| ID | Answer | Applied in |
|---|---|---|
| D-DB-3 (changed) | Do not keep the drifting actor column names: rename now to one scheme. Human-only actor = `<verb>_by_id` (uuid); polymorphic actor = `<verb>_by_type` + `<verb>_by_id`. `author_id` stays only as the domain role on written content (comments, project updates, document comments, KB article versions, customer notes). API, webhook and event payload names keep their Linear-style names; DB-to-API mapping documented. R5 exception handled: `issues.creator_id` became `created_by_id`, R5 reworded, API keeps `creator`. | `db/ACTOR-COLUMN-RENAME.md` (108 columns, 86 tables or objects), all `data-model/*.md`, features SQL/RLS/OpenAPI mirrors, `ui/`, `diagrams/`, `11-data-model.md`, `jobs-and-schedulers.md` 11.6 (reassign_user list), `db/check_actor_names.py` |
| D-DB-1, 2, 4, 5, 6, 7, 8, 9 | Accepted as proposed: (a) for each. All nine D-DB decisions are marked resolved. | `db/DATA-MODEL-FIX-LIST.md` |
| D-BDB-13 | Customer (portal) members: `pii_mode` minimal, **5,000 issues** (owner raised from 2,000). Soft cap recomputed from the S7 per-issue numbers (183 B/row segments; standard profile 6.9 MiB inside the cap at 5,000 issues; x3 headroom) = **25 MB** (computed, was 40 MB; warn at 80%). | `browser-database.md` sections 8 to 9, `browser-db/spec.json`, F26 8.8, ADR-012 item 9 |
| D-BDB-14, D-BDB-15 | Accepted as is: Safari banner; shared-computer checkbox. | `browser-db/spec.json`, `browser-database.md` 20.1 |
| D-BDB-2 to 7, 9, 11, 12, 16 | Defaults accepted. | same |
| D-BDB-8 | **Resolved the same day, see the Batch 14 addendum 2 below.** | `browser-database.md` 16, 20.1 |

### Batch 14 addendum 2 (Nov 20): D-BDB-8 resolved, workspace policy `strict_data_rules`
Owner decision, binding: **default stays no encryption** of the browser store (rely on OS disk encryption plus the sign-out wipe). A new **workspace-level policy** (feature and setting, **default off**) forces the **strict profile** for the whole workspace, with browser-side encryption at rest as its core (option (c): server-issued per-device key, HKDF-derived, rotatable = crypto-shred; AES-GCM over segments, overlay, mutations, drafts, details and comments; key in memory, obtained after an online unlock). Everything below the decision (names, numbers, endpoint, table) is my design and marked as a proposal; the numeric strict values are **D-BDB-17, needs owner confirmation**.

| # | Decision | Applied in |
|---|---|---|
| B1 | **Plan gate chosen: Enterprise includes it; Free, Pro and Plus can get it as the add-on `strict_data_rules`** (same mechanism as `docs_collab`, `workspace_addons`). Entitlement key `strict_data_rules`; setting key `security.strict_data_rules` (the owner's short name `strict_data_rules` is the entitlement and feature name; registry keys carry a namespace). Entitlement lost while on: stays on, only switch-off allowed (`write_block` with an exception). Add-on price proposal 49 per workspace per month (**superseded in batch 15: per user, about 15, configurable, owner-approved Nov 21**) | `16-editions-and-plans.md`, `pricing-and-cost-model.md` 2.7 and D-PRC-6, `data-model/06` 13.5a, 24.1, 25, 32.2, `catalogs/addenda/F17-permissions.md` (plan key) |
| B2 | **Strict profile** (one overlay, server-computed, admins may be stricter, never looser): encryption on; `sync.scope_days` at most 30; `sync.max_issues` at most 20,000; `sync.evict_closed_days` at most 14; comment cache off; customers and guests locked to `pii_mode` minimal (staff unchanged: their data is encrypted; interpretation (proposal) of "minimal for customers"); idle wipe 12 h default, cap 72, also embedded; no `persist()`; no blobs or thumbnails; optional `security.strict_local_storage = memory` for shared devices; key rotation 90 days (graceful). Export and print restrictions: flagged future, not built | `browser-database.md` 16.2, 15, `data-model/03` 3.29.1 (note 12, new rows), spec.json |
| B3 | **Key design**: `device key = HKDF(workspace data key generation G, salt, workspace|user|device|epoch)`; per-generation AES-256-GCM subkey in the browser (limits random-IV use); one table `browser_store_keys` stores epoch and salt only; zeroing the salt is the crypto-shred; graceful rotation keeps the previous key 7 days; revoke on sign-out, device removal, session revoke, member removal, ban, policy off, workspace delete; 10 devices per user; unlock rate limits per user, device and IP | `browser-database.md` 16.3-16.7, `data-model/06` section 32 |
| B4 | **Honest limits**: no offline cold start (reload or restart while offline shows a Locked screen; an open tab and any new tab of the same browser keep working), one extra round trip per reload, no protection against same-origin script, metadata ids and queue entity ids stay readable (listed in 16.4), unsent changes on offline devices are lost when the policy is turned off or keys are shredded | `browser-database.md` 16.4, 16.6, 16.11, admin page text, F26 RULE-51 |
| B5 | **Server owner: F17** (sync start-up and policy delivery path), not F19 or F01. Endpoints `POST/DELETE /v1/sync/storage-key`, `GET/PUT /v1/workspace/strict-data-rules`, `POST .../rotate-keys`; atoms: none new (`security_policy.manage` and `.read`, `me.drafts.manage`, `me.sessions.manage`); hook registry for future strict behaviours, none built (server-side export off, shorter token TTL, IP allow-list required, stricter session, UI export/print restrictions) | `features/F17` 4, 8.9a, 10, 14 (D-F17-9), `catalogs/addenda/F17-*.md`, `ui/admin-workspace.md` 6a, `ui/admin-data.md` 3a |
| B6 | **Events (+6)**: `strict_data_rules.enabled`, `.disabled`, `browser_store_key.registered`, `.rotated`, `.revoked`, `.denied`; amendments to `setting.updated.key` and `auth.session_revoked` | `catalogs/addenda/F17-events.md` |
| B7 | **Work units (+8)**: F17-U42 (table, derive, epochs, M), F17-U43 (endpoints, limits, revoke consumers, L), F17-U44 (policy, overlay, delivery, hooks, L), F17-U45 (admin UI, M), F26-U48 (crypto layer, L), F26-U49 (strict profile applier, M), F26-U50 (Locked screen and devices UI, M), F26-U51 (encrypted-case tests and bench, M) = 11.0 session-days; none on the critical path | `features/F17`, `features/F26` |
| B8 | **Spike S13 brief only, not run** (1.0 d): AES-GCM cost on chunk segments, 500-row delta commits, `CryptoKey` over `BroadcastChannel`, unlock round trip, in a worker on Chromium, Firefox and WebKit. 50k-issue cost in `browser-database.md` 16.9 is an **estimate**, marked measurement needed | `spikes/S13-aes-gcm-segment-overhead.md`, `spikes/README.md` |
| B9 | **Test plan for the enabled case** (fake-indexeddb with WebCrypto, canary scan, key loss, wrong key, graceful and shred rotation, offline relaunch with key handoff, policy transitions, server suite, Playwright on three engines) | `browser-database.md` 19, F17 11, F26-U51 |
| B10 | **i18n**: 77 keys (57 `admin.strict.*` and `admin.localdata.*`, 7 `prefs.devices.*`, new namespace `sync` 13 keys): inventory 852 to **929** keys in **16** namespaces | `i18n-keys.md` |

Counts after this addendum: tables 366 to **367** (+1 `browser_store_keys`), columns 5,196 to **5,223** (+27), indexes 814 to **820**, explicit FKs 590 to **593**; units 1,116 to **1,124** (+8), session-days 1,359.0 to **1,370.0** (+11.0); critical path unchanged at **22.0 days (16 units)**; 0 file-ownership conflicts; permission atoms **438** (unchanged); events 817 to **823**; plan entitlement keys 94 to **95**; job kinds **241** (unchanged, the purge rides on `auth.gc_sessions`); diagrams A13 7 to **9** (key flow sequence and key lifecycle states). Open: D-BDB-17 numbers, S13 not run, Locked-screen wording, whether the add-on price is right (the 49 per workspace was superseded in batch 15: per user, about 15, owner-approved Nov 21, configurable; D-PRC-6 resolved).


### Batch 15 (Nov 20): API docs review (F04, F19, F28, conventions) and strict data rules pricing
Owner decisions, binding. **"Take your picks" for all of D-01..D-19** of `review/api-docs/DECISIONS-NEEDED.md`: the recommended option (a) of each item was applied. Plus one pricing correction and one explicit "stays open".

| ID | Answer (option applied) | Applied in |
|---|---|---|
| D-01 | (a) Reveal-once responses are never stored (replay = `409 replay_unavailable`); idempotency scope = workspace + credential + method + route; OAuth request state in its own table; key length 1..255; one key per attempt | `12-api-conventions.md` 6, 7, 18; F00 idempotency, U17; F19 4.1, 4.2; F04 RULE-23; data-model 06 9.4, 01 3.22a |
| D-02 | (a) F02 escalation check at app create, key create, consent and role change (`escalation_forbidden` reused); approver-only role assignment; policy `allow_key_minting_via_api` default **false** | F19 RULE-25/34/35/37, section 6; F02 RULE-14; data-model 01 3.21; unit F19-28 |
| D-03 | (a) Reader-side redaction of payload and response excerpt; URL or header edit clears `include_*`; recheck at send and redeliver; per-type scope table; encrypted stored payloads with an erasure path | F19 RULE-3, 11, 12, 13, 14, 19; data-model 06 4.3; unit F19-29 |
| D-04 | (a) Consent screen for all clients (also `dqc_cli`, `dqc_mcp`), remembered per workspace **and audience**, default scope `read`, grants bound to one workspace and audience | F19 RULE-35, 36, 42; F28 RULE-28; data-model 01 3.22; unit F19-30 |
| D-05 | (a) MCP off by default; once on, **read tools only**; each write tool opted in per tool; annotations published; new tools enter off | F28 3.2, 8.9, U23, U26; data-model 06 5.5 |
| D-06 | (a) Short-lived scoped explorer token (read by default), bucket by credential type, Scalar self-hosted, pinned, CSP | F28 RULE-40, 9.1, `createExplorerToken`; data-model 01 3.21 (`kind='explorer'`) |
| D-07 | (a) `client_id` is only an idempotency token, the server generates the key; generic 409; lookup inside the RLS transaction. **Client-id to server-id map documented** in ADR-012 and F26 (8.4a) | F04 4.2, RULE-36, 8.2, 9.4; ADR-012 amendment; F26 8.4a, **F26-U52 (+1 unit)**; `browser-database.md` `meta[idmap]`; data-model 02 `issues.client_id` |
| D-08 | (a) Strict omit, no placeholders, per-viewer counts, field-registry validation, synchronous narrowing (cap 200, else hidden until done), retired team keys reserved forever | F04 section 6, RULE-2..4; F03 RULE-6; data-model 01 3.12.2 |
| D-09 | (a) `VisibleIssues` typed query plus restrictive RLS or security-barrier view; `WorkspaceTx` for system-pool code | ADR-008 addendum; F19 8.6 |
| D-10 | (a) Separate ops binary `draqen-ops`; `dq` is API-only | F28 RULE-27, 8.8, U19, U20, U22; data-model 06 10.1 (`submitted_via`) |
| D-11 | (a) Design for Lambda: batching behind interfaces, persisted counters, emit-then-aggregate, `NextSyncID` last, chunks of 50 | F04 8.2, 4.7; F19 8.4, RULE-29, 47; F28 8.9 |
| D-12 | per-field etag kept; scalar PATCH never needs the content etag; list returns previews | F04 RULE-40, 4.3 |
| D-13 | (a) F04 core slice then fast-follow; F19a/F19b/F19c; F28 by audience | F04, F19, F28 section 1 |
| D-14 | (a) Fragments are the only contract; `openapi.yaml` generated in CI, not committed; CI lints the merged file; embedded YAML non-normative after paste | conventions top note; **six tooling units added**: F00-U56, F28-U36..U40 |
| D-15 | (a) Bearer plus optional HMAC, uniform 401, IP limiter before lookup | F19 RULE-20, 21 |
| D-16 | DCR stays "built, off", **instance flag only**; `mcp_settings.dcr_enabled` dropped | F28, data-model 06 5.5 |
| D-17 | (a) Refuse merge across customers unless same customer or the existing atom `customer.merge` | F04 RULE-30 |
| D-18 | (a) One shared payload per event and audience, single queue | F19 8.2 |
| D-19 | Recorded as non-goals in section 1 of F04, F19, F28 | those docs |
| Pricing correction | The `strict_data_rules` add-on is **not** 49 per workspace. It is priced **per user**, **about 15 per user per month, owner-approved Nov 21**, and **configurable**: a catalogue price entry (`billing.addon_prices.strict_data_rules`, billing model `per_unit`, quantity = billable seats) set by the instance superadmin in the console, never hardcoded. Enterprise still includes it. | `pricing-and-cost-model.md` 2.7, 5.2, D-PRC-6; `16-editions-and-plans.md`; F25 RULE-55a; PATCH-LOG note on batch 14 |
| D-BDB-17 | **Stays open** (numeric strict values need owner confirmation) | `browser-database.md` 16 |

Also applied (no decision needed): all features off by default (MCP, MCP write tools per tool, DCR instance flag, key minting through the API); error codes `escalation_forbidden`, `key_audience_mismatch`, `registration_disabled` and the generic 409 added to the conventions section 7 list (`replay_unavailable` already there; `Problem.code` is an open string in F19 and F00); conflict wording between conventions, F00, F04 and F19 aligned (idempotency scope, cost handling `cost_exceeded` never retried, error codes); Alternatives, Risks and Non-goals added to F04, F19, F28; review of the F04-U31 cell in `review/api-docs/RESOLUTION.md`; H5 (rename of `F29-mock-coverage.md`) deferred because the mock hub script names the path.

Counts after this batch: tables 367 to **368** (+1 `oauth_auth_requests`), columns 5,223 to **5,256**, indexes 820 to **821**, explicit FKs 593 to **595**, edges 851 to **856**; browser-db store entries +1 (`meta[idmap]`); units 1,124 to **1,134** (+10: F00-U56, F19-28, F19-29, F19-30, F26-U52, F28-U36..U40), session-days 1,370.0 to **1,378.0**; critical path unchanged at **22.0 days (16 units)**; 0 problems, 0 file-ownership conflicts; permission atoms **438**, events **823** (no new catalogue events; new audit actions are `audit_log` rows only). Open: D-BDB-17, S8 re-run for the restrictive-RLS cost, F04-U31 split recommendation, conventions X5, X6, X8, X9 still open, claims about Linear, Jira and the MCP spec still unverified.


### Batch 16 (Nov 20): UI library spike verdicts (SL1 to SL3b), final chart palette
Owner-approved ("do the best") in the SL session; recorded here. Supersedes SL-1, SL-2 and SL-4 above where they differ.

| ID | Answer | Applied in |
|---|---|---|
| SL-6 | **SL1 NO-GO**: keep the own pointer-events engine (dnd-kit rewrite 31.9 KB gz, document listeners; Pragmatic no drag in shadow root; SortableJS board drop wrong) | design-system 4.4, F26-U45 |
| SL-7 | **SL2 charts GO-with-fallback**: `d3-shape` + `d3-array` with own scales (12.2 KB gz; `d3-scale` rejected at 20.87 KB); **SL2 graph NO-GO**: own layered layout with cycle handling | design-system 5.35, 5.24, D-ds-11, D-ds-12 |
| SL-8 | **SL3 jsdiff engine GO** with a `maxEditLength` guard, own viewer; JSON diff `keyOrder: 'ignore'` default (`'respect'` option; arrays always ordered) | design-system 5.36, 5.37, F29 U31 |
| SL-9 | **SL3b Shiki GO, conditional**: `createJavaScriptRegexEngine({target:'ES2018'})`, idle warm-up for diffs of 90 lines or more, plain text first; precompiled grammars rejected. Reverses the SL-4 interim default (Lezer or highlight.js-core) | F29 9.4, U32, D-F29-8, design-system 7.5 |
| SL-10 | **Final chart palette** `#6D86CD #E1760F #2AA775 #BA2B57 #266D8B #8525F2 #D31B0C #8A9099` (min simulated colour-blind dE 12.2; contrast on white 3.53, 3.09, 3.05, 5.88, 5.76, 5.93, 5.34, 3.22 and on `#141517` 5.17, 5.92, 5.99, 3.11, 3.17, 3.08, 3.42, 5.68, recomputed by script; non-text marks, 3:1 only, never text). Supersedes the SL-2 values `#C2890B`, `#0DA1BD`, `#F7660D`. Non-chart status fixes of N19 stay. Mock code not edited: MOCK-TODO 15 | design-system 2.1, 2.4, F26-U05, F23, MOCK-TODO 15, N19 note |

Follow-up **proposals, not decisions**: incremental chart update (resize and legend toggle remount 10 to 35 ms at 100k x 8; candidate unit or note); redo the SL2 "newer chart options" research (UNVERIFIED, search failed HTTP 402); owner real-device checks pending (iPhone touch, VoiceOver, colour filters).

Counts (rerun Nov 20): units **1,134**, session-days **1,378.0**, critical path **22.0 days (16 units)**, 0 problems; atoms 438, events 823, 0 conflicts; tables 368, columns 5,256, indexes 821, FKs 595. No unit size changed by the SL verdicts. Open (listed in `HANDOFF.md` section 5): D-BDB-17; S8 re-run for restrictive-RLS cost; F04-U31 split; conventions X5, X6, X8, X9; H5 rename not applied.

### Batch 16 addendum (Nov 21): strict_data_rules add-on price approved, D-PRC-6 resolved
Owner decision, binding. The `strict_data_rules` add-on price is **approved at about 15 per user per month** (list price, currency per the existing pricing doc convention). The superadmin configures it through the existing add-on price catalogue entry `billing.addon_prices.strict_data_rules` (plan catalog price setting); no per-plan or per-customer override is added because the pricing model has none for add-ons. Enterprise still includes it. Every "UNVERIFIED" or "proposal" mark on this price is now "owner-approved Nov 21"; UNVERIFIED stays on competitor and market claims. **D-PRC-6 resolved.** Open item "add-on price" removed from `HANDOFF.md`.

Addendum (Nov 21): **D-BDB-17 resolved, owner-approved as proposed**: strict `scope_days` <= 30, `max_issues` <= 20,000, `evict_closed_days` <= 14, comment cache off, customers and guests `pii_mode` minimal, idle wipe 12 h default (cap 72), `persist()` never, blobs and thumbnails off, key rotation 90 days, memory mode option. Estimates stay labelled estimates (S13 not run). Also recorded in `HANDOFF.md`: manual checks (keyboard layouts, iPhone, VoiceOver, colour filters) move to build/test as written test cases, not launch blockers; repos on GitHub private under manish96170; Neon key arrives Nov 22; Goldfish re-reviews draqen-api and draqen-ui before Wave 1; order Neon key, spikes, re-review, Wave 1 (F00:U00).


### Batch 17 (Nov 22): UI design review round 2 (D1 to D8), "take your picks"
Owner decision, binding: every item of `review/ui-design-round2/DECISIONS-NEEDED.md` takes its recommendation. Verdicts: `review/ui-design-round2/RESOLUTION.md`; edits: `review/ui-design-round2/APPLY-PLAN.md`.

| ID | Answer | Applied in |
|---|---|---|
| D6 | **Option (c)**: two terms. **First release** = the first-release slice (for our own team); **full launch** = everything planned, released when all of it is finished (Nov 16, `04-phases.md`). "Post-launch" is renamed "after first release" at every site. The `00-vision.md` Non-goals conflict with the worklog, KB, documents and service desk specs is flagged for the owner and not decided | `ui/README-ui-set.md` section 0 and 1, F26 (21, 10.1), F17 10.1, ADR-012, `ui/admin-teams.md`, `ui/admin-workspace.md`, `ui/responsive-pwa.md`, `00-vision.md` |
| D1 | **Option 1**: one rule for the local set (open or updated within `sync.scope_days` of the user's teams, newest `updated_at` first, cut at `sync.max_issues`); F17-U31 stays a prerequisite of F26-U13 (N22 b is not reversed); tiers T1-T5 move to F26 10.1; the N23 size rule (engine on by default only above about 5,000 hot issues, +0.5 unit-day) is written into F26-U13 acceptance; **F30 and F21-U35, U36 leave the counted first-release table** ("after first release, draft"); F30's open holes are entry criteria (F30 1.5); the F30 decisions (batch 13) are not reversed | F26 2.3, 8.8, U13, R-F26-1, 10.1; `ui/README-ui-set.md` section 2; ADR-012 sizing check; `browser-database.md` 15; F30 1.5 and section 10; F21 10.1; `tools/work-units/build.py` (`DEFERRED_DOCS`) |
| D2 | **Option (a)**: one idempotency key per logical mutation; network retries reuse the key; a changed body gets a new key. D-01 is not changed. The API side (`12-api-conventions.md` section 6, F04 RULE-23, F04-U14, F04 checklist) is applied by the API writer | F26 8.4 (Mutation shape, 8.4a), ADR-012 item 10 |
| D3 | **Option (a)**: a `null` or throwing `tokenProvider` gives `blocked_auth` (data kept, sync and queue paused). Wipe only on host sign-out, membership 403, realm or user change, `SCHEMA_VERSION` downgrade, or a user action after the prompt. Forced host sign-out loss is accepted. Test added to F26-U18 | F26 RULE-7, RULE-24, 9.2.8, U18, D-F26-5 |
| D4 | **Option (a)**: the proposed page tiers (L, P, T) are adopted as defaults in `ui/README-ui-set.md` section 1b; routes that needed an owner pick carry the proposed value marked "default, owner may change"; the generated inventory has a Tier column | `ui/README-ui-set.md` 1b, `tools/pages-inventory/build.py`, `13-ui-pages-inventory.md`, a Tier line in each P or mixed spec |
| D5 | **Option (b)**: front page with the objective from `00-vision.md`; metric target left "owner TBD". Decision rows S1..S9 and A1..A4 of batch 13 get the prefix `B13-`; the query-language reference F12 becomes F07 in `ui/issue-list.md` and `ui/views-search-home.md` | `ui/README-ui-set.md` section 0, this file |
| D7 | **Keep all as decided** (realtime resolver, pseudo-locale and RTL CI, own React copy, per-channel poll, catalyst items, encryption units). The resolver text moves to 10.1 only if touched; no reversal. The claim "a 304 costs no Lambda duration" is marked unverified | F26-U34 |
| D8 | **All picks**: role list: `ui/admin-access.md` section 2 wins (12 roles), ADR-008 is **Accepted**, "Product manager" is the one name; dashboards are server-first (header is not a core adapter); copy-link in read-only archived view has no chord (command-menu entry only); the fullscreen host scroll lock is removed (F26 RULE-6) | `adr/008-authorization.md`, F00, `11-data-model.md`, F26 616, `ui/dashboards.md`, F30 section 9, F26 RULE-6 and `fullscreen` row |

Also applied (no decision needed): all "apply now" groups of `APPLY-PLAN.md` part A: the generated inventory template and route cells, 08 (`Mod+;` to `Mod+Shift+Space`, `H` in the inbox, K1 wording, legend), design-system (`em` tokens, pointers, history, one budget table, kit-only checklists, code blocks), F26 (client ids, inline engine, history tags, headings, tests and DoD, file trees and pseudocode), ADR wording, one shared `ui/data-access.md`, blank lines before the table-swallowed lines, stale counts. Not applied (outside `docs/`): `draqen-ui/size-limit.json` and `perf-budget.json` (A8); the numbers to use are in `design-system.md` 7.5 (first-load hard cap 180 KB, target 160 KB; the worker core counts toward the first-load gate).

Counts (rerun Nov 22): units **1,114** (was 1,134: F30 18 units and F21-U35, U36 are after the first release), session-days **1,353.5** (was 1,378.0), critical path **22.0 days (16 units)**, 0 problems; atoms 438, events 823, 0 conflicts. The U13 size rule (+0.5 unit-day) is not counted: U13 stays M.



### Batch 18 (Nov 22): API docs review round 2 (conventions, F04, F19, F28), "take your picks"
Owner decision, binding: every item of `review/api-docs-round2/DECISIONS-NEEDED.md` takes its **recommended** option (R2-S1..S7, S11, X1..X6, O1..O7, O9..O12; R2-O8 is unused), plus all 20 "apply now" groups AN-01..AN-20 of `APPLY-PLAN.md`, applied in the plan's order. Verdicts: `review/api-docs-round2/RESOLUTION.md`; edits: `review/api-docs-round2/APPLY-PLAN.md`. Also finished here: the D2 clause of batch 17 on the API side (one idempotency key per logical mutation; a changed body gets a new key; network retries resend the same key).

| ID | Answer | Applied in |
|---|---|---|
| R2-S1 | **(a) rotate is minting.** Escalation check on the rotator's atoms versus the key's current effective atoms, plus `allow_key_minting_via_api` (default false) on create and rotate of keys, apps, client secrets, consents; `x-mints-secret` on every secret-returning operation, lint rule F28-U02 | F19 RULE-25, 28, section 6, 4.2, F19-28, F19-39, F28-U02, conventions 7, 12 |
| R2-S2 | **(a) event reference closure**: `eventproj` writes the strictest referenced level into `ctx.security_level_id`; 22-type test matrix; a type without a passing row is not deliverable (fail closed) | F19 RULE-2, 13, 8.2, 8.3, F19-08, F19-22, `catalogs/addenda/F19-events.md` |
| R2-S3 | **Rollups and `demand.*` dropped from launch; viewer-computed counts; generic `409` (no ids, no counts) for cascades and graph limits; `resolveVisible` first, uniform `unknown_reference`; invisible team in `getCreateContext` is `404`** | F04 4.1, 4.5, 4.8, 4.10, RULE-7, 26, 32, 8.2, 9.9a, U17, U35 |
| R2-S4 | **(a)** `mcp_settings.include_restricted`, `include_internal` (default false), one facade `internal/mcp/facade` | F28 3.2, RULE-29, 31, U23..U26, data-model 06 5.5 |
| R2-S5 | **(a)** `/mcp` accepts only `audience='mcp'` keys and grants; session, `explorer` and `api` keys get `403 key_audience_mismatch`; credential-kind by endpoint matrix; consent keyed on scope set | conventions 7.1, F28 RULE-28, R-F28-4, F19 RULE-35 |
| R2-S6 | **(a)** `target_count` only, `args_hash` dropped | F28 3.2, 4, RULE-36, data-model 06 5.6 |
| R2-S7 | **(a)** stub delivery rows, symmetric internal enabler re-check (`webhooks.internal_enabler_lost_access`), opt-ins cleared and hook disabled (`owner_removed`) on member removal | F19 RULE-12, 31, 4.2, 5, F19-29, F02 consumer note, data-model 06 4.1 |
| R2-S11 | **(a)** D-08 wins: the hidden-count figure is not launched; `security.show_hidden_counts` default false | S1, F23, data-model 02, 03, 04 |
| R2-X1 | One visibility sentence adopted (conventions 12, ADR-008 addendum); F04 backstop unit F04-U36 (fail closed on unset GUC); oracle suite unit **F00-U57** | conventions 12, ADR-008, F04-U36, F00-U57 |
| R2-X2 | Secret-bearing operations are minting (one statement) | conventions 12, F19 section 6 |
| R2-X3 | Replay stores ids only and re-reads under the caller's predicate; canonical hash (JCS, route template, path parameters; raw-bytes fallback UNVERIFIED); chunk atomicity (chunks of 50, results recorded in the claim row, cap 250); `x-write-envelope: issue-family\|bare` on every write operation of F04, F05, F17, F19, F28; backward pagination dropped for launch | conventions 4, 6, 18, F04 RULE-23, 4.7, U14, F00 `platform/idempotency` (U17), data-model 06 9.4 |
| R2-X4 | **(b)** doc normative per fragment until the paste check is green, switch dates in `contract/PASTE-LOG.md`; `ci-cd.md` aligned (N4) | conventions top, F04 4.12, F19 4.2, F28 4, `ci-cd.md`, `draqen-api/contract/README.md`, `PASTE-LOG.md` |
| R2-X5 | **(a)** slice tags, per-slice DoD, CI dependency script in `tools/work-units`; **API v1.0.0 = F04 core + F19a + F19c + F28a + MCP read tools** | all three unit tables, section 1 and DoD of F04, F19, F28, `tools/work-units/build.py` |
| R2-X6 | Serverless profile items marked measure-first (S8 re-run list: restrictive RLS cost, `workspace_sync` at 200 tx/s, per-`Admit` upsert, claim latency, 250-item batch); edge limits, in-container lease, persisted bucket only for key and OAuth, workspace aggregate bucket, `requests` and `endpoint` enforced and `complexity` in shadow, declared costs only for sync, SSE, query and count; per-workspace MCP cap and reserved concurrency; no per-plan annotation in the embedded spec (`GET /v1/capabilities`) | F19 8.4, RULE-43, 45, 47, F28 8.4, 8.9, RULE-35, 39, conventions 8, data-model 06 13.8 |
| R2-O1 | **(a)** `issues.content_version` (trigger-owned); `version` bumps on scalar changes only | data-model 02 3.6, F04 RULE-22, 40, 4.4, F05 `PUT /content` |
| R2-O2 | **(a)** numbers may have gaps; allocate just before the insert after validation and the gate dry-run | F04 RULE-1, 8.2, U04, U07, conventions 2 |
| R2-O3 | **(a)** instance flags `f19.explorer`, `f19.incoming_webhooks`, `mcp.enabled`, `explorer.enabled` default off | F19 section 13, F28 section 13 |
| R2-O4 | **(a)** OAuth refresh grace removed; reuse revokes the grant; SDKs persist the new refresh token before returning | F19 RULE-36, 8.7, F19-30, F28 8.5 |
| R2-O5 | **Explorer in a sandboxed opaque-origin iframe**, token by `postMessage`, no API-key input, `explorer` Principal kind, tokens denied on `x-mints-secret` operations and `createExplorerToken`, mint limit 10 per session per hour (proposal); MCP customer-visible writes (`save_comment_public`, `save_customer`) as separate opt-in, remote images stripped, derived idempotency key for `save_*` (proposal), presets `read_only` (default), `triage`, `support`, `full` | F28 RULE-32, 40, 9.1, 9.2, U09, U29, U41, F26 R-F28-8 |
| R2-O6 | **(a)** second policy key `allow_webhook_create_via_api` (default false); `allow_key_minting_via_api` no longer covers webhooks | data-model 01, F19 RULE-25, section 6, F19-28 |
| R2-O7 | **(a)** `ClaimDue()` returns ids only; payload and secret load inside `WorkspaceTx`; shared payload table `webhook_event_payloads`; queue-only dispatch with a 5 minute reconciliation sweep; per-hook circuit breaker and fairness; erasure shreds the shared object | F19 8.2, 8.5, F19-08, F19-09, F19-29, data-model 06 4.3, 4.3a |
| R2-O9 | **(a)** conventions cut to cross-cutting rules; history moved to the decision log below; "earlier version said" phrases removed from normative text; oversized bullets split | conventions, F04, F19, F28 |
| R2-O10 | **Non-goals** for all except the SDK `/v1/sync` helper and manual-order write (deferred, after v1); one "not in v1" table per doc | F04, F19, F28 section 1 |
| R2-O11 | **Keep `403`, uniform** for workspace mismatch and unknown slug | conventions 1, F19 section 6, F28 RULE-8 |
| R2-O12 | Sync guide renamed `incremental-sync.md`; `sync.pull` deferred (no F28-U41 helper unit) | F28 9.4, U47 |

AN-01..AN-20 applied (timestamp unit in milliseconds, one timestamp and replay rule, usage log contract matches the table, RULE-28 rewritten, F04 error codes and YAML nits, batch wording, slices, F19 contract nits, glossary, format nits, backstop unit, narrowing owners and alarm, outbox drain, CLI host binding, guide rename, risks mitigation column, tenant-safety block).

**Deviation from the plan, recorded:** the split halves of units use new numeric ids instead of letter suffixes (F04-U37 undo, U38 merge, U39 ff contract pass, U40 hints, U41 sub-issue host; F19-31..39; F28-U41..U47) because the work-unit parser resolves numeric ids; the original unit keeps the core or a-slice half. The shared payload AAD binds `workspace_id` and the payload id (not the delivery id) because one object serves many deliveries.

Not applied here (outside `docs/`): the 35 `draqen-api/contract` fragments stay placeholders until R2-X4 runs (F00-U56, F04-U01, F19-01, F28-U01, F28-U39); `draqen-api/contract/README.md` and `PASTE-LOG.md` are stubs. No code changed.

Counts (rerun Nov 22): units **1,137** (was 1,114: +6 F04, +9 F19, +7 F28, +F00-U57), session-days **1,368.0** (was 1,353.5), critical path **22.0 days (16 units)**, S/M/L 220/580/337, 0 problems, 0 file conflicts, 0 slice violations; atoms 438, events **825** (this line said 823; 825 is the `merge.py` count verified Nov 23), 0 conflicts; tables **369** (+`webhook_event_payloads`), columns **5,275**, indexes **822**, FKs 595, 0 old-name hits.

### Batch 19 (Nov 22): Goldfish round 3, triage A (data model 01, 02, 06 and F06), "take your picks"
Owner decision, binding: every item of `review/round3/triage-a/DECISIONS-NEEDED.md` takes its **recommended** option (DEC-1 A, DEC-2 A, DEC-3 A, DEC-4 as listed, DEC-5 "apply now" first, then A; Q1 to Q10 recommended answers). Applied in the order of `review/round3/triage-a/APPLY-PLAN.md`. Cross-doc consequences for the next writer: `review/round3/triage-a/HANDOFF-TO-B.md`.

| ID | Answer | Applied in |
|---|---|---|
| DEC-1 | **A. One grant matrix.** No runtime role or function owner has BYPASSRLS. `draqen_app` NOBYPASSRLS; `draqen_system` NOINHERIT with column grants and explicit `TO draqen_system` policies (relay, claim, scheduler, partition upkeep, sealer); tenant work after `SET LOCAL ROLE draqen_app` plus `app.set_context`; privileged modes (`draqen_bulk_import`, `draqen_security_assign`, `draqen_security_override`, `draqen_support_access`) are NOLOGIN roles, not GUC flags; the GUC is a bug guard, not a boundary (the "revoke set_config" idea is dropped); `draqen_authn` moves to migration 0006; definer-function inventory with `SET search_path` and `REVOKE ALL FROM PUBLIC`; policies fail closed with `nullif(current_setting(name, true), '')`; `identity.list_workspaces_by_id` replaces the second `workspace_members` policy; no tenant `SELECT` on `outbox`; `support_access_grants` only through definer functions | `data-model/01` 3.0, 3.0.1, 3.0.3, 4.5, 9; `02` conventions; `06` shorthand and roles, 9.2, 30.8 (06d), 28.3 (06b); `adr/011` Roles row; `adr/001`; F00 U58 to U61 |
| DEC-2 | **A. Global lock order** (table in `02` 3.1, step 8 = `NextSyncID` last); `audit.write` before it and an async sealer (`workspace_seq`, `prev_hash`, `row_hash`, `sealed_at` in an hourly batch); per-user cursor for user-private state; `authz_version` split into `roles_epoch` plus per-subject `authz_epoch` read in the `app.set_context` return; counter-only updates allocate no `sync_id`; `issues.sync_id bigint` nullable, `fillfactor` 85, index 45 kept; lock-order test and lint; F06 status guard with `FOR KEY SHARE` | `02` 3.1, 3.6, 3.6.4; `01` 3.1, 3.1.2; `06` 9.5, 12.1, 12.2, 13.7; `F06` 8.2, F06-41; F00 U62 to U66 |
| DEC-3 | **A. Three retention classes** S, M, L per partition family; per-workspace knobs only for `notifications_read` and `audit_log`; hold-aware drop with copy-out to `<table>_held`; `audit_payloads` out of the hash chain; `notification_keeps`; `erasure_targets` registry and redaction job; default-partition gate; PART-D 30 days ahead; the 365-day `rule_runs` setting is reversed (M, fixed 90 d). Legal wording is marked "needs counsel review" | `06` 14.1, 14.2, 14.3, 14.5, 12.2a; `02` 3.24, 3.26; `01` 3.9; F00 U67 to U70 |
| DEC-4 | **Tags and splits.** Every table tagged launch, GA or later (01: 27/10/8; 02: 31/3; 06: 57/57/23 after one new table); `06` sections 28 to 32 split into `06b-account-lifecycle.md`, `06c-code-reviews.md`, `06d-multi-company-control-plane.md`, `06e-archive-tiering-and-browser-keys.md` (domain key 06 kept); F06 split into F06a (workflows, gates; file name kept) and F06b (`F06b-fields-and-field-config.md`), numeric ids only (new unit F06-41), trim list applied; `issues` SLA, demand and reply columns moved to 1:1 `issue_support` and counters to `issue_stats`; `account_identifiers`, `trial_abuse_signals`, `automation_detections` cut until legal sign-off (removed from migrations 0024 and 0029 and from the DDL; proposal text kept under "Legal sign-off required"); F06 header sections added | `data-model/02` 0, 3.6a, 3.6b; `06b` to `06e`; `F06`, `F06b`; `db/extract.py` (tier, FILES) |
| DEC-5 | **Apply now first, then A.** All 21 failing DDL statements fixed in place, then the generated DDL moved to `db/ddl/0N-*.sql`, read by `extract.py`; PG16 apply check `db/ddl-check/check.py` in `build.sh`; migration manifest `db/migrations-order.md` with lint; 0023+ patches collapsed into the baseline; extractor fixes (INST tables without `workspace_id`, `oauth_tokens`, PK parsing of `issues` and `mcp_usage_log`, blank-type columns 0) | `db/`, `data-model/01` 9, `06` 22 |
| Q1 | IdP linking by email only for a verified domain or a trusted issuer; a tenant realm never sets `email_verified_at` | `01` 4.6 step 3, `auth_realms.verified_at` |
| Q2 | Revoke keys, grants, sessions on remove and suspend; no revival on unsuspend | `01` 4.6 |
| Q3 | Granter must hold every atom granted at that scope; `owner` never eligible | `01` 4.6 |
| Q4 | Seeded rules and `system`, `git_mapping`, `channel_route` rules are exempt from the Free quota | `06` 13.7 |
| Q5 | `tenant_data_keys` for payloads, one shared helper for config secrets | `06` 14.5 |
| Q6 | Keep `f06.gates_enforce` with a 24 h expiry and one audit row per use | `F06` 13, 15 |
| Q7 | Role deletion blocked while a transition references the role | F06-41 |
| Q8 | Estimate scale on the team with a conversion job on change | handed to B (F05 owner) |
| Q9 | Webhook spec: `06` 4.1 and 4.3 say "F19 normative" | `06` 4 |
| Q10 | Non-interactive gated moves fail without partial writes and surface on the run log | F06-02 |

### Conventions page decision log (moved from `12-api-conventions.md` sections 18 to 21, batch 18)
Open and resolved conflicts of the conventions page:

| ID | Conflict | State |
|---|---|---|
| X1 | Write wrapper `{success, entity, last_sync_id}` versus bare objects | **resolved batch 18 (R2-X3)**: documented split, `x-write-envelope: issue-family\|bare` per operation |
| X2 | `updated_at` and `archived_at` on every resource | resolved Nov 20 (batch 15): editable or archivable resources carry both; credential-like resources carry lifecycle timestamps |
| X3 | Idempotency on POST only versus POST and PATCH | resolved Nov 20 (batch 15): POST and PATCH, scope includes the credential, reveal-once never stored |
| X4 | Webhook replay protection | resolved Nov 20 (owner): signed `Draqen-Delivery-Attempt`; signature over `delivery.attempt.timestamp.body` |
| X5 | `entitlement_required` 402 (F19) versus 402 or 403 (F00) | **open, owner to confirm.** Implementation default (PR 1, batch 21): 403, 402 only via instance config `api.entitlement_status`; not a decision |
| X6 | Write cost 5 + 0.1 per field (F19) versus 2 (F21) | open |
| X7 | Cost cap | resolved Nov 20 (owner): multiplier per parent object, rejected before execution with `cost_exceeded` |
| X8 | Tie rule for equal gate `position` | open, owner F06 |
| X9 | Backward pagination promised, forward-only in F19 | **resolved batch 18 (R2-X3)**: dropped from conventions for launch |
| X10 | ADR-010 text (`pageInfo`, `lastSyncId`, SDK list, cost formula) stale against the conventions page | open, ADR not edited |

Review findings of November 20 (Goldfish, `review/api-conventions/`): 1 gate undefined (defined, F06 4.3 normative); 2 `openapi.yaml` missing (source-of-truth note, D-14); 3 drift from F19 (aligned, F00, F04, F19 own the values); 4 timestamp versus retries (F19 D-F19-5, X4); 5 cost cap (X7); 6 `last_sync_id` (F17 8.7); 7 sections 14 and 15 (moved to F21 section 16 and F25 section 17); 8 alternatives, risks, limits (sections 16, 17). Owner decisions applied on the page: batch 11 (D-F21-15, X4, X7) and batch 15 (D-01..D-19: idempotency scope, error codes, X2, X3, contract source).

## Batch 20 (Nov 22 2026): round 3 triage B, S1, F05, F17, F21, F30 ("take your picks")
Owner decision, binding: every item of `review/round3/triage-b/DECISIONS-NEEDED.md` takes its **recommended** option; all 15 mechanical groups AB-01 to AB-15 applied, then the verify step AB-16. Writer A's decisions (DEC-1 roles and RLS, DEC-2 lock order, DEC-3 retention classes, DEC-4 tags) are binding for the text. The batch 19 "template" row of the apply plan is this batch 20.

| ID | Answer | Applied in |
|---|---|---|
| R3B-S1 | (a) one leak rule and a 30-row leak matrix owned by S1; relations omit hidden far ends; mentions resolved per viewer, no probe | S1, F05, F14, F22, F23, 02 |
| R3B-S2 | (a) atomic narrowing; notifications store ids, never titles | S1, F17, F04, F05 |
| R3B-S3 | (a) core slice; single `security.level.assign`; default level always applies; fast-follow list after first release | S1, F22, F04, 02 |
| R3B-S4 | (a) wake-only frames; every channel authorised; no head for customers and guests | F17, F26 |
| R3B-S5 | (a) deny by default for machine egress; scheduled exports exclude restricted rows; excluded count to the exporter only | F21, S1, F23 (F18 flag: UNVERIFIED, F18 not read) |
| R3B-L1 | (a) per-user inbox cursor plus load gates; `NextSyncID` last | F17, F26 |
| R3B-L2 | (a) coalesced autosave events, `FOR NO KEY UPDATE`, `ApplyTx` | F05 |
| R3B-C1 | (a) slices a, b, c; F17c (U42 to U45, F26-U48 to U51) confirmed after first release | F17, F26, build.py |
| R3B-C2 | (a) F05 slices; U11 owned by F04; U31, U32 after first release | F05 |
| R3B-C3 | (a) F21 sequencing; U38 to U40 after first release; U31, U32, U34 tagged after | F21 |
| R3B-R1 | (a) per-issue key, 30 and 35 day proposals, hot-log scrub, one F17 retention table | F30, F17, F21, F22 |
| R3B-A1 | (a) measure first, 80% threshold proposal, levelled issues never tiered | F30 |
| R3B-A2 | (a) auto-unarchive for inbound writes, maintenance allowlist | F30 |
| R3B-I1 | (a) header only for the job credential, separation of duties, revalidation in the chunk; new unit F21-U37 | F21 |
| R3B-O1 | (a) file binding to the uploader | F05 |
| R3B-O2 | (a) inline anchored comments after first release (F05-U32) | F05 |
| R3B-O3 | (a) customer uploads scanned; `files.scan.enabled` cannot be off while customers is on | F05 |
| AN-12 | `NULLS NOT DISTINCT` on `ux_issues_client_id` (PostgreSQL 15 or later) | 02 |

Mechanism: unit tables of F05, F17, F21, F26 gained a `Slice` column; `tools/work-units/build.py` does not count units tagged `after` (and F17 and F26 slice `c`), and checks the slice order (F05 a=b, F17 a=b<c, F21 a=b=c). Removed: table `field_requirement_exemptions` and the backfill strategies `exempt` and `block_publish` (F06b trim list). Numbers: `build.py` 1,142 units, 1,369.5 session-days, critical path 22.0 d (16 units), 0 problems (221 S, 587 M, 334 L); 16 units not counted ("after first release", 17.0 days); `db/build.sh` 371 tables, 5,256 columns, 810 indexes, 593 explicit FKs, DDL check 0 errors, Mermaid 34/34, explorer 29/29.

## Batch 21 (Nov 23 2026): F00-U00 frozen interfaces, PR 1 (`draqen-api` main `76833b7`) after two independent reviews
No owner decision was made or changed. The code under `internal/platform/*/iface.go` is now the frozen contract and the docs were aligned to it (`review/pr1-f00-u00/`).

| ID | Result | Applied in |
|---|---|---|
| PR1-R1 | Review 1 (REVIEW.md): 14 findings, 14 confirmed (B01 staged `Unit` with `Seal`, B02 epoch pair, B03 checkpoints, M01 `App.Files` removed, M02 `identity.*` types in tenancy, M03 queue batch types and error-returning `Delivery`, M04 `Cost.Total/Count`, M05 to M09 fakes, N01 forward-only `Pagination`, N02 `NextSyncID(ctx, tx, n)`) | F00 2.2, 06 9.5 |
| PR1-R2 | Review 2 (REVIEW-2.md, evidence-first, failing-before tests): 11 confirmed incl. 1 new, **1 rejected (M06: the SQS port needs no Subscribe, Lambda uses the event source mapping)**. R2-B01 lease and fencing (`Key`, `Claim`, `Extend`, `Options{Lease}`), R2-B02 epochs per transaction (`db.TxInfo`, `ErrNoTxContext`, no `Actor.Epochs`), R2-M01 `Items(n)` = n units, R2-M03/M08 checkpoint atomic and before `Seal`, R2-M04 `replay_unavailable` from `Begin`, R2-M07 `apperr.Policy`, bootstrap package was gitignored | F00 2.2, U17, U66; 06 9.4; F04 4.7, U14; conventions 7 and 8; repo-layout |
| PR1-D1 | **Deferred:** `authz.Plan` exposes no L3 terms for `visibility.LayerProvider`; the `Terms()` accessor must be agreed by U10 and U11 before U10 starts (adding it later breaks every `Plan` implementation) | F00 2.2 authz |
| PR1-D2 | **Deferred (owner):** module path `github.com/manish96170/draqen-api` (was `github.com/draqen/draqen-api` in `repo-layout.md`; docs now follow the code), Go 1.26 toolchain pin, `db.Config.Profile` zero-value fail-closed behaviour | repo-layout, ci-cd, F00 2.2 |
| PR1-D3 | **Deferred:** `files.Presigner` and `App.Files` to F05-U05; X5 stays open (default 403, 402 by instance config) | F00 2.2, conventions 7 |

## Batch 22 (Nov 23 2026): Wave 1 batch 1 merged into `draqen-api` main `91544a1`
No owner decision was made or changed. Merge order U01 (#3), U02 (#2), U03 (#5), U04 (#4), U42 (#6), merge commits, no conflicts. Each PR had one independent GPT-6.1 Terra review, then one evidence-first fix round (failing test first, fix only what reproduced). Reviewers found real issues in 5 of 5 PRs. Cross-PR wiring was done by the merger: U02 `reqctx.WithMeta` calls `clock.WithContext`, `MetaFrom` and `ForJob` use `clock.System()` and `ids.New()` (UUIDv7).

| ID | Result | Applied in |
|---|---|---|
| W1B1-U01 | `fracindex` max length 64 (F08 8.2): `Between` panics, `TryBetween`/`TryBetweenN` return `ErrTooLong`. `clock.WithContext` added; `ids` has no `iface.go` | F00 2.2, F08 8.2 |
| W1B1-U02 | `Forbidden` generic, additive `ForbiddenExplained` (Authz.Require must call it); `IsSystem` needs system actor type and nil user, worker `UserID` is the run-as user; constraint allowlist `RegisterConstraint`; `key_minting_disabled`, `account_banned` added (403) | F00 2.2, F19:151, F19 RULE-25 text |
| W1B1-U03 | Generators read merged YAML, `catverify` re-runs `merge.py`; `Event` gains NotifyRule, Consumers, Audit, Topics, visibility decode; 825 events, 438 atoms, 95 entitlement keys; CI needs docs checkout and `python3`; generated Go not committed | F00 8.13, events count |
| W1B1-U04 | Unknown `x-*` is an error; `ResponseSchemas` string `status:Schema[\|Schema]` with `inline`; `x-idempotent: claim-only`, POST/PATCH default true; negative `x-rate-cost` rejected; `platform.yaml` Internal description quoted (YAML doc bug, F00:885) | F00 7, 8.13, 12 |
| W1B1-U42 | Intentional additive change of frozen `db/iface.go`: `TxOptions.Placement`, `TxOptions.ReadOnlyHint`, `Config.Router`; `Placement.Epoch` via `Resolve`, **rejected** as a `Resolver.Epoch` method; router keyed by (ref, role) with `ErrNoRoute`; minimal types `PoolStat`, `Key`, `Sealed`, `RunPlan` and others now frozen | F00 16.2, U42 card |
| W1B1-F1 | New follow-up units **F00-U72** (freeze `fanout`, S, dep U42, dep of U49) and **F00-U73** (freeze `tenantcache.Key`, S, dep U42, dep of U48): not in the U42 card file list (review M01). Numbering note: U48 and U49 already existed (tenant KMS and cache keys, fan-out runtime) | F00 table |
| W1B1-O1 | **OPEN, proposed, awaiting owner:** M04 gate schema. F00 `GateInfo{RuleID, Message, Missing}` versus F06 4.3 and 12-api-conventions `gates[]` (`transition`, `gate_id`, `gate_type`). Proposal: F06 and the conventions win, additive `GateFailure` builder, `GateInfo` kept as legacy | F00 2.2 note |
| W1B1-O2 | **OPEN, proposed, awaiting owner:** U03 `Topics` derived per event from its codes instead of a pattern table. Proposal: keep per event | F00 8.13 |
| W1B1-D | **Deferred:** scheduler origin mapping for `ForJob` (no `scheduler` actor_type, S9); committing generated Go; owner and billing exceptions for suspended and pending_deletion statuses (U47); normalising fragments that use `x-rate-limit-cost`, prose `x-rate-cost`, `x-internal`, `x-draqen-*`, `x-atom` (U56/F28); flaky baseline `testkit/TestQueueKeepsOtherQueuesAndDeliversLivePublishes`; 122 spectral warnings (servers, contact, description) | F00, work units |

Counts: units 1,142 to **1,144** (+F00-U72, U73), session-days 1,369.5 to **1,370.5**, critical path unchanged at **22.0 days (16 units)**, 0 problems, 0 file conflicts; atoms 438, events 825, 95 entitlement keys, 0 conflicts.

## Batch 23 (Nov 23 2026): skip list and sequence tracker (owner request)
Owner request, no decision changed: keep a separate list so that at any time we know what has been skipped, deferred or held back from the plan, and in what sequence. Nothing in the plan, the unit counts or any default changed.

| ID | Result | Applied in |
|---|---|---|
| SK-1 | New `build/SKIP-LIST.md`: (1) units not in the counted first release, generated (36 units, 41.5 days: 16 `after` units of `build.py`, the 18 F30 units, F21-U35 and U36); (2) units held back from Wave 1 batches 1 and 2 (15 rows); (3) units needing Neon, AWS or CDK with their spike gates and state (9 gates, 56 gated units plus F30); (4) spikes and reviews not run or skipped (20 rows, incl. S11 brief missing, S12, S13, F12 collab confirmation, manual checks moved to the build and test phase, counsel review, Goldfish round 4); (5) deferred, rejected or open findings (44 rows); (6) open owner decisions with the proposed pick (22 rows) | `build/SKIP-LIST.md` |
| SK-2 | New `build/SEQUENCE.md`: waves and batches with status, critical path (22.0 days, 16 units), dependency levels, and what each skipped item unblocks | `build/SEQUENCE.md` |
| SK-3 | New `tools/work-units/skiplist.py` regenerates the unit-based parts from the feature tables, `work-units.json` and `spikes/reports/`; fails if a skipped unit has no group, if it disagrees with `build.py`, or if a unit is both counted and skipped; `--check` for CI. Hand-written parts sit outside the GENERATED markers | `tools/work-units/skiplist.py` |
| SK-4 | Review-hub card "Skip list and sequence" in the delivery step | `draqen-mock-ui/scripts/hub/cards-b.mjs`, `npm run hub:sync` |

Facts recorded while building the list (no decision): the Neon key promised for Nov 22 is not recorded as received; SL3b was run (report present), the HANDOFF line "SL3b written, not run" is stale; F28-U24 was dropped from batch 1 and is not merged; the Goldfish re-review of the repos (Nov 21 item 5) has no record of having run.

## Batch 24 (Nov 23 2026, later): Wave 1 batch 2 merged into `draqen-api` main `bdf8ce6`
Eight PRs merged after independent GPT-6.1 Terra review and evidence-first fixes (#7 U73, #8 U72, #9 U41, #10 U56, #12 U25, #11 F27-I47, #13 U08, #14 U05; `review/wave1-batch2/MERGE-REPORT.md`). The docs now match the merged code. Every item below that was an owner question stays a PROPOSAL awaiting owner; the autopilot picks in the RESOLUTION files are not owner decisions.

| ID | Result | Applied in |
|---|---|---|
| W1B2-1 | Docs synced to the code: U05 (privileged-role refusal on connect, system pool only for worker, scheduler and test, role and GUC reset, `view_as_session_id` forward, 4 reviewed timeouts), U08 (error code rules, CORS applied once, static path then method, body cap for unknown length, Bind rules, stream pin), U25 (rules, `entities.yaml` format, `//authz:public`, allow-list rules), U41 (jsonschema validation, YAML only, `emit_i18n.go` dropped), U56 (ten responses with nine convention headers, `setting_disabled`), U72 (`DefaultPlacementTimeout` 30 s, `Result`, `SkipReason`), U73 (`MustKey` and `Key`, error key rule), I47 (`GenerateDEK` takes `aad`, `Caps.Validate(flags, limits)`) | `features/F00-platform-kit.md` (rows, 2.2, 16.2), `features/F27`, `portability.md` 3.7, `12-api-conventions.md` section 7, F17 and F30 key wrapping citations |
| W1B2-2 | Keybox names reconciled to the real `Box` methods (`GenerateDEK`, `Unwrap`, `Rewrap`); F17 and F30 no longer cite `WrapDataKey` or `UnwrapDataKey`. PROPOSAL: F30 uses `tenantkms.Seal` and `Open` (recommended); a later `Box.Wrap` is the alternative | portability 3.7, F17 line 79, F30 line 86 |
| W1B2-3 | **OPEN, proposals awaiting owner:** `Router.Probe(ctx)` on the frozen `Router` (U05 M04); `Deps.Middleware` additive slice (U08 M13); `lintkit` package approval, `allow.baseline` 1 to 4 and flag exemptions beyond the four F00 keys (U25 N02, M07); M06 auth entry point with U23 and identity; M05 `is_admin` from identity; scheduler timeouts 60 s statement and 5 min wall; F00-U48 `key.go` ownership (limited to the guard helper in the batch 3 card); M04 gate schema and U03 `Topics` (batch 22 items, unchanged); 30 s default, `Result` and `SkipReason` shapes, `SkipCanceled` (U72); `MustKey` blessed in the spec and the cache boundary must reject error keys (U73); F00-U41 shared decoder; renames of `f21-data.yaml` and `f22-*.yaml` | `build/SKIP-LIST.md` O18, F00 16.2 note |
| W1B2-4 | Generator `-check` on main needs the generated files (not committed): CI must generate, then check, and run `eventcat` and `permcat` first against a pinned docs revision. Recorded as unit F00-U77 (proposal) | F00 U77 row, `build/SKIP-LIST.md` O9 |
| W1B2-5 | New follow-up units (numeric ids, proposals): F00-U75 contract dedupe (M, 1.0; U04 generator resolves external response `$ref`, `platform.yaml` drops 31 duplicate components; before F28-U01), U76 shared registry decoder (S, 0.5), U77 CI wiring (S, 0.5), U78 spectral baseline (S, 0.5; 141 warnings measured), U79 allow-list burn-down (S, 0.5; baseline 4 toward 1). F00-U74 stays a reserved id for the fragment extension normalisation proposal (no row) | F00 table, `tools/work-units/*` |
| W1B2-6 | Numbers: 1,149 units, 1,373.5 session-days (+5 units, +3.0 days, not on the critical path), critical path 22.0 days (16 units), 0 problems; 438 atoms, 825 events, 0 conflicts | `build.py`, `merge.py` |
| W1B2-7 | Batch 3 proposal: 7 units, 10.0 days (U06, U09, U10, U12, U22, U48, U75). `authz.Plan.Terms()` accessor proposed (U10 adds it, U11 consumes it in batch 4); self-check extended to 19 items from the recurring defect classes (about 64 findings in 8 PRs in batch 2 against 32 in 5 PRs in batch 1) | `build/WAVE1-BATCH3.md` |

## Batch 25 (Nov 23 2026, evening): Wave 1 batch 3 merged into `draqen-api` main `903c6a5`
Seven PRs merged after independent GPT-6.1 Terra review and evidence-first fixes (#20 U06, #19 U12, #21 U10, #16 U48, #17 U22, #15 U75, #18 U09; `review/wave1-batch3/MERGE-REPORT.md`): U00 plus 20 units are on main with batches 1 and 2. The docs now match the code. Every item below that was an owner question stays a PROPOSAL awaiting owner; the autopilot picks in the RESOLUTION files are not owner decisions.

| ID | Result | Applied in |
|---|---|---|
| W1B3-1 | Docs synced to the code: U06 (cgo-free fail-closed tokenizer, `SET NOT NULL` contract-only, accepted roles `draqen_migrate` and `draqen_owner`, `hashtext('draqen-migrate')` lock, notx and timeout rules, tenant policy form, role and grant matrix), U09 (`guardMW`, `Deps.Middleware` boot requirement, credential and endpoint matrix, `workspace_inactive`, `AuthResult` fields), U10 (`Plan.Terms()`, expiry-bounded plan cache, deny on missing catalogue metadata, view-as never cached), U12 (`db.Participating` pre-commit flush, Unit stored on the Tx, 200 KB measured on the full envelope), U22 (allow-list redaction, default level Minimal), U48 (`Revalidate` semantics, shred fence, linearizable `Store.Load`), U75 (sibling-only `$ref`) | `features/F00-platform-kit.md` (rows, RULE-21, 2.2, 8.6, 16.2), `ci-cd.md`, `diagrams/A09`, `features/F27` (lock key), `12-api-conventions.md` (matrix note), `data-model/06` (envelope size) |
| W1B3-2 | **OPEN, proposals awaiting owner:** U10 B04 share clamp, M04 audit wiring, M05 view-as contract, M08 plannable setting predicate, M09 Free-plan Admin hook, M10 oracle on the real catalogue, M11 `Term` algebra, M12 explain audit; U12 B03 (`revoke` needs F17 previous-scope fields; recommend additive fields now), M01 DEC-2 versus 06 9.2, M03 and M05 alias spellings and catalogue wiring, M04 and M07 lints; U48 M04 GCM random-nonce budget (recommend (a) per-message subkey via HKDF with a random salt; alternatives durable counter or accept); U22 M03 per-metric dimension schemas, M06 core metric set, unsalted email hash (recommend keyed HMAC); U06 one lock key and role name (`727274` versus `hashtext`, `draqen_migrator`), runner re-applies timeouts per file, `CLI.Open` unexported type, `-base` in CI; U09 `workspace_inactive`, `app_user` and `share_link` on `/v1/*` only, `is_admin` from identity, auth entry point (M06), `Router.Probe` (M04) | `build/SKIP-LIST.md` O21 to O24, F00 16.2, `build/WAVE1-BATCH4.md` section 9 |
| W1B3-3 | Cross-PR gap found at merge: the real platform schema (U06) has no `outbox`, `change_log`, `workspace_sync`, `consumer_inbox` or `audit_log` tables, so U12 `dbtest` still used a stand-in (U12 M02); no unit owned the platform runtime tables. Generated files are not committed, so `-check` of `eventcat`, `permcat` and `registries` cannot pass on a bare checkout (U77 covers generate-then-check; its row now carries the evidence) | F00 U77 row, U80 and U81 rows |
| W1B3-4 | New follow-up units (numeric ids, proposals): F00-U80 platform events, sync and audit tables (M, 1.0; U06, U12), U81 platform queue, idempotency, entitlement and limit tables (M, 1.0; U06; owner chooses one unit or per-unit migrations), U82 `permcat` emits an `authz.Catalog` adapter (M, 1.0; U03, U10; until it lands authz denies every atom), U83 credential `expires_at` in `reqctx` and authz (S, 0.5; U02, U10), U84 events lints for the `Batch.Queue` sink and the no-I/O window (S, 0.5; U12, U25). The CI generate-then-check step is U77 (already a row; no new id) | F00 table, `tools/work-units/*` |
| W1B3-5 | Numbers: 1,154 units (+5), 1,377.5 session-days (+4.0, not on the critical path), critical path 22.0 days (16 units), 0 problems; 438 atoms, 825 events, 0 conflicts. Migration file names: the runner takes `<yyyymmddHHMMSS>_name.sql`, U58 to U70 name `0006_` to `0012_` files (proposal: rename to timestamps) | `build.py`, `merge.py` |
| W1B3-6 | Review statistics: 77 findings in 7 PRs (18 Blockers; U06 17, U10 18, U09 11, U12 10, U22 9, U48 8, U75 4), against about 64 in 8 PRs in batch 2; about 56 fixed in the PR with a failing test first, about 21 owner decisions, docs or cross-PR items. New recurring classes: fail open by omission, caches outliving revocation, redaction deny-lists, lint bypass cases, cross-process effects, unflushed staging, import cycles forcing optional adapters; the batch 4 self-check has 28 items | `build/WAVE1-BATCH4.md` section 5 |
| W1B3-7 | Process lesson: a second merger agent acted on the same PRs at the same time as the first. The result was benign and was verified from a fresh clone (build, vet, `test -race`, `make lint-lines`, noreply authorship), but nothing prevented it. Rules from batch 4: one merger agent per merge job, `MERGE-PROGRESS.md` as the lock (read before and append after each action), a timeout on every long command | `build/WAVE1-BATCH4.md` section 7 |
| W1B3-8 | Batch 4 proposal: 8 units, 8.0 days (U80, U07, U11, U17, U18, U40, U52, U82); held back and reasons in section 2 | `build/WAVE1-BATCH4.md` |

## Batch 26 (Nov 23 2026, night): Linear settings parity, menus and settings shell (docs and mock)
Input: `review/linear-settings-parity.md` (58 rows, three owner screenshots). The owner had not answered the parity questions, so every pick below is an **autopilot pick recorded as a PROPOSAL AWAITING OWNER, not an owner decision**. Each can be changed or dropped; nothing here is binding.

| ID | Pick (proposal awaiting owner) | Applied in |
|---|---|---|
| PAR-1 | Help links (Docs, Contact us, Community, Status, What's new) are host-configurable settings `help.docs_url`, `help.contact_url`, `help.community_url`, `help.status_url`, `help.changelog_url`, hidden by default; no vendor URL is built in; no in-app "What's new" panel in the first release | `ui/shell.md` 2.3, `data-model/03` (5 registry rows), `ui/admin-workspace.md` 1a, F26-U53 (S, counted), `i18n-keys.md` |
| PAR-2 | Agent personalization, custom emojis and Google Sheets are after the first release, not counted | F26-U55 (S); F05-U33 (M), U34 (M), U35 (S); F21-U41 (M), U42 (M), U43 (S) |
| PAR-3 | AI and agents settings, Loops and outbound MCP connectors get sections and units under the owning features, all after the first release, all off by default (entitlements `ai`, `ai_byo_key`, `loops`) | F18 9.6 and F18-30 to F18-36 (F18 table got a Slice column), F28 9.5 and F28-U48 to U50 (U48 to U50 use the `F28-` prefix so counted units cannot be confused with F00-U48 to U50), boundary line in F29 1.4 (reviews yes, cloud coding agent no) |
| PAR-4 | `G S` (Settings) and `O W` (Switch workspace) added; both pass the conflict check; Log out has no key binding (Alt+Shift is forbidden), command menu entry and the two menus only; alternative `G Shift+Q` not applied | `08-keyboard-shortcuts.md` (global table, navigation chords, conflict check), F26-U54 (S, counted), mock keymap |
| PAR-5 | Linear Initiative maps to the Jira Plans (Advanced Roadmaps) Initiative level above Epic, not to Epic; a Linear Project is closer to an Epic; UNVERIFIED against Atlassian docs; modelling choice (separate table versus hierarchy level) stays open, after the first release | `glossary.md` (new naming table), `ui/planning.md` 4a, `07-linear-deep-dive.md`, `02-feature-catalog.md` E5, F10 scope line. No doc said "Epic = Initiative"; the owner's wording is corrected in these places |
| PAR-6 | Settings are shown as one side nav grouped Personal, Issues, Projects, Features, Integrations, Administration, Your teams; planned pages show "planned, not in mock" in the mock only; project statuses stay a fixed set (rename via terminology) | `ui/shell.md` 2.4, `ui/preferences.md`, `ui/admin.md`, `ui/admin-teams.md` 1a, `ui/planning.md` 4a, `ui/admin-integrations.md` 6a, `ui/knowledge-docs.md`, F26-U21 acceptance |
| PAR-7 | Numbers: counted units 1,154 to 1,156 (+2, +1.0 day: F26-U53, U54), critical path unchanged 22.0 days (16 units), 0 problems; not counted (after first release) 36 to 53 units, 41.5 to 60.0 days (+17 units, +18.5 days); 438 atoms, 825 events, 0 conflicts. The units cover the settings surface only; the AI features K1 to K4 (about 20 more units) are not yet in any table | `build.py`, `merge.py`, `skiplist.py` (new skip group `parity-later`), `build/SKIP-LIST.md` O25 |
| PAR-8 | Mock (`draqen-mock-ui`): workspace, help and user menus, one settings side nav with `/preferences/*` inside it, `/settings` and `/settings/planned/:item`, `/admin/team/:team` opens the team settings, review-toolbar switches for the host config (all off by default). First load 159.5 KB gzip (menus load Floating UI on first click), 152 unit tests (133 before), `smoke:settings` added, `smoke`, `smoke:keys`, `smoke:a11y`, `smoke:hub`, `smoke:docs` pass | `draqen-mock-ui/REVIEW.md`, `README.md` |
| PAR-9 | Still open from the parity file: Slack and Teams rows in Connected accounts and the create-team dialog (mock), units for the planned project and issue template pages, phone layout check of `/review/:id`, an Admin Notifications spec, the Initiative modelling choice | `review/linear-settings-parity.md` section 7 |

