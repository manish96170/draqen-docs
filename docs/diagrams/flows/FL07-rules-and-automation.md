# FL07 Rules and automation

Features: F18 (primary), F20 (channel routes, git mapping), F19 (incoming webhook), F15 (SLA escalation), F25 (quota). `09-automation-rules-and-loops.md` (Layer 1 deterministic rules; Layer 2 agent loops are Phase 4 and not drawn here). UI: `ui/admin-automation.md`.

Rule of thumb: **gates run inside the originating transaction and can block; rules run after commit from the outbox** (D-evt-4), serial per issue, with a loop guard.

---

## 1. Event to rule dispatch after commit

```mermaid
sequenceDiagram
    autonumber
    participant TX as Originating tx
    participant OB as Outbox relay
    participant EV as events-rules consumer
    participant DB as Postgres
    participant RE as Rule evaluator
    TX->>DB: change, issue_events, outbox row, commit
    OB->>EV: publish by scope.issue_id (serial per issue)
    EV->>DB: lock issue, re-read current state
    EV->>DB: load rules by trigger where enabled, published, not paused
    EV->>RE: for each rule in sort_key order
    RE->>RE: scope check, trigger filter, conditions
    RE->>DB: insert rule_runs (persisted if matched or debug)
    RE->>RE: execute actions, stop_processing halts later rules
    RE->>DB: rule_run_actions with before and after
    DB-->>OB: rule_run.completed or failed events
```

**What the user sees:** the rule's effects shortly after the user action (typically within seconds); a run appears in the rule's History.

**What the system does:** rules never run inside the user's transaction; the evaluator re-reads current issue state under the per-issue lock; imports and syncs (`origin.type in import, sync`) never trigger rules; run id is `uuidv5(rule_id, trigger_event_id)` so redelivery skips already applied actions.

**Touches:** tables `rules`, `rule_versions`, `rule_runs`, `rule_run_actions`, `rule_scope_items`, `outbox`; consumer `events-rules`; events `rule_run.completed|failed|skipped|dry_run_completed`; permissions `rule.read`, `rule.run.read`; RULE-1..5, 29, 32 (F18).

---

## 2. Conditions, branching and action execution

```mermaid
flowchart TD
    A["Matched trigger"] --> B{"Rule scope: team, project, type, actor_group"}
    B -- no --> S["skipped_no_match not persisted"]
    B -- yes --> C{"Trigger filter AST with changed, changed_from, changed_to"}
    C -- no --> S
    C -- yes --> D["Walk node tree"]
    D --> E{"condition or if node"}
    E -- "false and on_false stop" --> S
    E -- "false and else" --> F["Jump to else branch"]
    E -- true --> G["Run action: set field, status, assign, comment, label, sub-issue, webhook, notify"]
    F --> G
    G --> H{"Action error"}
    H -- "on_error stop" --> I["Run status error or partial"]
    H -- continue --> J["Record failed action, next"]
    G --> K["All done: applied"]
    I --> L["consecutive_failures + 1"]
    L --> M{"reaches auto_disable_after 10"}
    M -- yes --> N["pause_reason consecutive_failures, rule.auto_disabled, rule_notice to owner"]
```

**What the user sees:** in run history each action with before and after values, skipped reason or error; owners receive a notice when a rule is auto-disabled.

**What the system does:** actions call the normal services as `run_as` (owner or system), so permissions and gates apply (gates never bypassed); actions per rule at most 20; `partial` when at least one action applied before an error and no rollback.

**Touches:** tables `rules`, `rule_runs`, `rule_run_actions`; events `rule_run.completed`, `rule_run.failed`, `rule.auto_disabled`, `rule.invalidated`; permissions `rule.runas.system`, `rule.runas.restricted`; RULE-6..9, 14, 24 (F18).

---

## 3. Delay node and schedule triggers

