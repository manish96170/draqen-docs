# Glossary of review and decision codes

One page for the short codes used across the docs (round 3, T11). Codes are ids of a source document, not of a feature.

| Code | Meaning | Where |
|---|---|---|
| R1 to R24 | Rulings of the data-model reconciliation (for example R2 team issue types owned by 03, R3 priority levels, R4 no `settings` jsonb on teams, R11 event naming, R15 job names, R18 registry contributions, R21 user reference columns, R23 draft domains, R24 audit levels) | `data-model/99-reconciliation.md` |
| S1 | Issue security levels feature (not the spike) | `features/S1-issue-security-levels.md` |
| S1 to S16 (inside 99 or 02) | Reconciliation or spike items with that number (for example S9 actor vocabulary, S10 config drafts, S16 no `actor_kind`); read the file that cites it | `99-reconciliation.md`, `spikes/` |
| S4 | Neon and Lambda spike (database access modes, `SET LOCAL ROLE`, pooler checks) | `spikes/` |
| S8 | Issue list spike (predicate shape, indexes, counters) | `spikes/` |
| D-xxx-n | Decision n of an area (D-sd service desk, D-wfc workflow and field config, D-auto automation, D-evt events, D-F21-15 decision 15 of feature F21, D-perm permissions) | `features/DECISIONS-ANSWERED.md`, `data-model/98-decisions-register.md` |
| P-xx | Patch or review finding of one reviewer (P-B1 performance blocker 1) | `review/round3/` |
| W-Mn, W-Bn | Workflow reviewer finding, major or blocker | `review/round3/F06.md` |
| I-, D-, P-, S8- | Round 3 reviewer prefixes: identity, data, performance, spike | `review/round3/` |
| R2-xx | Round 2 API review item | `review/api-docs-round2/` |
| DEC-1 to DEC-5 | Round 3 triage A decisions (roles, lock order, retention, tiers and splits, DDL source of truth) | `review/round3/triage-a/` |
| F00 to F30 | Feature docs; `F06a` and `F06b` are the two halves of F06 | `features/` |
| U05, F06-12 | Work unit ids; `F06-12` is numeric and stable across the F06 split | `19-build-order.md` |
| AN-nn | "Apply now" item of an apply plan | `review/*/APPLY-PLAN.md` |
| INST, STD, PART-M, PART-D, RLS-STD, SYS-ONLY | Table shorthands of `data-model/06` section 0 | `data-model/06` |
| Tier | `launch`, `GA`, `later`: when a table or unit ships; every new behaviour is off by default | data-model files |

## Linear and Jira naming (added Nov 23, batch 26)

Mapping notes for people who know one tool. Jira equivalents come from product knowledge and are UNVERIFIED against Atlassian docs unless a Draqen doc says otherwise.

| Linear term | Closest Jira term | Draqen |
|---|---|---|
| Initiative | **Initiative level of Jira Plans (Advanced Roadmaps)**, the hierarchy level above Epic. **Not the Epic.** | Built in batch 27: flat (one level), tier GA, counted, off by default per workspace (owner decision Nov 24; ADR-015); `ui/planning.md` 4a.1 |
| Project | Closest to an Epic (cross-team deliverable with lead, dates, health, milestones, updates) | F10 Projects; Epic also exists as an issue type (level 2) |
| Release | Version (fix version) and release notes | F11 keeps both |
| Asks | JSM request channels (portal, email, widget, Slack) | F16 + F20 + F14 intake (`ui/admin-integrations.md` 6a) |
| Loops | Jira Automation plus Rovo agents | F18 Layer 1 rules and Layer 2 Loops (after first release) |
| Pulse | no equivalent found | after first release, F17 |
| Applications | Manage apps, OAuth credentials | F19b OAuth apps |
