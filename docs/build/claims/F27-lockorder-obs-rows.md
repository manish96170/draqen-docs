# Claim F27-lockorder-obs-rows

- Unit: three reviewed rows in `tools/lint/lockorderlint/unanalysed.allow` for `obs.errSummary`, `obs.redactReflect` and `obs.safeText`, plus a unit test showing each takes no lock and calls nothing that does (uncounted follow-up of api #215, CEO call Dec 18 2026, not an owner decision)
- Lane: C (shared lint config, lane A area; coordinated with the lane A claim `F27-lockorder-baseline`, which owns the `obs.redactValue` row: that row is NOT part of this claim)
- Session: manish96170, Simon
- Date: 2026-12-18
- Branch: lane-C/lockorder-obs-rows
- Status: released
- Counted: no (uncounted)
- Note: dropped. Britani's api #234 covered the rows, and the obs wording was tightened in api #236.
