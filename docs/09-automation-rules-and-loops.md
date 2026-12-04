# Automation: Rules and Loops

> Naming note (Stage 1 review): this file and `glossary.md` use "Loops" as the name of Layer 2 (agent-driven automation). Linear's current public docs, as read in the review, call these Automations (formerly Loops; Not verified beyond that reading). Under owner rule NAM-1 (batch 28) Linear names win in user-facing text, so a rename of the user-facing name may be required. No rename has been decided or made here; Layer 1 deterministic Rules stay separate from Layer 2 either way (owner question).

## What Linear "Loops" actually are
From Linear's docs: Loops are **agent-driven** automations. They run on a schedule (hourly to yearly) or on events (issue/project/initiative/cycle/release triggers, pull request events, Slack messages, webhooks, triage). Each run executes instructions written in natural language through Linear Agent, can use connectors (MCP, Slack), and is limited by "Capabilities & access" (team scope, reasoning level, code access read/write, web access, external sources). They keep **run history** and **published versions** (restore), can be saved as workspace **templates**, "Run now", and are metered by **AI credits**. Limits: 100 loops per team, 500 per workspace, 8 conditions per loop.

Important: a loop is not a deterministic "if field X empty, set status Y" rule. That requirement is a different, simpler thing, so Draqen splits it in two layers.

## Layer 1: Rules (deterministic, no AI) - Phase 1/2
Declarative `trigger -> conditions -> actions`. **Gates/validators run inside the originating DB transaction (they can block). Automation rules run after commit from the event outbox (decided Nov 16, events D-evt-4)**, with a loop guard (chain id and depth).
- Triggers: issue created/updated, status transition, field changed, schedule, SLA breach, PR event.
- Conditions: field equals/empty/in, label, assignee, team, project, age.
- **Gates (validators):** block or revert a transition if required fields/comment/approver are missing, with a clear error in UI and API. (This is the "required field then do something" need.)
- Actions: set field, change status, assign, comment, add label, create sub-issue, call webhook, notify.
- Run history, dry-run/test mode, versioning, enable/disable.

## Layer 2: Loops (agent, optional) - Phase 4
Same shape as Linear's loops, built on our `agent` module:
- Trigger = any rule trigger + schedule + webhook + Slack message.
- Instructions in natural language; model/provider pluggable (Bedrock first, since we already use AWS); per-loop token budget instead of credits.
- Tools = Draqen API (scoped) + MCP connectors; permission model: team scope, read/write, web on/off, may change entities beyond trigger (default off).
- Safety: every agent write is attributed to the loop, visible in run history, and undoable where possible; human approval step for risky tools; loop recursion guard.
- Costs tracked per loop; hard monthly cap.

## Shared pieces
Run history table, version table, template table, permission checks (`manage_rules`, `manage_loops`), webhook triggers with `Webhook-Id` idempotency and signature, queue per ADR-004.

## Catalog mapping
C3 gates, C5 actions, C6 triggers (Layer 1); new C10-C14 (Layer 2) in the catalog additions.
