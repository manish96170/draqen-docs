# Claim F00-cursor-key

- Unit: sealed list cursor key (uncounted follow-up, not a unit row): stable server key on `bootstrap.App` from the secrets port, `DeriveKey(purpose)` helper, key id for rotation
- Lane: A
- Session: Britani
- Date: 2026-12-15
- Branch: lane-A/cursor-key
- Status: merged
- Counted: no (uncounted)
- Decision: board item 51, D15-4, B65-CURSOR1 (owner: Option A)
- Acceptance: App holds the key from the secrets port (never config or code); `DeriveKey(purpose)` helper; key id in the cursor; tests; no secret in logs
- Update Dec 17: PR api #226. Secret reference names accepted by Michael: `CURSOR_KEY_REF` (current root key), `CURSOR_KEY_PREVIOUS_REFS` (previous keys, verify only). `RequireCursorKey` stays false until the secret exists; provisioning and bootstrap order stay with F27-I02.
- PR: api #226 (merge `1c48bce6`)
