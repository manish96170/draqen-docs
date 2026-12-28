# QB-9: issue event contract (history, revoke, security level)

Design note, docs only, no behaviour change. Owner words NOT recorded; recommendation is not an approval.

Held item: QB-9 (`docs/build/lanes/B/DECISIONS.md:55,61-73`). `api:` = draqen-api at `c7784f22`; other paths are docs. Recommendations are Chanel's proposals for lane A; Michael turns them into owner questions.

## What exists
- `Event` carries `Scope`, `Audience`, `Visibility`, `Ctx *EventCtx{SecurityLevelID, RefsSecurityLevelIDs}`, `UpdatedFrom`, `Issue *IssueEventRow`, `Change *ChangeSpec` (`api: internal/platform/events/iface.go:51-67,20-28`; ctx in `envelope_ctx.go:12-15`).
- `IssueEventRow` is only `IssueID, Kind, Data` (`api: iface.go:31-35`). The sink receives `IssueInsert{Workspace, EventID, ChangeGroupID, SyncID, Seq, At, Row}` (`api: internal/platform/events/deps.go:26-32`); `Seal` builds it from those fields only (`api: seal.go:54`). Sink must only queue, no I/O (`deps.go:34-35`).
- No sink is registered: `Emit` rejects an issue row without one (`api: validate.go:113-114`; `DECISIONS.md:67`).
- `ChangeSpec` is `{EntityType, Action, Channels}` and `Action` is limited to create, update, remove (`api: iface.go:45-49`, `validate.go:35,120`). The insert writes no `security_level_id` (`api: change.go:57-58`).
- The table already allows `revoke` and has a nullable `security_level_id` (`api: db/migrations/platform/20260101000100_events_sync_audit.sql:64,67`). Spec: `revoke` tombstones for users who lost access, with `scope.prev_team_id, prev_security_level_id, prev_customer_ids` set by the emitter; `security_level_id` is a copy of the subject issue's level, null if none (`docs/data-model/06-automation-integrations-platform.md:1374-1377`).
- `issue_events` columns beyond the sink's input: team, actor type and id, origin, origin tag, chain id and depth, visibility `internal|customer` (`api: db/migrations/issues/20261210060600_issue_events.sql:21-48`). Restrictive RLS: non-internal contexts only see or insert `visibility='customer'` (`DECISIONS.md:71`).

## Gaps lane A must close
1. `ChangeSpec`: add `SecurityLevelID *uuid.UUID` (the issue's level after the change, nil = none) and allow `Action = "revoke"`; add `PrevScope` fields (`PrevTeamID`, `PrevSecurityLevelID`, `PrevCustomerIDs`) merged into `scope`. Extend `changeSQL` to write the column. `mergeAction` (`api: change.go:18-30`) needs rules: remove beats revoke; revoke beats update; a revoke followed by a create in one unit stays revoke plus create (two rows, not merged), so tombstones are never swallowed.
2. `IssueInsert` (or `IssueEventRow`): add typed `TeamID`, `ActorType`, `ActorID`, `OnBehalfOfID`, `Origin`, `OriginTag`, `ChainID`, `ChainDepth`, `Visibility`, `SubjectType`, `SubjectID`, `UpdatedFrom`, `Source`, `RequestID`, `RuleRunID`. Fill from the staged event and the unit's actor context, not defaults (`DECISIONS.md:65`).
3. `EventCtx` must reach the sink so `ctx` in the payload and the change level agree from one source.
4. Registration: a sink in `Plan.EventsDeps` for every runtime (`DECISIONS.md:67`).

## Recommended contract
- One source of truth: the issues module passes the post-change level and the prior level and audience; the platform writes `change_log.security_level_id` = post-change level and puts the prior values in `scope.prev_*`.
- Narrowing (level set or raised, visibility internal, team or customer change): one `revoke` row for the old audience, plus the normal `update` row carrying the new audience and level. Widening: `update` only.
- Consumers: a viewer who matched `prev_*` but not the new audience receives a tombstone (id only, no fields); a viewer matching neither gets nothing.
- Delete stays `remove`; never substitute `remove` for `revoke` (`DECISIONS.md:67`).
- Payload limit 16 KB (`DECISIONS.md:69`): oversized history fails closed.

## Fail closed meanwhile
Until lane A ships the typed fields and each runtime registers the sink: the issues adapter returns an error for any visibility, team or level change and for any missing required metadata; the caller aborts the transaction; no code maps remove to revoke, infers a level from another field, or relabels internal events customer-visible. Same-status plain updates may proceed only when they change no visibility input.

## Tests
- Level set, raised, cleared, and team move: expected row set and levels in `change_log`, real database, role `draqen_app`.
- Customer and guest contexts across two workspaces; hidden and restricted issues; denied history insert rolls back everything.
- Commit-unknown recovery (`api: internal/platform/db/tx.go`, `DECISIONS.md:69`).

## Unblocks
F04-U05 production slice, `BatchSetCycle` (QB-14, `DECISIONS.md:23`), F17 tombstones.
