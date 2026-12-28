# QB-9: issue event contract (history, revoke, security level)

Design note, docs only, no behaviour change. Owner words NOT recorded; recommendation is not an approval.

Held item: QB-9 (`docs/build/lanes/B/DECISIONS.md:55,61-73`). `api:` = draqen-api at `c7784f22`; other paths are docs. Recommendations are Chanel's proposals for lane A; Michael turns them into owner questions.

## What exists
- `Event` carries `Scope`, `Audience`, `Visibility`, `Ctx *EventCtx{SecurityLevelID, RefsSecurityLevelIDs}`, `UpdatedFrom`, `Issue *IssueEventRow`, `Change *ChangeSpec` (`api: internal/platform/events/iface.go:51-67,20-28`; ctx in `envelope_ctx.go:12-15`).
- `IssueEventRow` is only `IssueID, Kind, Data` (`api: iface.go:31-35`). The sink receives `IssueInsert{Workspace, EventID, ChangeGroupID, SyncID, Seq, At, Row}` (`api: internal/platform/events/deps.go:26-32`); `Seal` builds it from those fields only (`api: seal.go:54`). Sink must only queue, no I/O (`deps.go:34-35`).
- No sink is registered: `Emit` rejects an issue row without one (`api: validate.go:113-114`; `DECISIONS.md:67`).
- `ChangeSpec` is `{EntityType, Action, Channels}` and `Action` is limited to create, update, remove (`api: iface.go:45-49`, `validate.go:35,120`). The insert writes no `security_level_id` (`api: change.go:57-58`).
- The table already allows `revoke` and has a nullable `security_level_id` (`api: db/migrations/platform/20260101000100_events_sync_audit.sql:64,67`). Spec: `revoke` tombstones for users who lost access, with `scope.prev_team_id, prev_security_level_id, prev_customer_ids` set by the emitter; `security_level_id` is a copy of the subject issue's level, null if none (`docs/data-model/06-automation-integrations-platform.md:1374-1377`).
- `issue_events` columns beyond the sink's input: team, actor type and id, origin, origin tag, chain id and depth, a two-value visibility (`api: db/migrations/issues/20261210060600_issue_events.sql:21-48`). Restrictive RLS: non-internal contexts only see or insert external-visibility rows (`DECISIONS.md:71`).

## Gaps lane A must close
1. `ChangeSpec`: add `SecurityLevelID *uuid.UUID` (the issue's level after the change; nil = none, stored as SQL NULL) and allow `Action = "revoke"`; add `PrevScope` fields (`PrevTeamID`, `PrevSecurityLevelID`, `PrevAudienceIDs` (the `prev_*` ids of the data model)) merged into `scope`. Extend `changeSQL` to write the column. `mergeAction` (`api: change.go:18-30`) is last-wins per (entity type, entity id): `stageChange` folds a second change on the same entity into the first row (`change.go:26-36`), so a revoke followed by an update would be merged away. Either the contract defines a combination (revoke then update is kept as TWO rows, and remove beats revoke), or the revoke row must carry a distinct key so it is never merged. The recommended contract needs two rows for one entity in one unit.
2. `IssueInsert` (or `IssueEventRow`): add typed `TeamID`, `ActorType`, `ActorID`, `OnBehalfOfID`, `Origin`, `OriginTag`, `ChainID`, `ChainDepth`, `Visibility`, `SubjectType`, `SubjectID`, `UpdatedFrom`, `Source`, `RequestID`, `RuleRunID`. Fill from the staged event and the unit's actor context, not defaults (`DECISIONS.md:65`).
3. `EventCtx` must reach the sink so `ctx` in the payload and the change level agree from one source.
4. Registration: a sink in `Plan.EventsDeps` for every runtime (`DECISIONS.md:67`).

## Recommended contract
- One source of truth: the issues module passes the post-change level and the prior level and audience; the platform writes `change_log.security_level_id` = post-change level and puts the prior values in `scope.prev_*`.
- Narrowing (level set or raised, visibility internal, team or audience change): one `revoke` row for the old audience, plus the normal `update` row carrying the new audience and level. Widening: `update` only.
- Level agreement: `EventCtx.SecurityLevelID` is a plain `uuid.UUID` where the zero value means none (`envelope_ctx.go:13,18`, written as null). Rule: nil `ChangeSpec.SecurityLevelID` and zero `EventCtx.SecurityLevelID` both mean none; any other pair must be equal, and `Emit` rejects a mismatch. Better, derive the change level from `Ctx` so only one source exists.
- Consumers: a viewer who matched `prev_*` but not the new audience receives a tombstone (id only, no fields); a viewer matching neither gets nothing.
- Delete stays `remove`; never substitute `remove` for `revoke` (`DECISIONS.md:67`).
- Payload limit: `DECISIONS.md:69` requires `pg_column_size(payload) < 16384` and fail-closed on oversize. This CHANGES current behaviour: `iface.go:55` says payloads over 16 KB are truncated and over 200 KB spill to S3. For issue history the sink must reject, not truncate or spill.

## Fail closed meanwhile
Until lane A ships the typed fields and each runtime registers the sink: the issues adapter returns an error for any visibility, team or level change and for any missing required metadata; the caller aborts the transaction; no code maps remove to revoke, infers a level from another field, or relabels internal events externally visible. Same-status plain updates may proceed only when they change no visibility input.

## Tests
- Level set, raised, cleared, and team move: expected row set and levels in `change_log`, real database, role `draqen_app`.
- External-viewer contexts across two workspaces; hidden and restricted issues; denied history insert rolls back everything.
- Commit-unknown recovery (`api: internal/platform/db/tx.go`, `DECISIONS.md:69`).

## Unblocks
F04-U05 production slice, `BatchSetCycle` (QB-14, `DECISIONS.md:23`), F17 tombstones.
