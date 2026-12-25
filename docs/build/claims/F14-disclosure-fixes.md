# Claim F14-disclosure-fixes

- Unit: F14-disclosure-fixes (uncounted follow-up PR, not a work-unit row)
- Lane: D
- Session: Alan
- Date: 2026-12-25
- Branch: lane-D/F14-disclosure-fixes
- Status: claimed
- Scope note: the four merged-code read disclosures found by the api #271 review (M1 F14-U-05 Summary open_requests and linked_issue_count without request read; M2 F14-U-10 FX view missing_currencies from protected customer rows; M3 Summary issue counters without issue.read; M4 Activity shows request events without customer_request.read). Each fix has a failing test first. M1 is built at once. M2, M3 and M4 change what a reader may see (security and privacy): they follow owner words (QD-17 in the lane D questions file) and go in the same PR or a second PR as they are answered. Also check that no other `Can` call with an EMPTY scope decides an aggregate in `internal/customers`.
