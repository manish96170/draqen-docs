# Decisions needed: UI design set (Goldfish review follow-up)

Status: **all 23 items resolved Nov 20** (N23 added and resolved later the same day) (owner: "take your picks", binding; each item takes its Recommendation with the clarifications in `features/DECISIONS-ANSWERED.md` batch 12). Originally written Nov 20 after verifying the Goldfish findings against the originals (`RESOLUTION.md`). The text of each item below is kept as the record; the line under each heading states what was decided and where it was applied. Unit counts quoted in the original text (47 F26 units, 19 engine and realtime units) are the pre-decision figures: after the decisions the first-release table of F26 is counted by `tools/work-units/build.py`.

Reading the effort figures: F26 has 47 work units (U01-U47). The engine and realtime units are U10-U20 and U34-U41 (19 units, about 31 unit-days using the F26 size legend S 0.5, M 1, L 2.5 days). Figures are estimates, not measurements. "Effect on units" names F26 units; server units are F17 unless stated.

Order: N1 first, because N2, N5, N9, N10, N12, N18 and N22 change or disappear depending on it.

---

## N1. Does the local-first sync engine ship at full scope?

> **Resolved: C**, partial local-first, A's code structure kept (ADR-012 Decision section, F26 sections 1, 8.3, 8.8, U10-U20).

Context: ADR-012 was accepted by direction ("very smooth UI like Linear") without a written comparison. The comparison is now in ADR-012 "Alternatives considered". The set never states the typical or median issue count per workspace; the engine is sized for 50,000 (100,000 allowed).

| Option | Meaning | Effect on units |
|---|---|---|
| A. Full scope (the current decision) | Everything in F26 section 8: bootstrap, local query engine, mutation queue, delta, multi-tab, quota ladder, segments | Keeps U10-U20, U34-U41: 19 units, about 31 unit-days. Keeps F17-U31 (manifest) and delta packets |
| B. Server-first with cache and stale-while-revalidate | RTK Query with ETag, prefetch, in-memory cache patches; server filters, sorts, groups | Drops U10, U11, U13, U16, U17, U20, U39, U40 and the push units U35, U36 (push optional later); reduces U12, U15, U18, U19. About 6 unit-days remain, about 25 saved. Removes bootstrap, delta and tombstone work on the server. Removes N5, N9, N10, N12, N18, N22 as problems |
| C. Partial local-first | Local engine only for metadata, `Notification` and the windowed `Issue` set (list, board, triage, peek); everything else server-first | About 21 unit-days, about 10 saved: U10-U12 reduced, U13/U14 reduced to issues and metadata with poll only, U15-U18 kept, U19/U20 reduced, U34, U37, U39, U41 kept; drops U35, U36, U38, U40 from launch. Two data paths to maintain |
| D. Adopt an existing sync layer | Replace the own engine with a maintained product | Not estimated. Needs a spike first (licence, maintenance state, per-recipient visibility filtering, Lambda and Neon fit, 180 KB budget) |

> **Sizing check (Nov 20, batch 13): decision unchanged.** Median about 2,000 issues, p90 about 100,000 over 5 years but a hot set of about 30,000 (assumption) after archive tiering (F30). Scale alone would now allow B; see N23 and ADR-012 "Sizing check".

Recommendation: C, with A's code structure kept so the scope can grow. Reasoning: the product's value is in the issue list, board, triage and peek, which are exactly what C covers; comments, documents, KB, customers, dashboards and admin pages are already specified as on-demand or server-driven (F26 8.3). C removes the push, breaker and multi-tab hardening from launch and avoids the largest correctness risks (D-1-32 to D-1-39). If the owner's real requirement is offline writes for every entity, choose A. If typical workspaces are under about 5,000 issues, B is enough and cheapest. Before choosing, supply the typical and 90th percentile issue count per workspace.

## N2. Launch slice for F26

