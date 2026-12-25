# Claim F01-AUTH-BOUNDARY-DESIGN

- Unit: F01:AUTH-BOUNDARY-DESIGN (uncounted follow-up: authentication boundary design review)
- Lane: B
- Session: CHANEL
- Date: 2026-12-25
- Branch: lane-B/F01-AUTH-BOUNDARY-DESIGN
- Status: merged
- Design PR: https://github.com/manish96170/draqen-docs/pull/325 (design only; no owner security approval or auth implementation; QB-11 and counted F01 implementation remain separate and held)
- Scope: Design and review only, in a later independently reviewed docs change after this claim merges. Record evidence and unresolved owner questions for realm resolution, login, logout, sessions and refresh: tenant and pre-membership boundaries, permissions, lifecycle and revocation, rate limiting, privacy and data handling. Distinguish explicit owner decisions, feature requirements and current implementation; account for the separate F02 seat/invitation design without duplicating it.
- Boundaries: No auth contract, runtime, code, role, grant, cryptographic or security-policy changes, and no new access rule or owner approval. Preserve DEC-1 and QB-8; route unclear security rules through Michael for owner words before implementation. F19 route overlap and shared generator needs are dependencies, not authorization to change another lane's files. F01-U01 and other F01 implementation units remain separate counted work. This claim does not start them.
- Accounting: Explicitly uncounted follow-up; no work-unit row, total or estimate changes.
