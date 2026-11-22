# UI: Admin / SLA policies, calendars, escalations (draft v0.1)

Tier: P, after first release (default, owner may change); see `README-ui-set.md` section 1b.

Pattern (N14 b, Nov 20): settings rows, source badges, draft/publish bar, entitlement locks and permission gates follow design-system 5.37 and `ui/admin.md` section 3; this spec lists only its differences. Full text slimming of the repeated parts is a follow-up (see `review/ui-design/RESOLUTION.md`).
Status: draft from Nov 16 answers. Related: catalog G4, G7, G13; `ui/customers-support.md`; `11-data-model.md` 3.x SLA tables.

| Area (decided) | Behaviour |
|---|---|
| Targets | Policy = name + targets per priority: first response and resolution durations (business or calendar time); optional per issue type override |
| Calendars | Working days/hours, time zone, holidays (import list/ICS), per workspace default, team, or customer/tier; "24x7" calendar; preview next breach calculation |
| Pause rules | Statuses that pause the clock (e.g. Waiting on customer), plus conditions (pending on third party label); pause reasons logged |
| Escalations | Steps at 50/75/100% (and after breach +N): notify assignee/lead/channel, change priority, reassign, run rule; configurable per policy |
| Applicability | Filter (issue type, customer tier, label, team, channel) decides the policy; first match by order; default fallback policy |
| Reports | Compliance %, breaches, avg first response/resolution, by team/agent/customer/tier/priority, trend; exportable; dashboard widgets |
| Overrides | Agent/lead can adjust a ticket's SLA (extend/stop/reset) with required reason; audited; permission `sla.override` |

Engine: SLA clock computed on events (create, status change, comment, priority change) into `issue_sla` (`due_at`, `paused_since`, `paused_total_s`, `breached_at`); scheduler Lambda checks upcoming breaches via indexed `next_check_at`; emits `IssueSLA` webhook events `set`, `high_risk`, `breached`. Triage SLA uses the same engine. Draft and publish not required (versioned policies, changes apply to new tickets, with option "recalculate open tickets").
API: `/v1/sla/policies`, `/v1/sla/calendars`, `/v1/sla/reports`, `POST /v1/issues/{id}/sla/override`.
Open: recalculating open tickets on policy change is optional per change (proposal yes, with preview count).

**Data access:** `ui/data-access.md`. This page differs: admin saves are online-only (not queued); the effective value and source come from the response.