> **Resolved: option 2** plus the set-level page `ui/README-ui-set.md` (owner TBD marks for unknown numbers). Deferred: U24, U35, U36, U40, iframe bridge part of U03, tiers T2-T5, F17-U32/U36/U39 (F26 10.1, F17 10.1). Transport interface U34 kept; U38 kept as a small poll-only unit.

Context: F26 launch scope includes everything except custom sidebar links, CRDT and presence UI.

Options:
1. Keep the whole of F26 at launch.
2. Launch slice: embedded mode, shell, theme, i18n, keymap, poll-only realtime behind the transport interface; later: standalone PWA and web push (U24), iframe `postMessage` bridge, camera and voice input, partial-scope tiers T1-T5 for 1M-issue workspaces, push transport and circuit breaker (U35, U36), realtime admin pages.
3. As 2, but keep standalone for on-prem.

Recommendation: 2 (3 if on-prem is a launch customer). Effect on units: moves U24, U35, U36, U38 (push part) and part of U03 (iframe bridge) and U20 (partial scope) out of launch, about 8 to 10 unit-days; the transport interface (U34) stays so push can be added later. Also decide whether to add the short set-level page proposed by the review (customer size assumption, success metrics, launch slice).

## N3. Text sizing: how the `rem` tokens survive a host with `html { font-size: 62.5% }`, and the font-size steps

> **Resolved: b + three font steps** (design-system 1.5, F26-U43).

Context: D-ds-23 (owner decision) fixed `rem` text tokens. `rem` inside a shadow root resolves against the host's `<html>`, so a host with `62.5%` shrinks every text token to about 62%. `:host { all: initial }` resets `font-size` to `medium` (the user's browser default). Separately, `user_prefs.font_size` is `small|medium|large` (`data-model/03` CHECK) but the design system defines four scale steps (0.875, 1, 1.125, 1.25).

| Option | Effect |
|---|---|
| a. `rem` tokens, documented host requirement (root font-size must be 16 px) | Simplest; fails on hosts like the dashboard if they use 62.5% |
| b. Anchor on `.dq-root`: set `.dq-root` font-size from the reset, define text tokens in `em` relative to `.dq-root` and declare them on `.dq-root` only | Immune to host root size; still scales with user text zoom. Needs one lint rule against nested `em` |
| c. `px` with `--dq-font-scale` | Rejected by D-ds-23 (does not follow user text scale) |

Font steps: either map `small|medium|large` to 0.875 / 1 / 1.125 and drop 1.25 (browser zoom covers more), or extend the CHECK constraint to four values.

Recommendation: b, and three steps (0.875 / 1 / 1.125) so no schema change is needed; also make `--dq-row-h` and `--dq-control-h` scale with `--dq-font-scale` so large text does not clip virtual rows. Effect on units: U43 (rem tokens and lint) gains the anchor rule; no new unit. Needs a check in the shadow-DOM harness with a 62.5% host.

## N4. May users create custom themes?

> **Resolved: a** (no user custom themes; column kept nullable and unused).

Context: D-ds-18 says users get mode, accent, density, font size, contrast and motion, no free-form colours in v1, and custom theme JSON only for workspace admins; it also asks "confirm who may create them". F26 (`PrefsValues.custom_theme`, section 9.10 editor), `preferences.md` and design-system 3.1 give users a custom theme.

Options: (a) follow D-ds-18: remove the user `custom_theme` and the user editor; (b) allow user custom themes within the token whitelist and contrast guard.
Recommendation: (a) for v1, because it removes the user editor, the `dq.theme.user` custom overrides and a contrast-enforcement surface; (b) can be added later without a breaking change if the column is kept nullable. Effect on units: (a) removes the user theme editor part of U22 and custom-theme validation in U05, about 1 unit-day.

## N5. Durability of unsynced work

> **Resolved: b** (separate `:q` database, sign-out prompt; F26 RULE-24, U10, U18, U20).

Context: quota exhaustion drops the queue to memory-only (offline writes lost on reload); sign-out always wipes, including pending mutations; embedded Safari may evict script-writable storage after about 7 days (to verify); queued blobs count toward quota.

