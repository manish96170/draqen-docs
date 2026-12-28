# QB-4: old issue keys and retention, options and recommendation

Design note, docs only, no behaviour change. Owner words NOT recorded; recommendation is not an approval.

Status: QB-4 is held (`docs/build/lanes/B/DECISIONS.md:51`). Citations: `api:` = draqen-api at `c7784f22`; others are docs paths. Recommendations are Chanel's proposals; Michael turns them into owner questions.

## What the documents say today
- F03 RULE-6: keys are unique per workspace including aliases and never reused (`docs/features/F03-workspace-teams-blueprints.md:1442`).
- F03 RULE-7: a key change writes the old key to `team_key_aliases` (cap 20); "a team may re-take its own retired key (alias row deleted)" (`F03...md:1443`).
- F04 RULE-4: a team move writes `external_refs(kind='old_key')`, "newest alias wins on a reused key", "resolves forever" (`docs/features/F04-issues-core.md:2085`). RULE-3 resolves team key, then `old_key`, then alias, actor-aware (`F04...md:2084`).
- Data model 02: unique `(workspace_id, external_id) WHERE kind='old_key'`, "on conflict newest alias wins via upsert; handles team key reuse" (`docs/data-model/02-issues-core.md:999`); retention "kept 1 year after purge, then dropped" (`docs/db/tables/02-issues-core.md:1289`).
- F21 RULE-18 writes `old_key` aliases for imported source keys unless the alias is an existing Draqen key (`key_alias_conflict` warning) (`docs/features/F21-import-sync-export.md:1042`).

## What exists in code
- Unique index `ux_external_refs_old_key` on `(workspace_id, external_id)` for old keys (`api: db/migrations/issues/20261210060700_text_versions_undo_drafts_templates.sql:168`); the app role may update `external_id` (`:185`). `external_refs` has only the tenant policy, no restrictive guard (`api: .../20261210061000_rls_policies.sql:112-114`).
- Retention row `external_refs.old_key`, 365 days after purge (`api: db/migrations/platform/20260101000759_retention.sql:173`).
- DB triggers already allow same-team re-take and delete the alias (`api: db/migrations/identity/20261210040600_teams.sql:126,146`); a purged team leaves `reserved_only` rows (`:155,163`). `team_key_aliases.key` is unique per workspace (`:61`).
- Service refuses all three held cases with `ErrKeyTaken`: reassigning an old key, own re-take, key whose reserved row survived a purge (`api: internal/config/teams/doc.go:9-11`).

## The three open questions and options
1. **Another team takes a key that is an alias or old key.**
   - 1A (recommended) Never. Keys stay reserved for the life of the workspace; matches F03 RULE-6 and the current trigger. F04 RULE-4 "newest wins on a reused key" is reworded: collisions are refused, not replaced.
   - 1B Allow after retirement. The newest holder wins; old links silently point to different issues. Needs trigger and index changes (below).
2. **Own team re-takes its retired key.**
   - 2A (recommended) Allow, as F03 RULE-7 and the triggers already do; code must stop refusing it, under the same `team.key.change` and confirm rules. Old issue numbers still resolve because the team-key lookup is first and `old_key` rows are for moved issues only.
   - 2B Refuse (today's code). Contradicts RULE-7; needs a doc edit.
3. **How long an old key resolves.**
   - 3A (recommended) While the issue exists, then the 365-day retention after purge (code and data model already agree). Reword F04 RULE-4 "forever" to this.
   - 3B Truly forever: change the retention row to keep rows (lane A owns `platform`).

## Effect on each place
| Place | 1A+2A+3A (recommended) | 1B | 3B |
|---|---|---|---|
| F03 RULE-6/7 | unchanged; code aligned | RULE-6 rewritten | none |
| F04 RULE-4 | reword two phrases | "newest wins" kept | "forever" kept |
| Data model 02 | drop "handles team key reuse" | unchanged | drop the 1-year line |
| Unique index | unchanged | needs scope change | unchanged |

## Migration sketch per option (no SQL is added to `db/`)
- Recommended: no migration. Go change in `internal/config/teams` to allow 2A; tests below.
- 1B: identity module (lane B) relaxes `trg_team_key_vs_alias` and `trg_alias_key_vs_team`, and `reserved_only` rows become deletable; issues module changes `ux_external_refs_old_key` to be replaceable by upsert on `external_id` (replace the index with a concurrent build; one owner per module). New migration versions must exceed the newest in each module on main.
- 3B: lane A changes the retention row; no table change.

## Risks
- Restrictive-RLS collision: an imported alias (F21 `alias_source_keys`) can equal a current key of a team the actor cannot see. A unique index and the key triggers see all rows regardless of policy, so the failure message could confirm that a hidden team exists. Inside the trigger the check is not actor-filtered (`api: db/migrations/identity/20261210040600_teams.sql:126-128`). Today `external_refs` has no restrictive policy, so the risk is in the answer, not the data. Mitigation: return the same generic 409 as hidden objects (F04 `:301`, R2-S3) and never name the owner of the key.
- Lock order: re-take and key change contend with `LockKey`; see QB-15 (`DECISIONS.md:10-21`).
- Replacing an old key (1B) is silent data redirection; the audit trail needs an event.

## Tests the recommended option needs
- Own re-take: alias row removed, counter unchanged, old numbers resolve.
- Other-team take of an alias or old key: 409, same body as a hidden-team collision.
- Import alias versus hidden team key: warning `key_alias_conflict`, no existence leak.
- Old key after purge: resolves until retention, then 404.
- Concurrent key change versus issue create (real database).

## Unblocks
F03 key rules finish, F04-U04 (held with QB-4, `DECISIONS.md:38`) and the F21 alias path.
