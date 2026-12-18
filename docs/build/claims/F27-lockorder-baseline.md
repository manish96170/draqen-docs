# Claim F27-lockorder-baseline

- Unit: lockorderlint baseline for obs.redactValue (red on main per api #215)
- Lane: A
- Session: Britani
- Date: 2026-12-17
- Branch: lane-A/lockorder-baseline
- Status: merged
- Counted: no (uncounted)
- Note (Dec 18, Michael): one editor for `tools/lint/lockorderlint/unanalysed.allow`. Britani's single PR carries the `obs.redactValue` row (if still unanalysed on current main) AND Simon's three unanalysed functions (found from the CI logs of lane C's open PRs). lockorderlint is green on main today; the rows are for the lane C PRs that analyse more functions.
- PR: api #234 (merge `3b2848c3`), four reviewed rows (obs.redactValue, redactReflect, errSummary, safeText) with a test that claims only the no-direct-lock AST property
