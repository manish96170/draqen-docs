# FL09 Integrations: git, chat, webhooks

Features: F20 (git, Slack, Teams, thread sync, intake), F19 (outgoing and incoming webhooks), F18 (generated rules), F06 (`pr_merged` gate). UI: `ui/admin-integrations.md`, `ui/issue-detail.md` (git panel).

---

## 1. Git webhook to PR link and status mapping

```mermaid
sequenceDiagram
    autonumber
    participant G as GitHub or GitLab
    participant E as Inbound edge
    participant DB as Postgres
    participant R as events-rules
    participant I as Issues service
    G->>E: webhook (PR opened, branch created, review, check)
    E->>E: size cap, resolve integration, verify HMAC or token before parsing
    E->>DB: write receipt, idempotency claim by delivery id
    E->>E: extract keys from branch, title, description, commits
    E->>DB: upsert git_links (all issues named) unless event older than last_event_at
    DB-->>R: git_link.created or git_link.updated
    R->>R: generated git_mapping rule: category in from_categories and never_backwards
    R->>I: set status to mapped status as integration actor
    I->>DB: issue.status_changed via git
    Note over G,I: PR merged moves to Done, merged is terminal except later reopened
```

**What the user sees:** PR chips on the issue with state, checks and review summary; the issue moves to In Progress when a branch is created and to Done when the PR merges.

**What the system does:** key regex `(?i)(?<![A-Za-z0-9])([A-Za-z][A-Za-z0-9]{1,9})-(\d{1,7})(?![A-Za-z0-9])`; checks aggregation (failure beats pending beats success); `changes_requested` beats `approved`; out-of-order events are dropped as stale; links are created even without a repo link; restricted issues stay visible only to level members while mapping rules still run as system.

**Touches:** tables `integrations`, `git_links`, `repo_links`, `integration_events` (receipts), `rules` (kind `git_mapping`); events `git_link.created|updated`, `issue.status_changed`, `integration.status_changed`; permissions `integration.git.manage`, `issue.git_link.read`, `issue.git_link.manage`; RULE-8..16, 18, 19 (F20).

---

## 2. Git link state machine and gate

```mermaid
stateDiagram-v2
    [*] --> BranchOnly: branch created
    BranchOnly --> Open: PR opened
    Open --> Draft: converted to draft
    Draft --> Open: ready for review
    Open --> Merged: merged
    Open --> Closed: closed unmerged
    Closed --> Open: reopened with later timestamp
    Merged --> Merged: reopened event with later timestamp may reopen
    Merged --> [*]
    note right of Merged
        Gate pr_merged counts git_links kind pr and state merged
        and optionally requires OpenPRCount equal 0
    end note
```

**What the user sees:** the Done transition is blocked with "needs a merged pull request" until a PR merges (see FL02 diagram 3).

**What the system does:** gate reads local `git_links` only (partial index), no provider call; entitlement `integrations_git` required at publish.

**Touches:** tables `git_links`, `gates`; events `gate.failed`, `git_link.updated`; permission `gate.manage`; RULE-16 (F20), RULE-19 (F06).

---

## 3. Connect an integration and health state machine

```mermaid
stateDiagram-v2
    [*] --> Connecting: admin starts OAuth or enters token
    Connecting --> Connected: Health ok, secrets sealed AES-256-GCM with AAD
    Connected --> Degraded: 2 failed checks or 429 and 5xx burst
    Degraded --> Connected: checks recover
    Degraded --> Error: 5 consecutive failures
    Error --> Connected: reconnect or rotate credentials
    Connected --> NeedsReauth: refresh invalid_grant
    NeedsReauth --> Connected: admin re-authorises
    Connected --> Disconnected: disconnect, secrets nulled
    Error --> Disconnected: disconnect
    Disconnected --> [*]: purged after 30 days
```

**What the user sees:** status chip per integration, notices to admins on every status change, a confirmation listing routes and repo links affected when disconnecting.

**What the system does:** job `integrations.health` every 5 min (60 s while degraded), token refresh 10 min before expiry with jitter, outbound HTTP through `safehttp` (https only, SSRF guard), plan limit `integrations.max_count`.

**Touches:** tables `integrations` (`config_enc`, `config_enc_version`); events `integration.connected|updated|credentials_rotated|status_changed|disconnected`; jobs `integrations.health`, `integrations.refresh_token`, `tick-integrations`; permissions `integration.read`, `integration.credentials.rotate`, `integration.slack.manage`; RULE-1..7 (F20).

---

## 4. Slack or Teams intake with visibility tags

