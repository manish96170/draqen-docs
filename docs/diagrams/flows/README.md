# Flow diagrams

Mermaid `sequenceDiagram`, `flowchart` and `stateDiagram-v2` diagrams for the main Draqen flows. Each diagram is followed by what the user sees, what the system does and the exact events, tables, jobs and permissions touched (names taken from `catalogs/events.md`, `catalogs/permissions.md` and the feature docs; table names follow `data-model/`). RULE-n references point to section 7 of the named feature doc.

| File | Flow group | Diagrams | Features | UI pages (`../../ui/`) |
|---|---|---|---|---|
| [FL01](FL01-auth-and-session.md) | Auth and session: host token, JIT, local+TOTP, magic link and stub claim, OIDC and SAML, API key and OAuth, break-glass | 7 | F01, F02, F19, F26, ADR-006 | shell, preferences, admin-access |
| [FL02](FL02-issue-lifecycle.md) | Issue create, edit, status gate, move, delete and undo, duplicate, merge | 7 | F04, F06, F16, F26, S1 | issue-create, issue-detail, issue-list |
| [FL03](FL03-comments-and-attachments.md) | Internal vs external comments, mentions, uploads and scan, translate | 5 | F05, F17, F24 | issue-detail |
| [FL04](FL04-views-search-filters.md) | Filter AST local vs server, saved views, subscription matcher, search | 5 | F07, F26, F08 | views-search-home, issue-list |
| [FL05](FL05-customer-and-visibility.md) | Customer tickets, org/own visibility, hide label, shares, security levels, org grants | 7 | F14, F02, S1, F04 | customers-support, issue-detail |
| [FL06](FL06-service-desk-email-sla.md) | Inbound/outbound email, stub users, SLA clock and escalation, CSAT, canned and macros, queue | 8 | F16, F15, F14 | customers-support, admin-sla, admin-integrations |
| [FL07](FL07-rules-and-automation.md) | Rule dispatch after commit, conditions, delay, loop guard, quota, dry run, channel routing, incoming webhook | 8 | F18, F20, F19, F15, F25 | admin-automation |
| [FL08](FL08-notifications-and-realtime.md) | Recipients and channels, inbox, quiet hours and digests, push, SSE and poll sync, prefs | 6 | F17, F26 | inbox, preferences, responsive-pwa, shell |
| [FL09](FL09-integrations.md) | Git PR to status, integration health, Slack/Teams intake and tags, outgoing webhooks | 6 | F20, F19, F18, F06 | admin-integrations, issue-detail |
| [FL10](FL10-import-sync-export.md) | Import wizard, dry run, fast path, rollback, incremental, two-way sync, export | 7 | F21, F06, F25 | admin-data |
| [FL11](FL11-planning.md) | Cycles, project updates, roadmap share, releases and notes | 6 | F11, F10, F12 | planning |
| [FL12](FL12-docs-kb-translation.md) | Collab rooms, document tree, KB publish and public site, translation | 7 | F12, F13, F24 | knowledge-docs |
| [FL13](FL13-admin-config.md) | Draft/publish, workflow validation, status deletion, required backfill, blueprints, settings | 7 | F06, F02, F03, F18 | admin-workflow, admin-fields, admin-workspace, admin-teams, admin-access |
| [FL14](FL14-billing-licence-ban.md) | Seats, true-up, vouchers, trial/grace/ban, superadmin, abuse, licence | 8 | F25, F01, F21 | admin, instance console |
| [FL15](FL15-access-control.md) | Role resolution, role publish, view-as, elevation, access request, member lifecycle | 7 | F02, F01, F03, S1 | admin-access, admin-teams |

Total: 101 diagrams. All were parsed with `mermaid@10` (`mermaid.parse` under jsdom) without errors; they were not rendered to images.

Dashboards (F23) and the SDK/CLI/MCP surfaces (F28) are not covered here.
