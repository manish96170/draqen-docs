# Claim F04-U03-changed-fields
- Unit: F04-U03 follow-up, explicit changed-field presence for issue gate checks (uncounted; F04-U03 ports and mocks already merged in api #135)
- Lane: B
- Session: CHANEL
- Date: 2026-12-25
- Branch: lane-B/F04-U03-changed-fields
- Status: claimed
- Scope: Add `Changed []string` to `issues.ChangeInput` for the F06-10 handoff in api #212. Preserve explicit payload field presence, including null and empty values: updates use a non-nil set, possibly empty; creates use nil. Forward `Before`, `After` and `Changed` to the workflow gate adapter where available, and test nil versus empty and explicit keys. Keep missing information strict; custom field IDs must reach the field resolver without being discarded. No status-deletion or rebind mover work.
- Integration boundary: The F04 writer and production gates adapter do not exist on api main. This follow-up must not claim end-to-end PATCH integration until those paths exist; subsequent writer units must populate the set. Any changes to lane C's `internal/workflow` tests or packages require lane C coordination.
- Docs: The F04 and F06 interface examples predate the api #212 handoff. Update the owning F04 documentation with the implementation or explain any deferral in that PR; this claim does not change the work-unit table or counts.