```mermaid
flowchart TD
    A["Message, reaction or mention in intake channel"] --> B["Verify signature, resolve workspace from integration row"]
    B --> C{"Trigger kind and author linked staff member"}
    C -- reaction by linked member --> D["Create issue from message modal"]
    C -- message in channel --> D
    D --> E["Title = first line up to 120 chars, description with permalink, team last used"]
    E --> F["issues.channel slack, intake_source_id, issue.created"]
    F --> G["Thread link chat_thread_links with audience internal or external"]
    G --> H["Later reply in thread"]
    H --> I{"Starts with tag after trim"}
    I -- "#internal or no tag" --> J["comment internal"]
    I -- "#customer or #external" --> K{"Linked internal staff and link allow_external_replies and permission"}
    K -- yes --> L["comment external, tag stripped"]
    K -- no --> J
```

**What the user sees:** a Draqen card under the Slack thread; replies in the thread land as internal comments by default; staff can type `#customer` first to answer the customer when the admin allowed it.

**What the system does:** safe default is internal (ambiguous means internal); tags only parsed at the start; origin tag `chat:<integration_id>` prevents echo; outbound sync of internal comments only if `sync_internal_comments` and the audience is internal; external channels get only the customer projection.

**Touches:** tables `intake_sources`, `chat_thread_links`, `chat_thread_messages`, `comments`, `identity_links`; events `issue.created` (source slack|teams), `comment.created` (source chat), `chat_message.posted|failed|suppressed`; permissions `integration.chat.use`, `intake.manage`, `comment.create.external`; RULE-20..30 (F20).

---

## 5. Outgoing webhook delivery, retry and auto-disable

```mermaid
sequenceDiagram
    autonumber
    participant EV as Outbox fan-out
    participant DB as Postgres
    participant W as Delivery worker
    participant X as Receiver
    EV->>DB: coalesce events per tx and entity, id = uuidv5(webhook, event)
    EV->>DB: visibility checks, include_internal, include_restricted re-check
    EV->>DB: insert webhook_deliveries pending
    W->>W: resolve DNS again, block private ranges
    W->>X: POST with Draqen-Signature, timeout_ms
    alt 2xx
        X-->>W: ok
        W->>DB: succeeded, consecutive_failures reset to 0
    else failure
        W->>DB: retry after 1 min, 1 h, 6 h
        W->>DB: after attempt 4 status dead, consecutive_failures + 1
        alt reaches auto_disable_after (default 5)
            W->>DB: webhook disabled_failures, webhook.auto_disabled
        end
    end
```

**What the user sees:** a delivery log per hook with redeliver button, system notice to admins on auto-disable.

**What the system does:** payload over 256 KB goes to S3, over 1 MB truncated with `_truncated`; deliveries retained 30 days; redeliver creates a new row with a fresh timestamp and signature; deleted hooks cancel queued deliveries.

**Touches:** tables `webhooks`, `webhook_deliveries`; events `webhook.created|updated|enabled|disabled|auto_disabled|secret_rotated|test_sent`, `webhook_delivery.dead`; permissions `webhook.manage`, `webhook.redeliver`, `webhook.secret.rotate`, `webhook.internal.enable`; RULE-1..19 (F19).

---

## 6. Create webhook with secret and test event

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin
    participant API as Webhooks API
    participant DB as Postgres
    participant X as Receiver
    A->>API: POST webhook url, resource_types, team_ids
    API->>API: https, SSRF resolve check, count limit, scope by team admin rights
    API->>DB: insert webhook, secret sealed
    API-->>A: 201 with secret shown once
    A->>API: send test
    API->>X: single synchronous attempt, timeout 5 s, body flagged test true
    X-->>API: status
    API-->>A: result and response snippet
    A->>API: rotate secret
    API->>DB: previous secret signs Draqen-Signature-Previous for 24 h
```

**What the user sees:** a secret shown once, a test result, and a warning dialog before turning on internal data.

**What the system does:** `include_internal` needs `webhook.internal.enable`, an acknowledgement and the workspace policy; turning it off needs only `webhook.manage`; both directions audited.

**Touches:** tables `webhooks`, `audit_log`; events `webhook.created`, `webhook.test_sent`, `webhook.secret_rotated`, `webhook.internal_access_changed`; permissions `webhook.manage`, `webhook.read`; RULE-1..5, 11, 15 (F19).

---

## Related flows

- Incoming webhooks that trigger rules (bearer secret, `Webhook-Id` idempotency, receipts): [FL07 diagram 8](FL07-rules-and-automation.md).
- Channel routes compiled to rules and chat posting ledger: [FL07 diagram 7](FL07-rules-and-automation.md).
- Import and two-way sync connectors: [FL10](FL10-import-sync-export.md).