```mermaid
stateDiagram-v2
    [*] --> Evaluating
    Evaluating --> Waiting: delay node reached, rule_delays pending with resume_at
    Waiting --> Resuming: tick-rule-delays at resume_at
    Resuming --> Evaluating: re-read subject, continue at resume_path
    Waiting --> Canceled: rule disabled or deleted, subject deleted
    Resuming --> Canceled: rule paused or version invalidated
    Evaluating --> Applied: last action done
    Canceled --> [*]
    Applied --> [*]
    state "Schedule trigger" as ST {
        [*] --> NextFire
        NextFire --> Fire: next_fire_at reached in rule timezone
        Fire --> NextFire: recompute, minimum 5 minutes
    }
```

**What the user sees:** runs in `waiting` status with the resume time; disabling a rule cancels waiting delays by default.

**What the system does:** a delay snapshot (at most 16 KB) is stored; resuming does not count against the quota again; at most 50,000 pending delays per rule; schedule rows `rule_schedules` kept in sync on publish and enable.

**Touches:** tables `rule_delays`, `rule_schedules`, `rule_runs`; events `rule_delay.scheduled|fired|canceled`; jobs `tick-rule-delays`, `tick-rule-schedules`; RULE-19..21 (F18).

---

## 4. Loop guard and chain depth

```mermaid
flowchart TD
    A["User edits issue"] --> B["Event chain_id c1, depth 0"]
    B --> C["Rule R1 runs, action writes issue"]
    C --> D["New event: actor rule, chain c1, depth 1, chain_rules R1"]
    D --> E{"Candidate rule R2"}
    E --> F{"depth less than max_chain_depth, instance cap 10"}
    F -- no --> X["blocked_loop, rule_run.skipped, not counted"]
    F -- yes --> G{"R2 already in chain_rules"}
    G -- yes --> X
    G -- no --> H{"actor type rule and allow_rule_origin_events false"}
    H -- yes --> X
    H -- no --> I["R2 evaluates"]
    I --> J["Writes depth 2, chain_rules R1 R2"]
```

**What the user sees:** blocked evaluations appear in history as "blocked, loop"; the rule editor warns on obvious cycles at publish (for example sync-owned fields).

**What the system does:** every action write carries `chain_id`, `depth = trigger.depth + 1` and `origin={rule}`; webhooks, notifications and delivery events never feed rules; notifications inside one chain are deduped.

**Touches:** tables `issue_events` (`chain_id`, `chain_depth`, `origin`), `rule_runs`; events `rule_run.skipped`; setting `rules.default_max_chain_depth`; RULE-10, 11 (F18), RULE-3 (F17).

---

## 5. Quota, metering and plan-limit pause

```mermaid
sequenceDiagram
    autonumber
    participant D as Dispatcher
    participant UC as usage_counters
    participant DB as Postgres
    participant N as Notifier
    D->>UC: increment rule_evaluations for matching enabled rule
    UC-->>D: new ordinal
    alt ordinal within rules.runs_per_month
        D->>D: run rule
    else over limit
        D->>DB: run blocked_limit with skip_reason limit_throttled
        D->>DB: pause all rules pause_reason plan_limit (once)
        DB-->>N: usage.limit_reached, system_notice to Owners and Admins
    end
    Note over DB: Upgrade or month rollover calls rules.ResumePlanLimit
```

**What the user sees:** a banner on the usage page and in Automation "rules paused, limit reached"; one in-app and one email notice at first 100 %.

**What the system does:** metering is exact for rule evaluations (counted once per enabled, published, non-paused rule matching the trigger), thresholds 80, 95 and 100 % with idempotent `usage_events` rows; throttled runs are counted separately and never silently dropped.

**Touches:** tables `usage_counters`, `usage_events`, `rules` (`pause_reason`); events `usage.limit_warning|reached|cleared`, `rule.disabled`; permissions `rule.limit.raise`; RULE-12, 13 (F18), RULE-9..12 (F25).

---

## 6. Dry run, explainer and publish validation

