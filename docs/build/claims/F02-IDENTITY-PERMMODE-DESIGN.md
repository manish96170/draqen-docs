# Claim F02-IDENTITY-PERMMODE-DESIGN

- Unit: F02:IDENTITY-PERMMODE-DESIGN (uncounted follow-up: identity permissions-mode design and review)
- Lane: B
- Session: CHANEL
- Date: 2026-12-25
- Branch: lane-B/F02-identity-permmode-design
- Status: merged
- PR: docs #309 (design only; permission-policy, contract and runtime changes remain held under QB-8, with no owner approval implied)
- Scope: design and review only, in a later independently reviewed docs change after this claim merges. Examine `contract/identity.yaml` and the 26 first-atom annotations against F02, A3/A4 and B58-PERM1; distinguish unconditional alternatives, required combinations, body-dependent checks, public and authenticated paths, and unresolved access semantics. Document evidence, applicable owner decisions, proposed regression coverage and questions without selecting an unclear access rule.
- Boundaries: F02-01 identity contract paste is merged (api #146, follow-up #150); remaining mock/route acceptance is separate/unverified. This claim changes or approves no permission, authentication, entitlement, security policy, contract or runtime behavior. Obtain owner words for any new or unclear security rule before implementation. Coordinate shared `tools/gen/routes` generator tests and inventories with lane A through Michael. `issues.yaml` and `issue-detail.yaml` are outside scope. Any implementation needs its own reviewed and authorized change.
- Accounting: explicitly uncounted follow-up; no work-unit row, total or estimate changes.