Options: (a) accept and warn (current); (b) block sign-out and membership removal with an "N unsynced changes" prompt, and keep `mutations` and `blobs` in a small separate database that the eviction ladder never touches; (c) as (b), plus server-side draft parking.
Recommendation: (b) if N1 keeps offline writes (A or C), none if B. Effect on units: U18 and U20 each gain about 1 unit-day; (c) adds a server endpoint and review (about 3 unit-days). Verify the Safari claim in the spike suite before deciding on (c).

## N6. Keyboard collisions that need a winner

> **Resolved: a + per-platform bindings + generated 08 tables** (editor link on `Mod+;` then `L`, because `K` is KB insert in the composer; checklist `Mod+;` then `X`).
>
> **Follow-up (Nov 20, batch 13, binding):** the leader is now **`Mod+Shift+Space`** (not `Mod+;`): `;` needs Shift on German, Nordic, Spanish and Italian layouts and `event.code` `Semicolon` hits `Mod+M` / `Mod+S` / `Mod+P` on AZERTY, Dvorak and Colemak. Reserved Linear bindings are replaced on every platform: `Shift+O` sub-issue, `Shift+M` move, `Shift+A` attach, `Shift+U` set parent, `Shift+W` subscribers, `Shift+F` favourite, `Shift+Q` inline comment, `G J` agent chat. Details, rejected candidates and the manual layout checklist: `08-keyboard-shortcuts.md` (Layout check); fixture test `tools/keymap-layouts/layout-test.mjs`.

Context: `Mod+K` is the command menu (allowed in editors, F26:908) and the editor link shortcut; `Mod+Enter` is submit and toggle checklist item (editor); `Mod+;` is the leader for composer, KB and filter families and is unverified on AZERTY, QWERTZ and Nordic layouts; Linear bindings that browsers take first (`Mod+Shift+O`, `Mod+Shift+M`, `Mod+Shift+A` on Windows and Linux) are dead keys there.

Options: (a) command menu wins everywhere, link via `Mod+;` then `K` or the toolbar; (b) link wins inside the editor; (c) per-platform binding arrays in `shortcuts.json`.
Recommendation: (a), `Mod+Enter` submit wins in comment composers and checklist toggle uses `Mod+;` then `X`; adopt (c) for the browser-reserved rows; verify `Mod+;` with `event.code` on the three layouts. Effect on units: U07 and the keymap tests; `shortcuts.json` generation (also generates the 08 tables, removing the hand-kept ones).

## N7. Touch target size on tablets

> **Resolved: 44 px** (design-system 2.8 owns it).

`design-system.md` 2.8 says 44 px for any coarse pointer; `responsive-pwa.md`, F26 and 6.10 say 40 px on tablets. Recommendation: 44 px (the existing `--dq-hit-min` token); one table owns it. No unit change.

## N8. Poll latency: long-poll and head pointer

> **Resolved: c** (head pointer endpoint, F17-U37 and F26-U34).

Context: default deployments poll every 5 s (about 6 s propagation). F17's `wait` (up to 20 s long-poll) is not used by the client; presence and collision heartbeats expire after 30 s.
Options: (a) keep short polls; (b) long-poll for the open issue, inbox and thread channels; (c) a cached head-pointer endpoint (`last_sync_id` + ETag) so an idle poll is a cache hit.
Recommendation: (c) first (cheap, no Lambda duration cost), measure, then consider (b). Effect on units: U34 gains the ETag path; F17-U37 gains the head endpoint, about 1 unit-day each.

## N9. One engine per tab or one per origin

> **Resolved: a** (per-tab engine, follower forwarding in U20).

Options: (a) per-tab engine with Web Lock leader election (current, S7 prototype, forwarding of follower mutations not prototyped); (b) SharedWorker engine, tabs as thin clients, with the leader model as fallback.
Recommendation: (a) for launch and prototype follower mutation forwarding in U20; (b) only if tab memory (28.5 MB at 100k rows per tab) becomes a measured problem. Disappears under N1 option B.

