# Claim F27-lockorder-baseline

- Unit: lockorderlint baseline for obs.redactValue (red on main per api #215)
- Lane: A
- Session: Britani
- Date: 2026-12-17
- Branch: lane-A/lockorder-baseline
- Status: withdrawn
- Counted: no (uncounted)
- Note (Dec 18): not a defect on main. lockorderlint is green on main (4 acknowledged unanalysed functions, redactValue not among them); api #215 ran on an older tree. Lane C merges current main into #215; if redactValue is still unanalysed then, Britani adds one reviewed row to tools/lint/lockorderlint/unanalysed.allow and re-claims.
