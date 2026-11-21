# FL06 Service desk: email, SLA, CSAT and macros

Features: F16 (primary), F15 (SLA), F14 (customers), F04, F17. UI: `ui/customers-support.md`, `ui/admin-sla.md`, `ui/admin-integrations.md` (email).

---

## 1. Inbound email pipeline and threading

```mermaid
flowchart TD
    A["Mail arrives at SES rule set or IMAP poll"] --> B["Store raw eml encrypted, then email_messages row"]
    B --> C{"Duplicate Message-ID"}
    C -- yes --> Z["Ignore"]
    C -- no --> D{"Auto-submitted, bulk, autoreply headers"}
    D -- yes --> Y["Store as dropped, no ticket, no ack"]
    D -- no --> E["Resolve sender and apply sender policy"]
    E --> F{"Quarantine"}
    F -- yes --> Q["status quarantined, agents notified"]
    F -- no --> G{"Thread match: In-Reply-To, References, subject token KEY-n, merged_into"}
    G -- matched --> H["Comment external on ticket"]
    G -- none --> I["Create ticket from intake_sources mapping"]
    H --> J{"Ticket resolved"}
    J -- "within reopen_window_days" --> K["Reopen via PatchTx"]
    J -- no --> L["Keep status"]
    I --> M["Strip quotes and signature, attachments scan, ack mail once per sender per 10 min"]
    H --> M
```

**What the user sees:** the sender's email becomes a ticket or a reply in the existing thread; agents see quarantined mail in a queue and can release it.

**What the system does:** pipeline order from 05 section 6.4; the raw `.eml` is stored first; quoted history and signatures stripped; attachments limited to 20 files, 10 MB by default, blocked extensions, scanned; the ack carries `Auto-Submitted: auto-generated` to avoid loops.

**Touches:** tables `email_messages`, `issue_email_participants`, `intake_sources`, `email_addresses`, `files`; events `email_message.received|matched|rejected|quarantined|released`, `issue.created`, `comment.created` (source email), `issue.reopened`; permissions `email.message.read`, `email.quarantine.manage`, `intake.manage`; RULE-43..51, 59 (F16).

---

## 2. Sender resolution and stub users

```mermaid
sequenceDiagram
    autonumber
    participant IN as Inbound pipeline
    participant CU as Customers service
    participant ID as Identity service
    participant DB as Postgres
    IN->>CU: resolve sender email
    CU->>DB: customer_contacts by lower(email)
    alt contact exists
        CU-->>IN: contact and customer
    else verified or staff domain match with create_contacts_from_email
        CU->>ID: CreateStub user (no seat, no credentials)
        ID->>DB: users status stub, member status stub
        CU->>DB: contact with is_stub true and SetMemberCustomer
        CU-->>IN: new stub contact
    else unknown sender
        CU-->>IN: apply unknown_sender_action quarantine or drop or create
    end
    Note over DB: Later the person claims by magic link, stub becomes a seat
```

**What the user sees:** agents see the requester under the right customer even though that person never signed up; the customer page lists stubs.

**What the system does:** unverified domains map for email resolution only, never for joining; stubs never count as seats; claiming flips status and runs the seat check (see FL01 diagram 4).

**Touches:** tables `users`, `workspace_members`, `customer_contacts`, `customer_domains`; events `member.stub_created`, `customer.contact_added`, `member.placeholder_claimed`; job `customer.domain_verify`; RULE-12, 19..21 (F14), RULE-47, 48 (F16).

---

## 3. Outbound mail: send, retry, bounce and suppression

```mermaid
sequenceDiagram
    autonumber
    participant API as Comment service
    participant Q as email.send queue
    participant P as Provider SES or SMTP
    participant WH as Provider webhook
    participant DB as Postgres
    API->>DB: external comment, email_message queued
    DB-->>Q: email_message.queued
    Q->>DB: recipients minus suppressed, max 50, no BCC
    Q->>P: send with Auto-Submitted and List-Unsubscribe
    alt transient error
        P-->>Q: error
        Q->>Q: backoff 1m 5m 30m 2h 6h
        Q->>DB: after 5 attempts failed, email_message.failed, notice
    else accepted
        P-->>Q: provider message id
        Q->>DB: status sent
    end
    P-->>WH: delivered, bounce, complaint
    WH->>DB: resolve by provider_message_id, verify signature
    WH->>DB: hard bounce adds email_suppressions, soft bounces 3 times suppress
```

