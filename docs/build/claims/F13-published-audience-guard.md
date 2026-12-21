# Claim F13-published-audience-guard

- Unit: F13 follow-up of api #237 (uncounted, not a unit row): DB invariant that a published article's audience must not exceed its category's (RULE-4), Michael's call of Dec 20 2026 (item 9, yes, a small separate migration unit)
- Lane: D
- Session: Alan
- Date: 2026-12-20
- Branch: lane-D/F13-published-audience-guard
- Status: merged (api #243, Dec 22 2026, merge `e863f570`; nine independent review rounds and one design review; see the lane D entry for the owner list)
- Scope: one expand migration in the `kb` module (hour band 12 to 15) with a trigger on `kb_articles` (and the lock protocol of KB-05 and KB-06 in mind: category chain root to leaf before the article row); proposes its migration lint handling in the PR (definer or not, allowlist entries only if the lint demands them and then flagged for Michael). Tests: publish wider than the category refused, narrowing refused, restore, category change, concurrent publish versus narrowing.