## N10. Engine failure ladder

> **Resolved: c** (inline engine dropped, server-only mode with banner).

Context: after three worker crashes the engine goes inline; S7 measured inline as safe only to about 5k issues; CSP-blocked workers force inline.
Options: (a) as specified; (b) size-aware ladder: restart three times, then local scope shrinks to T1-T2 inline (at most 5k rows), then server-only with a "reduced mode" banner; (c) drop the inline mode, keep worker plus the server-only kill switch.
Recommendation: (c) unless a target host's CSP blocks workers; add (b) only then. Effect on units: removes the inline engine from U11 (about 1 unit-day) and its tests.

## N11. Own versus library, for lazy chunks

> **Resolved: libraries for DnD, charts, diff after a one-day spike each** (briefs SL1, SL2, SL3 written, not run; savings not booked until they pass).

Context: D-ds-3 (own pointer-events DnD), D-ds-11 (own chart primitives), D-ds-12 (own graph layout), the natural-language date parser (5.27), the query editor parser (5.19), the diff engine. The 180 KB budget justifies owning things in the first load, not lazy chunks.
Options: keep the defaults; or adopt maintained libraries (dnd-kit, d3 modules, a diff package) when a spike shows no Shadow DOM or budget failure.
Recommendation: adopt libraries for the lazy ones (DnD, charts, diff) after a one-day spike each; keep own code for the router and `idb`. Effect on units: removes about 4 to 6 unit-days from U45 and the chart, graph and diff feature units.

## N12. Embedded-mode storage threat model

> **Resolved: a + b** (host-trust threat model, `storage="memory"`).

Context: in embedded mode the engine databases live in the host origin and any host script can open them; data at rest is plaintext; `ui.session_idle_wipe_hours` is standalone only.
Options: (a) state the threat model (host is trusted, Shadow DOM is not a sandbox); (b) add `storage="memory"` for embedded; (c) add optional host-supplied key encryption and an embedded idle wipe.
Recommendation: (a) plus (b); (c) only if a customer asks. Effect on units: (b) is small (about 0.5 unit-day in U20).

## N13. ADR statuses and ADR-003 alternatives

> **Resolved**: ADR-003 alternatives table added; ADR-003 and ADR-012 are Accepted, decisions unchanged.

ADR-003 is "Proposed" but binding; it has no alternatives section (iframe by default, light DOM with a lighter runtime, micro-frontend federation). ADR-012 is "Accepted by direction".
Options: mark ADR-003 Accepted as it stands; or add an alternatives table first. Recommendation: add the table (half a day, same style as ADR-012), then mark both Accepted. Also decide the iframe-mode focus-trap question (`modal-open`/`modal-close` bridge messages with a host shim) only if iframe mode ships (N2).

## N14. Mock versus spec divergences

> **Resolved: c**, plus component layers in design-system 5.37 and docs fixes for the mock divergences; mock code untouched, to-do in `MOCK-TODO.md`.

The mock uses HTML5 DnD (spec: own pointer-events engine), Floating UI dialogs (spec: native `<dialog>` after U46), light DOM by default (spec: Shadow DOM), `localStorage` via `usePersistentState` (spec: never), `Alt+Left/Right` for board moves (08 removed it), `instancePushEnabled: true` by default (spec: poll). It has 142 components, six page templates and layers the design system lacks (`SettingRow`, `PrefRow`, `SourceBadge`, `DraftPublishBar`, `EntitlementLock`, `PermissionGate`, `SyncStatus`, `FilterChips`, `FileTree`, `CodeDiffView`).
Options: (a) change the mock to match the spec; (b) change the spec to match the mock where the mock proved a better answer; (c) state in the review index that the mock is evidence for look and keyboard feel only.
Recommendation: (c) now, and (b) for the missing component layers (add the settings-page and draft/publish pattern to the design system once, and slim the nine admin specs to their differences); (a) for `localStorage` and `Alt+Left/Right`. Effect on units: design-system section 5 gains about 10 component entries; no new F26 unit.

