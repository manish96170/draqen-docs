## Unit
- Unit id(s) (one per PR):
- Lane:
- Claim link (`docs/build/claims/<unit-id>.md`):

## Acceptance mapping
| Acceptance item (from the unit row) | Test or doc section |
|---|---|
| | |

## Review
- Independent reviewer (not the author):
- Verdict (approve / changes requested), with the commit reviewed:

## Hygiene checklist
- [ ] One unit, only files of my lane; no shared or generated files changed
- [ ] Counts and rows unchanged (or owner decision cited)
- [ ] `python3 docs/tools/work-units/build.py` reports `problems=0`; nondeterministic rewrites reverted
- [ ] No secrets, employer or customer names, account ids or absolute local paths
- [ ] Commits use my own GitHub noreply identity
- [ ] Lane HANDOFF, TODO and DECISIONS updated (not the root files)