**What the user sees:** agents see delivery status chips on each external comment (sent, delivered, bounced) and a notice for failures.

**What the system does:** provider resolution address, then domain, then workspace default, then instance SES; sending respects `emails_sent` metering (over limit keeps rows `queued` with `plan_limit`); suppression applies to outbound only, inbound still creates tickets.

**Touches:** tables `email_messages`, `email_suppressions`, `email_domains`, `usage_counters`; events `email_message.sent|delivered|bounced|complained|failed`, `email_suppression.added`; permissions `email.suppression.manage`, `email.address.manage`, `email.domain.verify`; RULE-52..58, 60 (F16).

---

## 4. SLA timer lifecycle

```mermaid
stateDiagram-v2
    [*] --> Running: issue created or entered triage, policy resolved
    Running --> Paused: pause rule matches status or filter
    Paused --> Running: pause ends, paused_total_s added
    Running --> Met: first external staff reply or completed category
    Running --> Breached: now reaches due_at
    Paused --> Breached: pause started after breach does not extend
    Breached --> Met: resolved after breach, counted late
    Running --> Stopped: canceled, deleted, override stop, policy detached
    Met --> Running: reopen with resume behaviour for resolution timer
    Breached --> [*]
    Met --> [*]
    Stopped --> [*]
```

**What the user sees:** a countdown chip per ticket (first response, resolution, triage) that turns amber at risk, red on breach and grey when paused; queues sort by `sla_next_due_at`.

**What the system does:** recomputation runs inside the triggering transaction (never from a rule); due time uses the calendar and holidays (`Adv`); after breach pauses do not move `due_at`; reopen resumes and adds the gap to `paused_total_s`.

**Touches:** tables `issue_sla`, `issue_sla_pauses`, `sla_policies`, `sla_calendars`, `issues.sla_state`, `issues.sla_next_due_at`; events `issue_sla.set|paused|resumed|due_changed|met|at_risk|breached|stopped`; permissions `sla.read`, `sla.override`; RULE-1..25 (F15).

---

## 5. SLA tick: at-risk, breach and escalation

```mermaid
sequenceDiagram
    autonumber
    participant T as tick-sla scheduler
    participant W as SLA worker
    participant DB as Postgres
    participant R as Rules engine
    participant N as Notifier
    T->>W: due timers where next_check_at is reached
    W->>DB: SELECT issue_sla FOR UPDATE, re-read state
    alt state changed meanwhile
        W-->>T: no-op
    else step due
        W->>DB: append fired_step_ids, outbox sla key per step
        W->>DB: implicit 100 percent step sets breached_at to due_at
        DB-->>N: issue_sla.at_risk or issue_sla.breached
        DB-->>R: escalation actions as system actor, origin_tag sla
        R->>DB: reassign, notify, set priority
    end
    Note over W: After an outage every missed step fires in order with catch_up true
```

**What the user sees:** notifications to assignees and team support lead (`sla_warning`, `sla_breach`), escalation side effects like reassignment to the team lead.

**What the system does:** each step idempotent through `fired_step_ids` and outbox key `sla:{id}:{epoch}:step:{step}`; escalation never bypasses gates; failing action does not roll back the breach and is recorded.

**Touches:** tables `issue_sla`, `rule_runs`; events `issue_sla.at_risk`, `issue_sla.breached`, `issue_sla.escalation_triggered`, `rule_run.completed`; jobs `tick-sla`, `sla.reevaluate_pause`; permission `sla.escalation.manage`; RULE-24..30 (F15).

---

## 6. CSAT survey

