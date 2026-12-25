# Pending alternatives (default-and-switch list)

Owner direction B93-DEFSWITCH1 (Dec 23 2026). Rule text: `docs/build/PARALLEL-LANES.md` section 16.

## Purpose
Where a question had a recommended option, sessions built (or build) the recommended option as the default. The other way stays possible behind an admin setting. When the alternative is big (about 2 days or more), it is left as a stub or half prototype and listed here. Sessions do not ask the owner about pending items until the owner asks.

## Rules
- One row per alternative. Ids are PA-n, never reused.
- The progress % and hours are estimates for customer conversations ("how long would this take"). They are separate from the project's work-units and day counts (1,259 units, 1,468.0 session-days), which are NOT changed by this file.
- The session that builds (more of) an alternative updates progress, hours done, hours remaining, basis and last updated in the same PR.
- Do not invent numbers: use "not estimated" until someone has a basis.
- Status values: stub, half prototype, built behind setting, pending.
- A switch never weakens a security or tenancy rule. The setting is registered in the settings registry with its default stated, tested for both values, and an admin change writes an audit entry.
- Items that must still go to the owner (prices, plan limits, counts, security, privacy, legal, compliance, customer promises, spending) do not belong here; see section 16.

## Table
| id | feature / unit | question and recommended default | alternative | setting key | default value | status | progress % (of the alternative) | hours done | hours remaining (estimate) | basis of estimate | trigger to build | decision row | last updated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PA-1 | F06 workflow versions list (code C5, `workflow.page_invalid`); list endpoints generally | Page cap on list endpoints: 100 per page (the code today; Michael recommended a per-endpoint limit of 100) | 250 per page, as `12-api-conventions.md` says ("max 250"), chosen per endpoint through a setting | not yet registered (setting-based per-endpoint page cap) | 100 | pending | 0% | 0 | not estimated | none yet | A customer or lane asks for larger pages, or the owner asks | B88-CODETABLE1 (C5 cap left open); `docs/build/lanes/C/DECISIONS.md` row C5 | 2026-12-23 |
| PA-2 | F07 filter validation (`Validate`, F07 8.4.5a) | Empty scalar object `{"priority":{}}`: accepted (the owner chose this, Option B) | Rejected by `Validate`. Listed as an alternative only; the owner decision stands | not registered | accepted | pending | 0% | 0 | not estimated | none yet | The owner asks to reopen it | B91-EMPTYOBJ1 (D23-1) | 2026-12-23 |
| PA-3 | F07 filter validation (`Validate`, F07 4.4a) | pending owner direction: absolute dates and resolved durations are range-checked at resolution only; the owner ruled `Validate` stays as is (not tightened) | F07 Validate year-range check (absolute dates and resolved durations must be in year 1..9999 at Validate) | n/a (owner rule, no switch) | n/a (owner rule, no switch) | stub | 0% | 0 | not estimated | owner rulings B89 and B91 | The owner asks to reopen it | B89-GRAMP1SIZE1 and B91 (Validate not tightened) | 2026-12-25 |
