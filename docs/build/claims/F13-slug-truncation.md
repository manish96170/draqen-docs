# Claim F13-slug-truncation

- Unit: F13 follow-up of api #237 (uncounted, not a unit row): grapheme-safe slug truncation, Michael's call of Dec 20 2026 (item 4)
- Lane: D
- Session: Alan
- Date: 2026-12-20
- Branch: lane-D/F13-slug-truncation
- Status: merged (api #241, Dec 21 2026, merge `edf1e17f`; four independent review rounds; no new dependency, see the lane D entry)
- Scope: no new dependency. Cut at the last hyphen before the limit (a hyphen is never inside a grapheme); if a single word is longer than the limit, cut at a code point and drop trailing combining marks; counts are Unicode code points on the NFC form (80 articles, 60 categories); the URL-encoded length is not capped. Tests: Devanagari, Arabic, Thai and a CJK mix, before the `-2` suffix. If the tests show a real failure, the dependency question (licence and size) goes to Michael.