## N15. Guest and TV dashboards: live evaluation or second rollup series

> **Resolved: a** with per-token cache, per-widget timeout and rate limit (F23 rule 28).

`dashboards.md` runs token and share links as an unauthenticated guest with no rollups (live evaluation), so the 1.5 s at 1M issues budget does not apply and the endpoint is an abuse vector.
Options: (a) live evaluation with per-widget timeout and cache TTL (current); (b) a second rollup series from `customer_shared` data plus a per-token result cache.
Recommendation: (a) with a per-token cache and a rate limit for launch; (b) when a customer uses TV mode at scale. Effect: a rate-limit and cache line in the F23 units; (b) doubles guest rollup storage and adds a conformance test.

## N16. Conflicts on replay and rich text

> **Resolved: b**, 1 h default as the setting `sync.manual_conflict_after_minutes`.

Context: scalar conflicts resend with the fresh version and show a toast (RULE-31), so a queue replayed hours later overwrites newer edits; rich text and structured config open a blocking 3-way dialog; issue description has no auto-merge.
Options: (a) as specified; (b) require manual resolution when the base is older than a threshold (default 1 hour); (c) auto-merge non-overlapping rich-text changes (ProseMirror step rebase or diff3).
Recommendation: (b) now; (c) later. Effect on units: U19 gains the age check (about 0.5 unit-day).

## N17. Client-minted ids and the clock window

> **Resolved: c** (client re-mint with server time, "recreated" state).

UUIDv7 ids are accepted only within +/-24 h of server time (F26:139); a device offline longer than a day, or with clock skew, fails creates with `validation_failed` and the mutation goes to `failed`.
Options: (a) as specified; (b) the server remaps out-of-window ids and returns the mapping; (c) the client re-mints the id with the server time before the first send.
Recommendation: (c) for expired windows (no server work), with a visible "recreated" state. Effect on units: U18 about 0.5 unit-day; F17 unchanged.

## N18. Re-bootstrap storms and bootstrap rate cost

> **Resolved: c + jitter** (in-place additive migrations, jitter on re-bootstrap).

Context: a schema bump wipes and re-bootstraps every active client at once (11 MB gzip at 100k rows); a 100k bootstrap is about 100 pages at 5 rate units each, alongside delta polling; 429 pauses the whole mutation queue (RULE-30).
Options: (a) as specified; (b) client jitter on re-bootstrap and a server concurrency gate; (c) migrate schema in place for additive changes and wipe only for breaking changes.
Recommendation: (c) plus jitter from (b). Effect on units: U10 (migrations) about 1 unit-day; disappears under N1 option B.

## N19. Default palette contrast

> **Resolved: both** (mock-corrected value recorded; other values are computed proposals until the CI contrast check passes).

Computed against white: status triage `#E2873B` 2.7:1, started `#D9960B` 2.5:1, warning `#F5A524` 2.0:1, chart yellow `#F2B01E` 1.9:1 (glyph rule needs 3:1), `--dq-danger-9 #E5484D` with white text 3.9:1 (text needs 4.5:1). The mock already uses different values (`danger-9 #D13438`).
Options: (a) adopt the mock's corrected values; (b) generate the palette and run `contrast-pairs.json` in CI; (c) both.
Recommendation: (c), and remove the hex tables from prose (they live in `tokens.json`). Effect on units: U05 or the design-system token unit, about 1 unit-day.

> **Update (Nov 20, SL spikes):** the chart-yellow, cyan and orange fixes (`#C2890B`, `#0DA1BD`, `#F7660D`) are superseded by the owner-approved final 8-colour chart palette `#6D86CD #E1760F #2AA775 #BA2B57 #266D8B #8525F2 #D31B0C #8A9099` (design-system 2.4; min 3.05:1 on white, 3.08:1 on dark; colour-blind dE >= 12.2). The non-chart status fixes (triage, started, warning-9, danger-9) stay as resolved here.