```mermaid
flowchart TD
    A["Issue enters completed category"] --> B{"csat.enabled for team or workspace and plan csat"}
    B -- no --> X["No survey row, skip reason recorded"]
    B -- yes --> C["Create csat_surveys scheduled at now plus send_delay_s"]
    C --> D["Job sends email with token, in-ticket prompt shown"]
    D --> E{"Reopened before send"}
    E -- yes --> F["Survey skipped reason reopened"]
    E -- no --> G["Customer answers by token or in ticket"]
    G --> H["csat_response.submitted, token single use"]
    H --> I{"score at or below csat.alert_below"}
    I -- yes --> J["system_notice to team leads"]
    I -- no --> K["Stored for reports"]
    D --> L["Expiry job marks expired"]
```

**What the user sees:** customers get a one-click rating mail and an in-ticket prompt; leads get an alert on poor scores.

**What the system does:** one open survey per issue, first answer wins, second answer `410 survey_closed`; results hide restricted responses beyond a count; export strips emails without `csat.export`.

**Touches:** tables `csat_surveys`, `csat_responses`, `csat_templates`; events `csat_survey.scheduled|sent|expired|skipped`, `csat_response.submitted`; permissions `csat.manage`, `csat.read`, `csat.respond`, `csat.export`; RULE-30..37 (F16).

---

## 7. Agent reply with canned response and macro

```mermaid
sequenceDiagram
    autonumber
    participant A as Agent
    participant UI as Composer
    participant API as Reply API
    participant DB as Postgres
    A->>UI: insert canned (shortcut or picker)
    UI->>API: render canned with issue and customer merge fields
    API-->>UI: rich text in customer language, allowed fields only
    A->>UI: run macro (reply, set status, add label, assign)
    UI->>API: POST /v1/issues/id/reply with set_fields, cc, follow-up, translate preview hash
    API->>DB: one tx: validate, comment, optional transition, cc, reminder
    alt gate fails
        API-->>UI: 422 gate_failed, tx rolled back, draft kept
    else ok
        API->>DB: macro.executed, canned_response.used, email enqueue
        API-->>UI: 201
    end
```

**What the user sees:** a reply drafted from a template in the customer's language, sent with a status change in one click; the follow-up reminder appears in the inbox later unless the customer replies.

**What the system does:** macros run their items in order in one transaction through the normal services as the running user; render language order is contact locale, issue source language, workspace default; personal macros are invisible to admins.

**Touches:** tables `canned_responses`, `macros`, `comments`, `reminders`, `template_usage_daily`; events `canned_response.used`, `macro.executed`, `comment.created`, `issue.status_changed`; permissions `canned.read`, `canned.manage`, `macro.read`, `macro.run`, `macro.manage`, `comment.create.external`; RULE-11..23 (F16).

---

## 8. Ticket queue: claim, claim next and collision detection

```mermaid
sequenceDiagram
    autonumber
    participant A1 as Agent one
    participant A2 as Agent two
    participant API as Queue API
    participant DB as Postgres
    A1->>API: claim next from view
    API->>DB: SELECT first row FOR UPDATE SKIP LOCKED
    API->>DB: PatchTx assignees source claim
    API-->>A1: ticket DQ-40
    A2->>API: claim next at same moment
    API-->>A2: next ticket (never same row)
    A1->>API: presence beat composing external every 10 s
    A2->>API: open DQ-40 and compose
    API-->>A2: collision warning, A1 composing within 120 s
    Note over DB: Presence rows expire in 30 s, no events, fails open
```

**What the user sees:** "claim next" opens the oldest by SLA due; a banner warns when a colleague is typing a reply to the same ticket.

**What the system does:** claim returns `409 already_claimed` when another agent holds it; round robin assigns on `issue.created` for email, form, slack and api channels; presence never blocks the UI.

**Touches:** tables `issue_presence`, `queue_configs`, `issues`; events `issue.assignee_added` (source claim or rule), `queue.round_robin_assigned`, `queue_config.updated`; permissions `issue.assign.self`, `issue.update`; RULE-1..9 (F16).

---

## Related flows

- Merge tickets (preview, atomic move, undo, email re-pointing, SLA stop): [FL02 diagram 7](FL02-issue-lifecycle.md). Mail with the source key after a merge is matched to the target through `merged_into_issue_id` (diagram 1 above, threading step).
- Customer visibility of tickets and sharing: [FL05](FL05-customer-and-visibility.md).
- Escalation actions run through the rules engine: [FL07](FL07-rules-and-automation.md).