```mermaid
flowchart TD
    A["Editor saves draft with expected_version"] --> B{"Click Test"}
    B --> C["Select real issue or event"]
    C --> D["Simulate draft: evaluate conditions, compute after values, resolve recipients, check permissions and gates"]
    D --> E["Result with trace, nothing written, rule_runs dry flag kept 30 days"]
    A --> F{"Click Publish"}
    F --> G["Validate schema, registry keys, ids in scope, smart values, delay limits, SSRF for webhook.call"]
    G -- errors --> H["Inline errors with JSON path"]
    G -- ok --> I{"base_version equals live"}
    I -- no --> J["409 rebase in UI"]
    I -- yes --> K["Tx: rule_versions, published_version_no, rule_references, schedules"]
    K --> L["rule.published"]
    A --> M["Explain: why did or did not rule R run for issue I"]
    M --> N["Ordered checks from persisted run or re-evaluation of retained data"]
```

**What the user sees:** a Test button with a step-by-step trace, an Explain panel for support questions, publish errors pointing at the exact node.

**What the system does:** dry runs use `Simulate` of every action and do not count against the quota; explainer is read-only and free; version restore creates a new draft.

**Touches:** tables `rules`, `rule_versions`, `rule_references`, `rule_runs`; events `rule.published`, `rule.version_restored`, `rule.created|updated`, `rule.enabled|disabled`; permissions `rule.test`, `rule.edit`, `rule.publish`, `rule.enable`; RULE-15, 16, 25, 26 (F18).

---

## 7. Channel route compiled into a rule (Slack and Teams)

```mermaid
sequenceDiagram
    autonumber
    participant Adm as Admin
    participant API as Channel routes API
    participant RM as rules.Managed
    participant EV as events-rules
    participant CH as Chat integration
    participant S as Slack or Teams
    Adm->>API: create route (events, scope, text match, target channel, dedupe)
    API->>RM: CompileChannelRoute
    RM->>RM: rule kind channel_route, read only in editor
    Note over EV: Later an issue event happens
    EV->>EV: evaluate compiled rule, trigger filter by event created or updated
    EV->>CH: action chat.post with ledger claim
    CH->>CH: advisory lock per route and issue for once_per_issue
    CH->>CH: audience check, security level, external projection
    alt allowed
        CH->>S: post card with buttons
        CH->>CH: ledger row, thread link created
    else suppressed
        CH->>CH: chat_message.suppressed reason security_level or audience
    end
```

**What the user sees:** messages appear in the configured channel; admins edit routes in Integrations, not in the Rules editor.

**What the system does:** external channels (Slack Connect, shared Teams) only get customer-shared issues in the customer projection; security-level issues only reach bound internal targets; rate limit 1 message/s per channel.

**Touches:** tables `channel_routes`, `rules` (kind `channel_route`), `chat_message_ledger`, `chat_thread_links`; events `chat_message.posted|suppressed|failed`, `rule_run.completed`; permissions `integration.chat.use`, `integration.slack.manage`, `integration.teams.manage`; RULE-27 (F18), RULE-28..32 (F20).

---

## 8. Incoming webhook triggers a rule

```mermaid
sequenceDiagram
    autonumber
    participant X as External system
    participant E as Webhook endpoint
    participant DB as Postgres
    participant RE as Rule engine
    X->>E: POST with Bearer secret and Webhook-Id
    E->>E: endpoint exists, IP allow-list, constant time secret check
    E->>DB: lookup incoming_webhook_receipts by Webhook-Id within 24 h
    alt duplicate
        E-->>X: 202 duplicate true
    else rule paused or disabled
        E->>DB: receipt accepted, no run
        E-->>X: 202 with Draqen-Rule-State paused
    else
        E->>DB: receipt and rule run queued
        E-->>X: 202 accepted
        DB-->>RE: run with body as smart values (tainted)
    end
```

**What the user sees:** admin sees receipts and the secret once; sender sees 202 or a precise 401, 403 or 413.

**What the system does:** previous secret valid 24 h after rotation; payload is treated as untrusted in smart values; metering counts one evaluation.

**Touches:** tables `incoming_webhook_endpoints`, `incoming_webhook_receipts`, `idempotency_keys`, `rule_runs`; events `rule_run.completed`; permissions `rule.edit`, `webhook.secret.rotate`; RULE-20..22 (F19), RULE-22 (F18).
