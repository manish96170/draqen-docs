# Claim F13-restore-expected-version

- Unit: F13 follow-up of api #237 (uncounted, not a unit row): required positive `expected_version` on `restoreKbArticle` in `contract/kb.yaml`, Michael's call of Dec 20 2026 (restore `expected_version` required)
- Lane: D
- Session: Alan
- Date: 2026-12-23
- Branch: lane-D/F13-restore-expected-version
- Status: merged (api #246, Dec 23 2026, merge `8fc62f8c`; three independent review rounds; see the lane D HANDOFF entry of Dec 23)
- Scope: `contract/kb.yaml` only (plus its contract tests and, if the merged `internal/kb/article` restore does not already require it, the service check): the `restoreKbArticle` request body gets a required `expected_version` (integer, minimum 1) next to the optional `slug`; the 409 version-conflict response is documented; if the contract guard flags the change as breaking, use the expand path or `contract/breaking-allow.yaml` (designed and unmounted operation, no clients). The widening of generated-slug patterns to Unicode letters and digits (B85) is NOT part of this claim: it waits for the KB handler unit.
