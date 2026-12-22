# Claim F14-U-08-contract

- Unit: F14-U-08 follow-up (uncounted, not a unit row): contract alignment of `contract/customers.yaml` with the merged api #242 and the owner answer of Dec 22 2026 (D22-1) and Michael's calls (D22-2)
- Lane: D
- Session: Alan
- Date: 2026-12-22
- Branch: lane-D/F14-U-08-contract
- Status: merged (api #244, Dec 22 2026, merge `1fdd7116`; four independent review rounds; see DECISIONS, Dec 22)
- Scope: `contract/customers.yaml` only (plus its tests): `linkCustomerProject` gets `422 project_link_limit` (500 live links, i18n key `customers.error.project_link_limit`) and keeps `409`; `unlinkCustomerProject` gets `x-permissions: [customer.edit, project.read]` with mode `all` and a documented `404` for a project that is not linked; `Note.body` and `NoteWrite.body` use an envelope-typed `RichTextDoc` (`{schema:1, doc}`, ADR-007) defined in `customers.yaml` (F04, F10 and F11 are not changed); the service in `internal/customers` returns and accepts the envelope. No other lane's module is touched.