## N20. Embedded deep links and public pages

> **Resolved: defer the rest** (F26 9.4 short deep-link rule).

`/s/<token>`, `/tv/<token>`, `/r/...`, `/new?title=`, `?peek=`, `?filter=<base64url JSON>` have no embedded-mode rule (the host owns the address bar; `route` is the only channel). Options: spec the full set; or spec only what the embedded launch needs (`route` channel and a short deep-link rule) and defer TV, share, public KB and portal pages. Recommendation: the second. No unit change.

## N21. Spec template and process load

> **Resolved: relax** (`ui/README-ui-set.md` section 4).

Options: apply the 12-section template (states, i18n keys, analytics) to every page spec, or relax it to layout, states, actions, data access and shortcuts, and defer i18n keys and analytics to build time. The 21-item component checklist and the 13 integration specs could be scoped to kit components and shared platform. Recommendation: relax; this review added the data-access section to all 23 specs and regenerated the inventory instead.

## N22. Client-derived scope until F17-U31 lands

> **Resolved: b then c**; F17-U31 is now a dependency of F26-U13.

F17 does not yet provide `scope_id`, `schema_version`, tiers or the bootstrap manifest; the client derives them and `complete_*` coverage flags from loaded rows, and RULE-19 treats local results as authoritative when coverage is "complete".
Options: (a) as specified; (b) force `partial` (server merge) until the manifest lands; (c) sequence F17-U31 before F26-U13.
Recommendation: (b) now and (c) in the build order. Effect on units: none added; U17 gets a feature flag.

---

## Also found, not decided (low priority)

> Update Nov 20: the F27 poll cost model was recomputed at the 5 s default (F27 6.7). The other four remain open and unchanged.

- `SortableList` is a ui-kit component in `reuse-architecture.md` FE-C15 and F26-U45, and has no section in design-system section 5.
- Local string sort uses `Intl.Collator` (approximate after merging server pages); option: server `title_sort` collation key, about 20 to 40 bytes per row.
- `default_issue_layout` has no `graph` option (F26:355) though `views-search-home.md` lists Graph.
- F27's cost model still uses the old 4 s poll cadence (12.7M requests); recompute for the 5 s default.
- Spec codes (X1, D4, R2.3, G7, F-numbers, spike labels) are used as authority without definition; the review proposes one glossary and a "depends on" table instead of inline expansion.

---

## N23. Is partial local-first (C) still the right launch scope, given the owner's sizing? (new, Nov 20)

> **Resolved Nov 20 (owner, binding): keep partial local-first (option C) after the sizing check.** The sizing check in ADR-012 is confirmed by the owner. Recorded in `features/DECISIONS-ANSWERED.md` batch 13 addendum (N23). No unit changes (default policy c, size-based bootstrap, stays as the recommendation text says).

Context: median workspace about 2,000 issues; p90 about 100,000 over 5 years, with archive tiering (F30) leaving about 30,000 hot issues (assumption). The N1 rule of thumb was "under about 5,000 typical issues: B is enough". Concurrent users (assumed 15) and offline writes (assumed issues only) are still owner TBD, and success metrics are still TBD.
Options: (a) keep C (decided); (b) switch to B now (about 15 unit-days saved; instant local filtering lost for large workspaces; sync-engine risks N5, N9, N10, N12, N18, N22 disappear); (c) keep C but ship it as default-on only for workspaces above about 5,000 hot issues (`sync.offline_enabled` per workspace already exists), so small workspaces run server-first with the same code.
Recommendation: (a) with (c) as the default policy, because the engine structure is already specified, the setting exists, the p90 hot set (30,000) is inside the measured range, and B for everyone would cut the "very smooth like Linear" goal for exactly the workspaces that feel latency most. Revisit after the first success-metric numbers. Effect on units: none for (a); (b) removes about 15 unit-days from F26 and F17; (c) adds one setting default and a size-based bootstrap rule (about 0.5 unit-day in F26-U13).
