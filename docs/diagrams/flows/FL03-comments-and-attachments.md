# FL03 Comments, mentions and attachments

Features: F05 (primary), F17 (notifications), F24 (translation), F16 (composer), S1. UI: `ui/issue-detail.md`.

---

## 1. Post a comment: internal versus external

```mermaid
flowchart TD
    A["Open composer"] --> B{"Member type"}
    B -- "customer or guest" --> C["Visibility fixed to external"]
    B -- staff --> D["Default from service_desk.composer.default_visibility, remembers last choice"]
    D --> E{"Switch to external"}
    E -- yes --> F["Warn: customer will see this, yellow tint removed"]
    E -- no --> G["Internal note, yellow tint"]
    C --> H["Submit with expected draft cleared"]
    F --> H
    G --> H
    H --> I["Tx: comment, mention diff, attachments link"]
    I --> J{"External mentions hidden user"}
    J -- yes --> K["422 hidden_mention warning"]
    J -- no --> L["Events, notifications, email enqueue for tickets"]
```

**What the user sees:** a visibly different composer for internal notes; a warning when mentioning someone hidden from customers; the comment in the thread with a visibility badge.

**What the system does:** customers can only create `external` (403 otherwise); `is_first_staff_reply` feeds the SLA first-response timer; `last_agent_reply_at` or `last_customer_reply_at` are set; composer drafts stay local per `(issue, visibility)`; "send and set status" applies comment and transition atomically (a gate failure keeps the draft).

**Touches:** tables `comments`, `issues` (`last_agent_reply_at`), `comment_mentions`, `attachments`; events `comment.created`, `issue_sla.met`, `email_message.queued`; permissions `comment.create.internal`, `comment.create.external`, `comment.read.internal`, `comment.read.external`; RULE-10, 15, 16, 22, 23 (F05).

---

## 2. Edit, delete and change visibility of a comment

```mermaid
stateDiagram-v2
    [*] --> InternalDraft: create internal
    [*] --> External: create external
    InternalDraft --> External: visibility change with comment.visibility.change
    External --> External: edit within allow_edit_window_minutes
    External --> InternalDraft: change back, audited, needs override after customer saw it
    InternalDraft --> Tombstone: delete when comments.allow_delete
    External --> Tombstone: delete, body replaced for others
    Tombstone --> InternalDraft: restore (comment.restored)
```

**What the user sees:** edited marker, tombstone "comment deleted" for others, a confirm dialog when exposing an internal comment to the customer.

**What the system does:** internal to external sets `exposed_at`, notifies the customer, flips attached files' visibility; external back to internal after `exposed_at` needs `comment.visibility.override` and an audit entry; the sent email is never recalled.

**Touches:** tables `comments`, `attachments`, `audit_log`; events `comment.updated`, `comment.deleted`, `comment.restored`, `comment.visibility_changed`, `attachment.visibility_changed`; permissions `comment.edit`, `comment.delete`, `comment.visibility.change`, `comment.visibility.override`; RULE-12..14 (F05).

---

## 3. Mentions and notification fan-out

```mermaid
sequenceDiagram
    autonumber
    participant UI as Editor
    participant API as Comments service
    participant DB as Postgres
    participant R as Outbox relay
    participant N as Notifier dq-events-notifications
    UI->>API: comment doc with mention nodes by user id
    API->>DB: diff mentions vs previous version
    API->>DB: insert comment, outbox comment.created with added_mention_user_ids
    API-->>UI: 201
    DB-->>R: relay row
    R-->>N: comment.created
    N->>N: filter recipients by read permission under current state
    N->>N: group mention expands up to 200, skip actor, dedupe key per user and type
    N->>DB: insert notifications mention and reply, inbox_counters upsert
    N->>DB: notification_deliveries per channel
```

**What the user sees:** mentioned people get an inbox item and optional email, push or chat DM; a mention of a user who cannot see the issue is stored but silent, and the author sees a "will not be notified" hint.

**What the system does:** only new mentions notify, highest priority type wins per user and event (`mention` beats `reply`), same `(user, issue, type)` in one chain gives one row.

**Touches:** tables `notifications`, `notification_deliveries`, `inbox_counters`, `issue_subscribers`; events `comment.created`, `notification.created`, `subscriber.added` (reason mention); consumer `dq-events-notifications`; RULE-1, 2, 5, 6 (F17), RULE-5 (F05).

---

## 4. Attachment upload: presign, direct upload, scan

```mermaid
sequenceDiagram
    autonumber
    participant UI as Client
    participant API as Files API
    participant S3 as Object storage
    participant SC as Scanner worker
    participant DB as Postgres
    UI->>API: presign with name, size, mime
    API->>API: size, blocked extension, quota checks
    API->>DB: files row status pending
    API-->>UI: presigned PUT url
    UI->>S3: PUT bytes
    UI->>API: complete
    API->>S3: HEAD object, compare size
    API->>S3: sniff first 4 KiB, set mime from magic bytes
    API->>DB: status uploaded, outbox file.upload_completed
    DB-->>SC: file.upload_completed
    SC->>S3: scan
    SC->>DB: status clean or infected, file.scan_completed
    UI->>API: attach to comment or issue
    API-->>UI: attachment.created
```

**What the user sees:** a progress chip, then the attachment; infected or unscanned files show "not available yet" and cannot be sent in customer mail.

**What the system does:** size limit 10 MiB default (workspace cap up to 25 MiB), blocked extensions list, `upload_missing` or `size_mismatch` on bad complete, outbound mail attaches only `clean` files (`file_not_ready` otherwise). Customer visibility follows the parent comment.

**Touches:** tables `files`, `attachments`, `usage_counters` (`storage_bytes`); events `file.upload_completed`, `file.scan_completed`, `attachment.created`, `file.deleted`; jobs scanner hook, `usage.limit_*` thresholds; permissions `attachment.upload`, `attachment.read`, `attachment.read.internal`, `attachment.visibility.set`; RULE-30, 31 (F05).

---

## 5. Translate a comment and translate my reply

```mermaid
flowchart TD
    A["Translate button on comment"] --> B{"Allowed"}
    B -- "comments.allow_translate, translation.use, entitlement" --> C["POST /v1/translate with target_type comment"]
    B -- no --> Z["Button hidden"]
    C --> D{"source equals target language"}
    D -- yes --> E["422 same_language, show already in your language"]
    D -- no --> F["Cache lookup by content hash and glossary version"]
    F -- hit --> H["Return translated doc"]
    F -- miss --> G["Mask protected tokens, apply glossary placeholders, provider chain"]
    G --> I["Validate tokens, retry once"]
    I --> H
    H --> J["Client renders translation, original unchanged"]
    J --> K["Reply preview hash = sha256 of body, language, glossary version"]
    K --> L["Send reply with translate.preview_hash"]
```

**What the user sees:** "Translated from German" under the comment with a show original toggle; before sending a reply in the customer's language, a preview of the translation.

**What the system does:** the original is never modified (F24 RULE-1); on send the server compares the hash and re-translates if stale, so unseen text is never sent; quota and caps may return the untranslated text with a notice.

**Touches:** tables `translation_cache`, `comments.source_lang`, `glossaries`; events `translation.completed`, `translation.failed`, `usage.limit_warning|reached`; permissions `translation.use`, `translation.reply_preview`; RULE-21 (F05), RULE-1..15 (F24), RULE-12 (F16).
