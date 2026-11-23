# Cloud portability: ports, adapters, deployment shapes (AWS, GCP, OCI, VM, on-prem)

Status: proposal for owner review (Nov 20 2026). Decision record: `adr/014-cloud-portability-ports-and-adapters.md`. Diagrams: `diagrams/A12-portability.md`. New work units: `features/F27-infra-deploy-observability.md` section 16 (I47-I69) and section 20 (portability profiles).

Owner question: **can Draqen deploy on AWS Lambda, EC2/VM, GCP (Cloud Run / Functions) and Oracle Cloud (OCI Always Free), or any other cloud, by choosing adapters instead of rewriting?**

## 0. Answer in brief

| Target | Ready by the current docs? | After this plan (adapters + units I47-I69) |
|---|---|---|
| AWS Lambda (CDK) | **Yes**, it is the primary design | unchanged; AWS code is moved behind `adapters/aws` |
| AWS EC2 / Fargate | Partly: container image, compose, Helm exist; Fargate is only used for collab | Yes: single-VM profile and `computeProfile: fargate` (I60, I69) |
| GCP Cloud Run | Partly: ADR-005 and ci-cd 15 promise it, F27 has only stub modules (I29), queue/scheduler/keys have no GCP adapter | Yes for the container shape on Postgres queue (I48, I52, I54, I61); Pub/Sub queue later (I55) |
| GCP Cloud Functions gen2 | No (not planned) | Not needed: Cloud Run functions are containers. Deferred; same image |
| OCI (Always Free VM, Container Instances, OKE) | **No.** Oracle is not in the docs. But the design anchors (Go binary, Postgres, S3 API, SMTP, env config) make it a **VM-profile** deployment, not a rewrite | Yes for VM profile (I60, I62, I63) with optional OCI Vault (I56); OCI Queue deferred (I57) |
| Any other cloud / Hetzner / bare metal | Compose and Helm exist | Yes via the same VM/compose/k8s shapes |

The honest summary: the *application* is already provider-neutral in its core (Go, Postgres, outbox, `Queue`/`Searcher`/`EmailSender`/`Translator`/`billing.Provider` interfaces, change-log sync, `job_schedules` due table). What is **not** yet portable is the *platform edge*: Lambda/API Gateway handlers, SQS, EventBridge, SES inbound, S3 presign + Object Lock, KMS/SSM, CloudWatch EMF, CloudFront, RDS IAM auth. Section 2 lists each coupling and its fix.

## 1. Sources and fetch log (Nov 20 2026)

Provider facts below are marked **VERIFIED** (fetched from the page named, Nov 2026) or **UNVERIFIED** (memory or inference; verify before committing money). Free tiers change; every number must be re-read before a customer is told it is free.

| Source | Result |
|---|---|
| https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm | fetched Nov 20 2026: VERIFIED OCI facts (section 10) |
| https://www.oracle.com/cloud/free/ | **HTTP 403** (not fetched). Nothing is taken from the marketing page; the docs page above is the source |
| https://docs.oracle.com/en-us/iaas/Content/Object/Tasks/s3compatibleapi.htm | fetched: S3 compatibility API facts |
| https://docs.oracle.com/en-us/iaas/Content/postgresql/extensions.htm | fetched: extensions of OCI Database with PostgreSQL (pgvector 0.8.0 etc.) |
| https://cloud.google.com/free | fetched: Cloud Run, Cloud Run functions, Pub/Sub, Storage, e2-micro, Secret Manager free lines |
| https://docs.cloud.google.com/sql/docs/postgres/extensions | fetched: Cloud SQL extensions (pgvector, pg_trgm, unaccent, pg_cron, pg_partman) |
| https://aws.amazon.com/free/ | fetched: the page lists credits and categories only; **Lambda, SQS, S3, RDS allowances are not on it (UNVERIFIED)** |
| https://www.hetzner.com/cloud/ | fetched: entry prices (EUR 5.49 and 5.99 per month excl. VAT, "Currently not available" shown beside the cost-optimised line) |
| Azure, Fly.io, Neon, Aiven, Supabase, AlloyDB, RDS/Aurora pgvector pages | **not fetched: UNVERIFIED** |

## 2. Audit: AWS coupling in the planned design

Risk: **H** = code or schema changes if removed, **M** = adapter needed, **L** = already abstracted or cosmetic.

| # | AWS service / API | Where it appears (doc / unit) | Risk | Portable replacement (port) |
|---|---|---|---|---|
| 1 | Lambda handler + event shapes (`events.APIGatewayV2HTTPRequest`, `SQSEvent`, EventBridge payload, batch item failures) | F00 8.1/8.11, F00-U15, U24, F27 I12 | M | `Entrypoint` (`cmd/server`, `cmd/worker` roles); `adapters/aws` keeps the conversion; today files are flat under `adapters/` (Request R1) |
| 2 | API Gateway HTTP API + Lambda authorizer, custom domain, `X-Origin-Verify` | F27 6.6, I13, F01-U07, A02 | M | the same router with `mw_auth` runs in `cmd/server`; authorizer is an optimisation on AWS only; origin verify becomes `edge.verify_header` (R13) |
| 3 | API Gateway WebSocket (push and collab), `ManageConnections`, `PostToConnection` | F17-U32, F12-U12, F27 I15/I35/6.7/6.11 | M | `pushfan` and collab `Transport`: in-process hub (SSE) on container/VM, API GW WS on AWS Lambda, `off` anywhere |
| 4 | Function URL response streaming (SSE `stream` Lambda) | F17-U12, F27 6.7 | L | in-process SSE of `cmd/server`; `stream` is an AWS-only transport |
| 5 | SQS (queues + DLQ + event source mapping, FIFO for audit SIEM) | F00 `queue.NewSQS`, U15, F27 6.4/I08/I14, F16 `email-in` | M | `Queue` port, Postgres `SKIP LOCKED` adapter exists (ADR-004), default off-AWS |
| 6 | SNS (alarm topic, SES feedback, SES inbound notification, signature verification) | F27 6.8/10, F16 RULE-57, F16-U13 | M | alarms via `alerts` sink (webhook/email); bounce webhooks per provider; SES-only SNS verifier lives in `adapters/aws` |
| 7 | EventBridge Scheduler (8 schedules -> alias `live`) | F27 6.4, I08, I14, F00-U16 | L | already reduced to **one tick source** + DB `job_schedules` (I36). Any cron can call `scheduler.Handle` |
| 8 | S3: presigned **POST** policies, exports with expiry lifecycle, `mail/raw/`, site bucket, SSE-KMS | F27 6.3/I07, F00 `files.Presigner`, F05-U05, F21, F16 | M | `ObjectStore` port, S3-compatible adapter (AWS, MinIO, R2, GCS interop, OCI compat) |
| 9 | S3 **Object Lock COMPLIANCE** + conditional `IfNoneMatch` PUT for audit anchors | F22 RULE-6/7, F27 6.3 | **H** | `ObjectStore` capabilities `object_lock`, `conditional_put`; degrade to witness mode where missing (section 3.3) |
| 10 | SES outbound (identities, DKIM, config set, `ses:CreateEmailIdentity` at runtime) | F16, F27 6.8/I16 | M | `EmailSender` (already: ses, smtp, sendgrid, mailgun). SMTP is the universal adapter |
| 11 | SES inbound (receipt rule -> S3 -> SNS/Lambda) | F16-U13, F27 6.8 | **H** | `InboundSource`: IMAP poller (exists), optional SMTP listener (I66), webhook later. SES stays an AWS-only source |
| 12 | KMS (KEK envelope, `alias/dq-<stage>-app`, multi-Region replica keys) | F00 `secrets.Seal/Open`, F27 I03, `DRAQEN_KMS_KEK_ID`, 6.10 | M | `Keybox` port: aws-kms, gcp-kms, oci-vault, vault-transit, localfile |
| 13 | SSM Parameter Store + Secrets Manager (DSNs, origin verify, rotation) | F00 8.12, F27 3.2/10.5, I06 | M | `SecretStore` port with `ssm://`, `gcpsm://`, `ocivault://`, `file://`, `env://` refs |
| 14 | CloudFront (OAC, behaviours, response headers), WAF | F27 6.6/I17, A02 | M | `edge` is deployment-only: Caddy (VM/compose), Cloud CDN / Cloud Armor, ingress. UI bundle is static files, served by `cmd/server` when no CDN |
| 15 | RDS PostgreSQL, **IAM DB auth** (`DB_AUTH=iam`), RDS CA bundle, RDS Proxy, Aurora Global reserved | ADR-011 5, F00-U05, F27 3.2/I05/I06/10.3 | M | plain Postgres DSN (`DB_AUTH=dsn`) as the default; IAM auth is an `aws` mode; pooler is any PgBouncer/Neon/Cloud SQL connector |
| 16 | CloudWatch Logs/Metrics (EMF lines), alarms, dashboards, budgets, Logs Insights | F00 `obs`, F27 12.x/I20/I10 | M | `obs.MetricSink`: `emf` (Lambda), `otlp`, `prometheus`; alarms as rules per backend (units I53, I20) |
| 17 | X-Ray / ADOT layer | F27 12.6, F00 `obs.Span` | L | OpenTelemetry API already; exporter chosen by config |
| 18 | Bedrock (Converse) for AI and translation | F24-08, F27 `AI_PROVIDER`, F07 semantic hook | L | `AIProvider` port + `Translator` (exists); OpenAI-compatible adapter |
| 19 | AWS Translate, GuardDuty malware scan | F24, F27 `fileScan` | L | optional providers; ClamAV already listed |
| 20 | IAM roles, permission boundary, per-function least privilege, OIDC deploy role | F27 10.2/I03/I09 | L | AWS-only IaC; other targets use workload identity / instance principals / static env secrets |
| 21 | CodeDeploy canary with Lambda aliases | F27 9.4/I18, ADR-011 7 | L | AWS-only; containers use revision traffic split or rolling |
| 22 | VPC, NAT instance, VPC endpoints, security groups | F27 10.1/I04 | L | IaC per target |
| 23 | Lambda container image with Chromium (reports renderer) | F23-U18, F27 I32 | L | same image runs as a container job anywhere (default off) |
| 24 | AWS Budgets, SNS->Chatbot, Route 53 failover, S3 cross-region replication | F27 11, I20, I33, I34 | L | AWS DR only; other targets: backups to object store + manual runbook |
| 25 | Cognito | none (only mentioned as a Floci capability in ADR-011 6) | none | identity is Firebase JWKS, OIDC, SAML, local (F01) |
| 26 | Floci as the only local emulator | ADR-011 6, F27 8.3a/I22, ci-cd 17 | L | `dq dev` already uses compose (Postgres+MinIO+Mailpit) |
| 27 | DynamoDB | only an *optional* `ConnStore` adapter idea (F12, D-plan-2) | none | stays optional |

Summary: **27 touch points: 2 rated H (rows 9 Object Lock anchors and 11 SES inbound), 12 M, 11 L, 2 none** (Cognito, DynamoDB are not required). Nothing in the *database schema* is AWS-specific. The schema works on any PostgreSQL 16+ with the extensions in section 4.

## 3. Ports

### 3.1 Rules for every port
1. A port is a small Go interface in `internal/platform/ports/<name>` (or the owner package when it already exists: `queue`, `scheduler`, `billing.Provider`, `email.EmailSender`, `translation.Translator`, `search.Searcher`).
2. Every adapter returns `Caps() ports.Caps` (a set of booleans and limits). Callers branch on **capabilities**, never on provider names.
3. Provider SDK imports are allowed only in `internal/platform/adapters/<provider>/` (and the existing `providers/<name>/` folders of F16/F20/F24/F25); enforced by lint `providerimports` (I59, section 7.4).
4. The **database is the source of truth** for anything that needs correctness (outbox, `jobs`, `job_schedules`, `change_log`). A broker or scheduler is only a way to wake the consumer sooner. This is what makes "any queue, any cron" safe.
5. Selection is by `draqen.yaml` (section 6.3), validated at startup against a capability matrix (3.12). A missing capability is either a start-up error (hard requirement), a startup warning plus a documented degradation (soft), or a UI flag.
6. Each port ships a **fake** (for unit tests) and joins the **conformance suite** (section 7).

### 3.2 Common types
```go
package ports

type Cap string                       // e.g. "presign_post", "object_lock", "ordering"
type Caps struct {
    Flags  map[Cap]bool
    Limits map[Cap]int64              // e.g. "max_payload_bytes", "max_delay_s", "max_batch"
}
type Adapter interface {
    Provider() string                 // "aws", "gcp", "oci", "minio", "localfs", "postgres", "smtp", ...
    Caps() Caps
    Probe(ctx context.Context) error  // used by /v1/ready and `dq doctor`; never blocks > 2 s
}
```

### 3.3 ObjectStore (files, exports, mail raw, audit anchors, site)
```go
package objectstore

type Bucket string // logical: "files", "exports", "mail", "audit", "site"

type Store interface {
    ports.Adapter
    Put(ctx context.Context, b Bucket, key string, r io.Reader, o PutOpts) (Info, error) // o.IfNoneMatch, o.RetainUntil, o.ContentType, o.SSE
    Get(ctx context.Context, b Bucket, key string, o GetOpts) (io.ReadCloser, Info, error) // o.VersionID, o.Range
    Head(ctx context.Context, b Bucket, key string) (Info, error)
    Delete(ctx context.Context, b Bucket, key string) error
    List(ctx context.Context, b Bucket, prefix string, after string, limit int) ([]Info, string, error)
    PresignGet(ctx context.Context, b Bucket, key string, ttl time.Duration, o GetOpts) (string, error)
    PresignUpload(ctx context.Context, b Bucket, key string, ttl time.Duration, c Constraints) (Upload, error)
}
type Constraints struct{ MaxBytes int64; ContentType string; SHA256 string }
type Upload struct { // what the browser must do
    Method string            // "POST" (policy), "PUT" (signed URL) or "PUT-PROXY" (Draqen endpoint)
    URL    string
    Fields map[string]string // POST policy fields
    Headers map[string]string
    VerifyAfter bool         // true when the store cannot enforce MaxBytes/type: files.Complete must HEAD and re-check
}
```
Capabilities: `presign_post`, `presign_put`, `conditional_put`, `object_lock`, `versioning`, `lifecycle_expiry`, `multipart`, `server_side_encryption`, `event_notifications`, `range_get`.

Adapters: `s3compat` (AWS S3, MinIO, Cloudflare R2, GCS interoperability endpoint, OCI S3 compatibility API, Backblaze, Wasabi; one code path with `path_style`, `endpoint`, `region`, quirks table), `localfs` (single VM; URLs signed by Draqen with HMAC, served by `cmd/server`), later native `gcs`/`azureblob` only if a customer needs them.

Facts: OCI Object Storage supports an S3 compatibility API with a Customer Secret Key pair, path style `https://<namespace>.compat.objectstorage.<region>.oci.customer-oci.com/<bucket>/<object>` and virtual-hosted `https://<bucket>.vhcompat.objectstorage.<region>.oci.customer-oci.com`, SigV4 only (SigV2 not supported), `aws-chunked` uploads supported **(VERIFIED, OCI docs Nov 2026)**. Whether OCI supports presigned **POST** policies, object lock, or conditional PUT through that API is **UNVERIFIED**: the adapter therefore defaults `presign_post=false` on non-AWS endpoints and uses PUT + `VerifyAfter`.

**Degradation rules**
| Missing capability | Behaviour |
|---|---|
| `presign_post` | browser uploads with a signed PUT (size cannot be capped by policy); `files.Complete` does HEAD, re-checks size/type/sha256, deletes the object on mismatch (F05-U05 rule: files are `pending` until clean anyway) |
| `presign_put` and `presign_post` (localfs) | `PUT-PROXY`: browser PUTs to `POST /v1/files/upload/{token}` on Draqen (body cap from `limits.*`), streamed to the store; not usable on Lambda (6 MB payload cap, UNVERIFIED) |
| `object_lock` | audit anchors use `audit.anchor_mode=witness`: hash chain stays in Postgres; anchor objects are written to the bucket **and** to a second sink (webhook/SIEM s3 sink of F22 A.5, or a daily signed manifest emailed to admins). Instance health shows `audit_anchor: degraded`; the "tamper-evident, WORM" claim is shown only when `object_lock=true` (F22 UI copy flag) |
| `conditional_put` | anchor uniqueness enforced by DB unique key `(workspace, hour)` + HEAD-before-PUT inside an advisory lock |
| `lifecycle_expiry` | `exports` expiry done by the existing purge job (`jobs-maintenance`) instead of the bucket rule |
| `event_notifications` | never required: the app never depends on bucket events (SES inbound is the only AWS consumer and is an optional source) |

### 3.4 Queue (exists in F00; extended, not replaced)
`queue.Queue{Publish, Subscribe}` and `Delivery` stay. Add `Caps()` and a push entrypoint:
```go
type Caps struct { Ordering, Dedupe, VisibilityExtend, DLQ, PushDelivery bool; MaxPayload int; MaxDelay time.Duration; MaxBatch int }
// PushDelivery brokers (SQS ESM, Pub/Sub push, OCI Queue consumer) call Dispatcher instead of Subscribe:
type Dispatcher interface { Handle(ctx context.Context, queue string, raw []Delivery) (failed []string, err error) }
```
| Adapter | Where | Notes |
|---|---|---|
| `postgres` (default) | everywhere, **required**, always compiled in | `jobs` table, `SKIP LOCKED`; transactional; needs a long-lived consumer (`worker` role or in-process) |
| `sqs` | AWS Lambda profile | existing |
| `pubsub` | GCP Cloud Run scale-to-zero | outbox relay publishes; Pub/Sub **push** subscription POSTs to `/internal/queue/push` with an OIDC token; deferred (I55) |
| `ociqueue` | OCI | **UNVERIFIED**: OCI Queue exists as a service but is not in the Always Free list fetched Nov 2026; adapter is optional and deferred (I57); VM profile uses `postgres` |
| `nats` | optional, on-prem/k8s | not planned; the interface allows it |
Degradation: without `ordering`, per-workspace ordering stays guaranteed because consumers re-read the outbox in `(workspace_id, sync_id, seq)` order (F00 8.9) and group serialisation uses the advisory lock; without `DLQ` the Postgres `jobs` table carries `dead` state; without `VisibilityExtend` long jobs run only on `postgres`/`sqs` (`worker-jobs` queues are pinned to those two).

### 3.5 Scheduler (tick source)
Source of truth: `job_schedules` + `tick-jobs` (F27 I36). A **tick source** only has to call `scheduler.Handle(ctx, name, due)` at least once a minute.
```go
package scheduler
type Source interface { // started by cmd/draqen when configured
    Name() string                                     // inproc | http | eventbridge | systemd
    Run(ctx context.Context, h func(ctx context.Context, tick string, due time.Time) error) error
}
```
| Source | Provider | Auth | Sub-minute |
|---|---|---|---|
| `inproc` (leader-elected ticker, exists in F00-U16) | container, VM, k8s | advisory lock | yes (SLA ticks at 1 s granularity not needed; 1 m default) |
| `http` (`POST /internal/tick`, HMAC or OIDC) | Cloud Scheduler -> Cloud Run, OCI Resource Scheduler/Functions (**UNVERIFIED**), GitHub Actions cron, any `curl` in cron | HMAC secret or OIDC JWT of the caller | no (1 m minimum) |
| `eventbridge` | AWS | IAM | no |
| `systemd` timer | single VM, running `draqen tick` | local | yes |
Degradation: with **no** source configured `dq doctor` fails and `/v1/ready` reports `ticks: stale` after 3 minutes; SLA timers, digests and retention stop but the API works. Ticks must stay idempotent (events.md 1.5) because two sources may overlap during a migration.

### 3.6 Email out and in
Outbound = `email.EmailSender` of F16 (ses, smtp, sendgrid, mailgun). Add capability flags: `bounce_webhook`, `domain_identity_api` (SES only), `bulk_api`. SMTP (587/465 with STARTTLS) is the universal adapter and works with OCI Email Delivery (3 000 emails/month free, **VERIFIED**; note outbound TCP 25 from OCI tenancies is blocked by default, use 587), Gmail relay, Postfix, Mailpit in dev. Without `bounce_webhook` (plain SMTP) bounces are learned from DSN messages arriving at the `bounces@` mailbox through the inbound path, or from synchronous 5xx replies; complaint feedback loops are not available (documented limitation).
Inbound = `email.InboundSource`: `ses` (AWS only), `imap` (exists, F16-U13), `smtp-listener` (optional, I66, needs MX + port 25 reachable), `webhook` (SendGrid/Mailgun, not at launch per F16). Degradation: without any inbound source the support desk is outbound-only; the UI hides "create support address" (`email.inbound_available=false`).

### 3.7 Keybox and SecretStore
```go
package keybox
type Box interface {
    ports.Adapter
    GenerateDEK(ctx context.Context, kekID string, aad []byte) (plain, wrapped []byte, err error) // aad binds the DEK to its context; nil equals empty (no context)
    Unwrap(ctx context.Context, kekID string, wrapped []byte, aad []byte) ([]byte, error)
    Rewrap(ctx context.Context, from, to string, wrapped []byte, aad []byte) ([]byte, error)
}
package secretstore
type Store interface { ports.Adapter; Get(ctx context.Context, ref string) ([]byte, error) } // ref schemes: env://, file://, ssm://, gcpsm://, ocivault://, vault://
```
`secrets.Seal/Open` of F00 stay as the public API and call `keybox`. The `aad` is the canonical encoding of the F00-U48 context `{workspace_id, purpose, v}` (written by `tenantkms`); adapters map it to the KMS `EncryptionContext` or the Vault Transit `context`, so another company's context fails to unwrap (multi-company-deployment.md section 2 layer 6). The port has no method to wrap caller-supplied bytes (F17 and F30 use `tenantkms` `Seal`/`Open`; a `Box.Wrap` method would be a later owner decision). Adapters: `aws-kms`, `gcp-kms`, `oci-vault` (software-protected master keys are free, 20 HSM key versions and 150 secrets free, **VERIFIED**), `vault-transit`, `localfile` (32-byte master key from a root-only file or `DRAQEN_MASTER_KEY`, AES-256-GCM, rotation by rewrap). Capabilities: `hsm`, `audit_trail`, `rotation`, `multi_region`. Degradation: `localfile` marks `keys.custody=local` in instance health; the runbook demands the key file be backed up **separately** from the database backup (otherwise backups are unreadable); no `multi_region` means DR restore needs the same key file in the DR site.

### 3.8 Realtime push and collab transport
Existing: F17 `realtime.Transport`/`Tailer`, F12 `Transport`/`ConnStore`. Port name `pushfan.Hub`: `Publish(ctx, channel string, ev Event)`, `Subscribe` (in-process only), caps `push`, `max_conns`, `bidirectional` (collab).
| Transport | Where | Cost behaviour |
|---|---|---|
| `inproc-sse` (+ Postgres `LISTEN/NOTIFY` wake) | server process on VM, compose, k8s, Fargate, OCI Container Instances | zero extra services; one TCP connection per user |
| `inproc-ws` | same, for collab | same |
| `aws-apigw-ws`, `aws-function-url-sse` | AWS Lambda profile | per F27 6.7a |
| `off` | any | everything polled (default) |
Cloud Run supports streaming responses and WebSockets with request timeouts configurable up to 60 minutes **(UNVERIFIED, not fetched)**; instances with open streams are billed while connected, so on Cloud Run keep `features.push=off` or pin `min-instances=1`. Degradation is the existing hybrid rule: effective mode computed server-side, polls otherwise; collab off means single-editor lock mode (F12).

### 3.9 Search
`search.Searcher` (F07) is Postgres FTS (tsvector + pg_trgm + unaccent). No cloud coupling. OpenSearch is a later implementation of the same port. Nothing to do except keep the extension checklist (section 4.3).

### 3.10 AIProvider (embeddings and LLM)
```go
package aiprov
type Provider interface {
    ports.Adapter
    Complete(ctx context.Context, r CompleteReq) (CompleteResp, error)   // JSON mode, max tokens
    Embed(ctx context.Context, model string, inputs []string) ([][]float32, error)
}
```
Adapters: `bedrock`, `openai-compatible` (OpenAI, Azure OpenAI, vLLM, Ollama, LiteLLM, and any gateway that speaks that API; OCI Generative AI and Vertex have native APIs, **UNVERIFIED** whether OpenAI-compatible endpoints exist for them), `vertex`, `ocigenai`. Embedding dimension and model id are stored per index; changing provider means a re-embed job. `none` hides AI features through entitlement `ai`. F24 `Translator` already has Google, AWS Translate, DeepL, LibreTranslate and Bedrock adapters, so translation is portable today.

### 3.11 Observability sinks, identity, billing
- **Logs**: JSON to stdout always (F00 `obs`). Collection is the platform's job (CloudWatch on Lambda, Cloud Logging on Cloud Run, OCI Logging agent or `journald` + Loki on VM).
- **Metrics**: `obs.MetricSink` with `emf`, `otlp`, `prometheus` (`GET /metrics` on `127.0.0.1:9100`), `none`. Names and dimensions are the same (F27 12.3).
- **Traces**: OpenTelemetry SDK + OTLP exporter; X-Ray via ADOT is an AWS packaging of the same signal.
- **Alerts**: F27 12.4 alarm definitions stay the catalogue; CDK renders CloudWatch alarms, `deploy/vm` renders Prometheus rules (I53) and a systemd `OnFailure` mail.
- **Identity federation**: Firebase/OIDC/SAML/local are provider-neutral. Cloud workload identity (IAM DB auth, instance principals) is optional (`DB_AUTH=iam` on AWS only).
- **Billing**: `billing.Provider` (Stripe, manual) and licence files are provider-neutral; licensed on-prem instances use the signed licence (F25-U11).

### 3.12 Compatibility matrix (checked at startup by `runtimecfg.Validate`)
| Profile | queue | scheduler | objects | keys | push | collab | inbound mail |
|---|---|---|---|---|---|---|---|
| `lambda` (AWS) | sqs, postgres | eventbridge | s3compat(aws) | aws-kms | ws, sse, off | apigw, container, off | ses, imap |
| `fargate` (AWS) | postgres, sqs | inproc, eventbridge | s3compat(aws) | aws-kms | inproc-sse, off | inproc-ws, off | ses, imap |
| `container` (Cloud Run, OCI CI, ACA) | postgres, pubsub | inproc, http | s3compat, localfs(no) | gcp-kms, oci-vault, vault, localfile | inproc-sse, off | inproc-ws, off | imap, smtp-listener(no on Cloud Run) |
| `vm` | postgres | inproc, systemd, http | s3compat, localfs | localfile, vault, oci-vault, gcp-kms, aws-kms | inproc-sse, off | inproc-ws, off | imap, smtp-listener |
| `k8s`, `compose` | postgres | inproc (leader-elected) | s3compat (MinIO), localfs (compose single) | localfile, vault, cloud kms | inproc-sse, off | inproc-ws, off | imap, smtp-listener |
Violations: **error** (e.g. `profile: lambda` with `scheduler.source: inproc`, `push: ws` outside AWS, `localfs` with more than one replica), **warn** (e.g. `keys.provider: localfile` in `stage: prod`, `object_lock` missing).

## 4. Database: Postgres is the anchor

Rule (ADR-001 stands): **PostgreSQL 16+ only**. Not Oracle Database or Autonomous Database even though OCI gives two free Autonomous instances (1 OCPU, 20 GB each, 20 sessions, **VERIFIED**). Reasons:
1. **Row-level security** with forced RLS and four DB roles is the tenant-isolation layer (F00 U29, ADR-008). Oracle has VPD, a different mechanism; the whole visibility composer and `ctxguc` (transaction-local GUCs) would be rewritten.
2. **JSONB** operators, GIN indexes and generated columns are used in settings, config, custom fields and sync payloads.
3. **pgvector** for semantic search, **tsvector + pg_trgm + unaccent** for search and duplicate hints, `citext` (32 mentions in the data model), `btree_gist`, `btree_gin`.
4. `SELECT ... FOR UPDATE SKIP LOCKED`, advisory locks, `LISTEN/NOTIFY`, `UNLOGGED` tables are the queue, leader election, push wake-up and presence.
5. sqlc, goose, pgx are Postgres-specific; ~300-340 tables of migrations are written in Postgres SQL.
Managed Postgres is a **hosting choice**, not an adapter.

### 4.1 Where Postgres runs
| Provider | Option | Notes |
|---|---|---|
| AWS | RDS PostgreSQL (primary), Aurora (reserved) | per F27 |
| GCP | Cloud SQL for PostgreSQL, AlloyDB | Cloud SQL has no permanent free tier: only a 30-day trial instance (**VERIFIED**) |
| OCI | OCI Database with PostgreSQL (paid; **not** in the Always Free list, VERIFIED absent) or **Postgres on the Always Free VM** | the free path is self-hosted |
| Any | Neon, Aiven, Supabase, self-hosted (CloudNativePG on k8s, compose, apt on VM) | Neon branching is already used for dev/staging |

### 4.2 Connection and pooling modes
`DB_MODE`: `rds`, `rds-proxy`, `neon` (ADR-011) plus the new generic `pg` (any DSN; pooler optional). `DB_AUTH=dsn` becomes the default; `iam` only with `rds`/`rds-proxy`. TLS: `DB_SSLMODE=verify-full` with `DB_CA_FILE` (RDS bundle is just one possible file). Migrations always use a direct (non-pooled) DSN.

### 4.3 Extension and feature checklist per provider (run by `dq doctor --db` and the `migrate bootstrap` action)
Required: `citext`, `pg_trgm`, `unaccent`, `btree_gist`, `btree_gin`, `pgcrypto`. Optional: `vector` (semantic search, flag `search.semantic`), `pg_stat_statements` (observability). Not required: `pg_cron`, `pg_partman` (Draqen has its own ticks and `partition` package).

| Check | RDS / Aurora PG | Cloud SQL PG | AlloyDB | OCI Database with PostgreSQL | Neon | Self-hosted VM / compose |
|---|---|---|---|---|---|---|
| PG 16 available | yes (UNVERIFIED) | yes (versions up to 18 listed, VERIFIED) | UNVERIFIED | yes (14-17 listed, VERIFIED) | UNVERIFIED | yes |
| citext, btree_gin/gist, pg_trgm, unaccent, pgcrypto | UNVERIFIED (believed yes) | yes, VERIFIED | UNVERIFIED | yes; default-on for citext, btree_gin, btree_gist, pg_trgm, pgcrypto, unaccent, VERIFIED | UNVERIFIED | yes (contrib) |
| **pgvector** | UNVERIFIED (believed yes) | **yes, 0.8.5 on PG13+, VERIFIED** | UNVERIFIED | **yes, 0.8.0, VERIFIED; "Available by default: No"** so it needs a custom configuration | UNVERIFIED | yes (`pgvector` package or image `pgvector/pgvector`) |
| RLS, forced RLS, `SET LOCAL` GUCs | yes | yes | UNVERIFIED | yes (standard PG) | yes | yes |
| `LISTEN/NOTIFY`, advisory locks through the pooler | transaction pooler breaks session features: use direct connection for LISTEN | same | same | same | same (pooler vs direct) | yes |
| pg_cron / pg_partman | UNVERIFIED | pg_cron yes, pg_partman without bgw, VERIFIED | UNVERIFIED | both available, need config, VERIFIED | n/a | optional |
| Superuser for `CREATE ROLE`/extensions | rds_superuser | cloudsqlsuperuser | UNVERIFIED | admin user via configuration | owner role | yes |
A semantic-search deployment on a provider without pgvector sets `search.semantic=off`; nothing else depends on it.

## 5. Deployment shapes

### 5.1 The shapes
| # | Shape | Entrypoints | Where it runs | Status |
|---|---|---|---|---|
| S1 | **AWS Lambda** | `cmd/lambda` (`api`), `worker-*`, `scheduler`, `email-in`, `stream`, `collab` | AWS (CDK) | primary, as designed |
| S2 | **Container service** | `cmd/draqen --roles=api,events,jobs,tick` (or split `server` + `worker`) | Cloud Run, AWS Fargate (+ALB), OCI Container Instances, Azure Container Apps, Fly.io | launch |
| S3 | **Single VM** | one Go binary + Postgres + Caddy + local/S3 store, systemd | EC2, GCE, OCI Always Free Ampere A1, Hetzner, any VPS | launch; cheapest/free |
| S4 | **Kubernetes / Helm** | `server`, `worker`, Job `migrate` | EKS, GKE, OKE, k3s | exists (I28) |
| S5 | **docker compose on-prem** | `api`, `worker`, `postgres`, `minio`, `caddy` | customer servers | exists (I21) |
| S6 | GCP Cloud Functions gen2 | same image as S2 (Cloud Run functions run on Cloud Run) | GCP | **deferred**, no separate build |
| S7 | Azure native (Functions/AKS) | S2/S4 apply as is | Azure | **deferred**; Container Apps counts as S2 |

### 5.2 Decision table
| Question | Pick |
|---|---|
| Already on AWS, wants scale-to-zero and our reference deployment | S1 |
| Company on GCP, wants managed, low ops | S2 on Cloud Run + Cloud SQL (or Neon) + GCS (HMAC S3 interop) + Secret Manager |
| Company on AWS, does not want Lambda | S2 on Fargate (I69) or S3 on EC2 |
| Oracle shop, or $0 budget, or hobby/small team | S3 on OCI Always Free A1 (section 10) |
| Needs HA, zero-downtime, 500+ users | S4 or S1; S3 is single node |
| Air-gapped / regulated on-prem | S5 (offline bundle) or S4 |
| Wants realtime push and collab, small cost | S3/S4/S5 (in-process hub); on S1 per cost model F27 6.7a |

### 5.3 What each shape supports and where it degrades
| Feature | S1 Lambda | S2 container | S3 single VM | S4 k8s | S5 compose |
|---|---|---|---|---|---|
| HTTP API | API GW + Lambda | LB + service | Caddy + binary | ingress | Caddy |
| Queue | SQS (or pg) | Postgres (Pub/Sub later) | Postgres | Postgres | Postgres |
| Schedules | EventBridge, 1 min | inproc leader, or Cloud Scheduler `http` | inproc/systemd | inproc leader | inproc |
| Files and exports | S3 presigned POST | S3-compat, PUT+verify | localfs or S3-compat | MinIO / cloud | MinIO |
| Audit WORM (Object Lock) | **yes** | only if store has it | **degraded** (witness) unless MinIO lock mode / AWS S3 | MinIO lock | MinIO lock |
| Email out | SES/SMTP | SMTP/SES/... | SMTP (OCI Email Delivery, etc.) | SMTP | SMTP |
| Email in | SES, IMAP | IMAP | IMAP, SMTP listener (I66) | IMAP | IMAP, SMTP listener |
| Realtime push | WS/SSE (cost) | SSE (Cloud Run: billed while connected) | SSE in process | SSE | SSE |
| Collab editing | apigw or container | inproc-ws | inproc-ws (CPU shared with Postgres) | inproc-ws | inproc-ws |
| Keys | KMS | cloud KMS or file | file / Vault / OCI Vault | Vault/cloud KMS | file / Vault |
| Metrics | EMF/CloudWatch | OTLP | Prometheus text file or OTLP | Prometheus | Prometheus |
| HA / DR | Multi-AZ, manual/auto region failover (F27 11) | cloud-managed DB HA | **none**: single node; restore from backups | yes (replicas, CNPG) | customer's |
| Canary | Lambda alias | revision traffic split | blue/green by binary swap (~seconds downtime) | rolling | restart |
| Cost (200 users, UNVERIFIED) | F27 15 (~USD 100-150 prod) | USD 30-90 | USD 0-25 | USD 100+ | hardware |
| Ops burden | low-medium (IaC) | low | **you own OS patching, backups, upgrades** | medium-high | customer |

### 5.4 Single VM profile (S3): contents and limits
- **Contents**: `draqen` (one binary with `--roles=api,events,jobs,tick`), PostgreSQL 16 (apt or container, with pgvector if semantic search is on), Caddy (automatic TLS, serves the UI bundle), object store = `localfs` under `/var/lib/draqen/objects` or an S3-compatible endpoint, `systemd` units (`draqen.service`, `draqen-backup.timer`, optional `draqen-tick.timer`), `draqen.yaml` + secrets in `/etc/draqen` (0600).
- **Sizing floor** (estimate, UNVERIFIED, needs spike S9): 2 vCPU / 4 GB for <= 50 active users; 2 OCPU / 12 GB Ampere A1 comfortably carries Postgres + Draqen for ~100-200 users at our load (500 issues/week, 50 concurrent).
- **Backups**: nightly `pg_dump` is not enough for RPO 5 min; use WAL archiving (`wal-g` or `pgbackrest`) to the object store plus a nightly base backup; objects dir rsynced or already in S3-compat; key file backed up separately. Restore drill monthly by the same `dq restore-test` idea (F27 11.7).
- **Upgrade procedure**: `draqen upgrade --check` (migration plan), `pg` backup point, replace binary, `draqen migrate up` (expand only), restart (a few seconds of downtime), `draqen smoke`. Contract migrations as in F27 9.3. Rollback = previous binary (schema is expand/contract compatible).
- **Limits**: no HA (VM or disk loss means restore, RTO = restore time, RPO = WAL interval), vertical scale only, one AZ, patching and disk growth are yours, collab and push share CPU with Postgres, Always Free VMs can be reclaimed when idle (section 10), SES-style inbound needs an open port 25 and a stable MX.

## 6. Infrastructure-as-code strategy

### 6.1 Rule
AWS stays **CDK (TypeScript)**. Everything else is **OpenTofu** (open Terraform fork, ADR-005) plus cloud-init for VMs. We do **not** rewrite AWS in OpenTofu and do not port CDK to other clouds.

### 6.2 Shared `deploy/` layout
```
deploy/
  cdk/                 AWS (F27 6.2, I01-I20, + I64 runtime-config bridge, I69 Fargate option)
  compose/             docker compose: dev, prod single host, floci (I21, I22)
  helm/                Kubernetes chart (I28)
  gcp/                 OpenTofu: Cloud Run, Cloud SQL, GCS, Secret Manager (I29 stubs, I61 envs)
  oci/                 OpenTofu: Always Free VM, VCN, Object Storage, Vault, Container Instances (I62)
  vm/                  single-VM profile: systemd units, Caddyfile, install/backup/upgrade scripts (I60)
    tofu/              cloud-init module + examples for EC2, GCE, OCI, Hetzner (I63)
  examples/            draqen.yaml per profile (I48)
  ci/                  portability matrix (I65)
```
Each target has its own `README.md` stating verified quotas and supported features. No directory imports another's modules except `vm/tofu` (cloud-init is reused by `oci` and `gcp` VM options).

### 6.3 Portable runtime config `draqen.yaml`
Loaded by `runtimecfg` (I48): file path from `DRAQEN_CONFIG` (default `/etc/draqen/draqen.yaml`), overridden by environment (`DRAQEN__QUEUE__PROVIDER=postgres` style) so all existing env names of F27 3.2 stay valid (they are the **compiled form**). Lambda gets env only (CDK writes it through I64). JSON Schema `contract/draqen-config.schema.json` is generated from the Go struct and used by `dq config validate`. Secrets never appear inline: `*_ref` fields hold URIs (`env://`, `file://`, `ssm://`, `gcpsm://`, `ocivault://`, `vault://`).
```yaml
version: 1
profile: vm                      # lambda | fargate | container | vm | k8s | compose
stage: prod
public_base_url: https://app.example.com
db:
  mode: pg                       # pg | rds | rds-proxy | neon
  app_dsn_ref: file:///etc/draqen/secrets/db_app_dsn
  system_dsn_ref: file:///etc/draqen/secrets/db_system_dsn
  migrate_dsn_ref: file:///etc/draqen/secrets/db_migrate_dsn
  ssl_mode: verify-full          # verify-full | require | disable (disable only on loopback)
  pool: { max: 10 }
queue:     { provider: postgres }                       # postgres | sqs | pubsub | ociqueue
scheduler: { source: inproc }                           # inproc | systemd | http | eventbridge
objects:
  provider: s3compat             # s3compat | localfs
  endpoint: https://<ns>.compat.objectstorage.<region>.oci.customer-oci.com
  region: <oci-region>
  path_style: true
  credentials_ref: file:///etc/draqen/secrets/s3
  presign: auto                  # auto | post | put | proxy
  buckets: { files: dq-files, exports: dq-exports, mail: dq-mail, audit: dq-audit, site: "" }
  audit_anchor_mode: witness     # lock | witness
mail:
  out: { provider: smtp, host: smtp.email.<region>.oci.oraclecloud.com, port: 587, starttls: true, credentials_ref: file:///etc/draqen/secrets/smtp }
  in:  { provider: imap }        # none | ses | imap | smtp-listener
keys:    { provider: localfile, kek_ref: file:///etc/draqen/secrets/master.key }
secrets: { provider: file }      # env | file | ssm | gcpsm | ocivault | vault
realtime: { push: sse, collab: off }
ai:      { provider: none }      # none | bedrock | openai-compatible | vertex | ocigenai
observability: { level: minimal, metrics: prometheus, traces: none }
edge: { trusted_proxies: [127.0.0.1/32], verify_header: "" }
```
Validation order: JSON schema, then the capability matrix of 3.12, then adapter `Probe`. A failed validation prints every violation with a fix hint and exits 78 (EX_CONFIG); the process does not start half-configured.

## 7. Conformance, CI and lint

### 7.1 Adapter conformance suites (`internal/platform/ports/conformance`, I49)
The same table of tests runs against every adapter through a factory `func(t *testing.T) Adapter`:
| Port | Cases (each adapter must pass the ones its capabilities enable) |
|---|---|
| ObjectStore | put/get/head/delete, range, list pagination, presigned GET expiry, presigned upload (POST or PUT) incl. size cap or `VerifyAfter`, overwrite semantics, `conditional_put` (second put fails), object lock retention refuses delete, key charset (unicode, `+`, spaces), 5 MB multipart |
| Queue | publish/consume, at-least-once redelivery after nack, dedupe key, group order (when `ordering`), delay, visibility extend, DLQ after N attempts, 64 KB payload and spill pointer, 16 concurrent consumers |
| Scheduler source | fires within tolerance, idempotent double fire, auth failure rejected (http) |
| Keybox | wrap/unwrap round trip, AAD mismatch fails, rewrap to new KEK, unknown KEK error |
| Email out | send, headers (Message-ID, In-Reply-To), attachment, 5xx permanent vs 4xx transient classification, bounce event parse (when `bounce_webhook`) |
| Email in | raw RFC 822 parse parity (same fixtures through IMAP / SES notification / SMTP listener produce the same `RawInbound`) |
| Pushfan | subscribe/publish fan-out, slow consumer drop, reconnect with `Last-Event-ID` |
| AIProvider | embedding dimension stable, JSON mode, timeout and retry classification |

### 7.2 Emulators per adapter
| Adapter | Emulator in CI | Real-cloud smoke |
|---|---|---|
| postgres queue, localfs, inproc, smtp | testcontainers Postgres, Mailpit, GreenMail | n/a |
| s3compat (generic) | **MinIO** (with `--object-lock` buckets) | R2/Wasabi on demand |
| aws (sqs, ses, kms, ssm, eventbridge, s3) | **Floci** (ADR-011, S1 spike) | nightly sandbox account (existing plan, ci-cd 17) |
| gcp (gcs interop) | `fake-gcs-server` (UNVERIFIED limits on POST policy) | monthly Cloud Run sandbox |
| gcp pubsub | official Pub/Sub emulator (UNVERIFIED version) | monthly |
| gcp kms/secret manager | no official emulator known (UNVERIFIED): recorded-response fakes | monthly |
| oci s3compat | MinIO stands in for the wire protocol | monthly on a real **Always Free** tenancy (free) |
| oci vault, oci queue | **no emulator known (UNVERIFIED)**: fakes + the monthly real smoke | monthly |

### 7.3 CI matrix (summary; full YAML in `ci-cd.md` section "Portability CI matrix")
PR lane runs only what is fast and cloud-free (Postgres queue, localfs, MinIO, Mailpit, inproc scheduler, lint). Nightly adds Floci, Pub/Sub emulator, fake-gcs, k8s `kind`. Monthly runs the real sandbox smokes (AWS existing, GCP Cloud Run, OCI Always Free VM) with `dq smoke`.

### 7.4 Lint rule `no provider SDK outside adapters`
`tools/lint/providerimports` (I59), runs in `dq lint`, fails CI. Forbidden import path prefixes outside the allow list: `github.com/aws/`, `cloud.google.com/go`, `google.golang.org/api`, `github.com/oracle/oci-go-sdk`, `github.com/Azure/`, `github.com/minio/` (the s3compat adapter uses one S3 client; pick one). Also forbidden outside the allow list: the strings `events.APIGatewayV2`, `os.Getenv("AWS_`, `os.Getenv("GOOGLE_`, `OCI_`. Allow list (`tools/lint/providerimports/allow.txt`): `internal/platform/adapters/<provider>/**`, `internal/*/providers/<provider>/**` (F16, F24), `internal/billing/<provider>/**`, `cmd/lambda/**` (the Lambda runtime import only), `tools/**`, `deploy/**`, `*_test.go` inside adapters. Ensures the Lambda zip budget (25 MB) also keeps GCP/OCI code out of the binary because Go links only imported packages.

## 8. Gap analysis of existing work units

Changes are requests to the owning docs; I own none of these files. "R" numbers refer to section 11.

| Unit | Change needed to honour the ports |
|---|---|
| F00-U00 | freeze `ports.*` interfaces together with the existing 2.2 list (fakes in `testkit/fakes.go`); add `Caps()` to `queue.Queue` (R9) |
| F00-U05 | add `DB_MODE=pg`, make `DB_AUTH=dsn` the default, RDS CA bundle only in modes `rds`/`rds-proxy`, configurable `DB_CA_FILE`; `Prober` reports `mode` string unchanged (R3) |
| F00-U14, U13 | `queue.NewPostgres` is the portable default; add `Dispatcher` for push-delivery brokers; the relay must not depend on SQS semantics (R9) |
| F00-U15 | move `adapters/{apigw,sqs,eventbridge,lambdaenv}.go` to `adapters/aws/`; keep `adapters/http.go` generic (R1) |
| F00-U16 | expose `scheduler.Handle` over `POST /internal/tick` (HMAC/OIDC) and `Source` interface (R8, I52) |
| F00-U22 | `Metrics` becomes a sink interface; EMF goes to `adapters/aws/emf.go`; OTLP/Prometheus in I53 (R6) |
| F00-U23 | `bootstrap.Load` reads `runtimecfg` and builds ports from config instead of env switches (R7) |
| F00-U24 | binaries: add `cmd/draqen` all-in-one roles (I12 creates it) and build-tag matrix per profile; size budgets stay per binary |
| F00-U26 | `dq dev` already uses compose; add `dq config validate` and `dq doctor --ports` (I67) |
| F00 `files.Presigner` (U-owner F05-U05) | use `objectstore.Upload` (POST/PUT/PUT-PROXY, `VerifyAfter`), and the `files.Complete` re-check (R5) |
| F00 `secrets.Seal/Open` | back by `keybox`; no direct KMS client (R4) |
| F00 `reqctx` / router | `trusted_proxies` generic instead of "from API Gateway" (R12) |
| F01-U07 | authorizer Lambda is AWS-only optimisation; the same checks run in `mw_auth`; no logic only in the authorizer |
| F05-U05 | presign flow returns the `Upload` struct; add `PUT-PROXY` endpoint and `localfs` HMAC URLs |
| F12-U12 / U13 | `ConnStore` and `Transport` adapters named per ports (`aws-apigw-ws`, `inproc-ws`); container server `cmd/collab-server` must work behind Caddy/ingress with the same ticket; no AWS import outside `transport/apigw` |
| F16-U11 | SMTP adapter must be first-class (STARTTLS, auth, DSN bounce parse); capability flags `bounce_webhook`, `domain_identity_api` |
| F16-U13 | `InboundSource` contract carries `RawInbound{Raw []byte | ObjectRef}`; SES SNS verifier stays in `adapters/aws`; IMAP poller and optional SMTP listener (I66) use the same entry |
| F17-U12 / U32 | transports registered through `pushfan` with caps; SSE hub in the server process works with Caddy (flush headers, no buffering) |
| F22 anchors (RULE-6/7) | write anchors through `objectstore` with `RetainUntil`/`IfNoneMatch` guarded by caps; add `audit.anchor_mode=lock|witness` and health state |
| F21-U20/U22 | exports and imports use `objectstore` only; expiry job when no `lifecycle_expiry` |
| F23-U18 | renderer is a container job runnable on any shape; Lambda container is one packaging |
| F24-08 | Bedrock adapter stays; add `openai-compatible` adapter to the F24 provider list and AIProvider port |
| F25-U11 | licence verification and instance fingerprint must not use the AWS account id or region; use the instance id stored in `instance_config` |
| F27 I03 | `kms-keys.ts` is the AWS side of `keybox`; no change in CDK, add output of key alias into runtime config (I64) |
| F27 I05/I06 | document `dbAccess` as the AWS spelling of `db.mode` |
| F27 I09 | `function-env.ts` generates `DRAQEN_CONFIG`-compatible env through I64 |
| F27 I10 | `obs` package: add sink config (I53) |
| F27 I11 | health checks `checks_storage` and `checks_queue` call port `Probe` |
| F27 I12 | `cmd/draqen` accepts `--roles=api,events,jobs,tick`, `--config`, signals, and `draqen tick` / `draqen upgrade --check` |
| F27 I20 | alarms catalogue exported as data so I53/I60 can render Prometheus rules |
| F27 I21 | compose image must run the S3 and SMTP adapters (MinIO, Mailpit) with the same yaml as the VM profile |
| F27 I22 | Floci remains the AWS emulator; add the portability lane (I65) |
| F27 I28 | Helm `values.yaml` gains `config.runtime` (the draqen.yaml body) |
| F27 I29 | stubs remain; real envs in I61; add Pub/Sub only with I55 |
| `ci-cd.md` 15, D-ci-12 | GCP is "supported with monthly smoke": add OCI and VM to the same rule |

New work units for the adapters are in `features/F27-infra-deploy-observability.md` section 16 (I47-I69): ports package, runtime config, conformance harness, s3compat, localfs, tick source, OTel sinks, GCP keys/secrets, GCP Pub/Sub, OCI Vault, OCI Queue, localkey/Vault, import lint, VM profile, GCP/OCI/VM OpenTofu, CDK bridge, portability CI, SMTP listener, `dq config`, runbooks, Fargate.

## 9. Launch scope recommendation

| Ship at launch | Defer |
|---|---|
| S1 AWS Lambda (CDK) | native GCP Functions gen2 (same as Cloud Run) |
| S2 container (Cloud Run, Fargate, OCI Container Instances) on Postgres queue | Pub/Sub and OCI Queue adapters (I55, I57) |
| S3 single VM (EC2, GCE, OCI Always Free, Hetzner) | Azure native, Azure Blob adapter |
| S5 compose, S4 Helm | inbound SMTP listener (I66) can ship after VM |
| adapters: postgres queue, s3compat, localfs, SMTP, IMAP, localkey, Vault/OCI Vault, OTLP/Prometheus, inproc tick/http tick | GCS native, OpenSearch, Vertex/OCI GenAI AI adapters |

## 10. Provider walkthroughs (conceptual, nothing created)

### 10.1 OCI Always Free walkthrough
Facts **VERIFIED** from the OCI docs page (Nov 20 2026) unless marked.

| Item | Quota |
|---|---|
| Ampere A1 (Arm) | first **1 500 OCPU-hours and 9 000 GB-hours per month**, equal to **2 OCPUs and 12 GB** of memory for an Always Free tenancy, split into 1 or 2 instances (older material says 4 OCPU/24 GB; the current page says 2/12: re-read at sign-up) |
| AMD micro | up to **2** `VM.Standard.E2.1.Micro` (1/8 OCPU, 1 GB, 50 Mbps): too small for Draqen, usable as a bastion/NAT |
| Block storage | **200 GB total** (boot + block volumes), minimum boot volume 47-50 GB, **5 backups** |
| Object Storage | **20 GB** combined tiers, **50 000 API requests per month** (tight: do not put hot files here; use for backups/exports) |
| Outbound transfer | **10 TB per month** |
| Load balancer | 1 flexible LB, 10 Mbps; 1 network load balancer |
| Databases | 2 Autonomous AI Databases (1 CPU, 20 GB, 20 sessions): **not usable** (not Postgres); MySQL HeatWave 50 GB: not usable; **no free managed Postgres** |
| Vault | software keys free; 20 HSM key versions; 150 secrets |
| Email Delivery | **3 000 emails per month**; tenancies cannot send on outbound TCP 25 by default (ask for an exemption or use 587) |
| Monitoring / Logging / Notifications | 500 M ingestion points; 10 GB logs/month; 1 M HTTPS notifications |
| Home region | Always Free compute, block volume and (for Autonomous) DB must be created **in the home region** chosen at sign-up; capacity error "out of host capacity" is common for A1: retry other ADs or upgrade to Pay As You Go (free resources stay free) |
| **Idle reclamation** | Oracle may reclaim an Always Free instance idle for 7 days: CPU p95 < 20%, network < 20%, and (A1) memory < 20%. A lightly used Draqen would meet this. **Mitigations**: upgrade to Pay As You Go (stays free within limits; whether upgraded tenancies are still reclaimed is UNVERIFIED), keep Postgres `shared_buffers`/cache sized so memory use exceeds 20%, and monitor. Treat the free tier as unsupported for anything you cannot rebuild from backup. |

Steps (conceptual): 1. choose home region with A1 capacity; 2. VCN with one public subnet, security list 22 (restricted), 80, 443; 3. A1 instance 2 OCPU / 12 GB / 100 GB boot, Ubuntu arm64; 4. block volume 100 GB mounted at `/var/lib/postgresql`; 5. `cloud-init` from `deploy/vm/tofu` installs Postgres 16 + pgvector, Caddy, `draqen` arm64 binary; 6. `draqen.yaml` with `objects.provider: localfs` (or OCI S3-compat for backups only), SMTP via OCI Email Delivery on 587, `keys.provider: localfile` (or OCI Vault), `scheduler.source: inproc`; 7. WAL archive and base backups to Object Storage via S3 compat (watch the 50 000 request quota: use 64 MB `wal_segment_size` or batch archive) **(estimate UNVERIFIED)**; 8. DNS A record, Caddy issues TLS; 9. `dq smoke`. Arm64 binary: already a build target (ADR-011 arm64); image multi-arch (ci-cd 14).

### 10.2 GCP walkthrough (Cloud Run shape)
| Item | Free quota **VERIFIED** (cloud.google.com/free, Nov 2026) | Consequence |
|---|---|---|
| Cloud Run | 2 million requests/month | polling traffic of 120 daily actives is ~8-12 M requests per month (F27 6.7a) so **polling alone exceeds the free tier**; set `realtime.mode=hybrid` with SSE only where affordable, longer poll interval, or use the VM shape |
| Cloud Run functions | 2 million invocations | not needed |
| Compute Engine | 1 `e2-micro` per month | 1 GB RAM: too small for Postgres + Draqen; usable only for a tick/bastion role (region and disk limits UNVERIFIED) |
| Cloud Storage | 5 GB-months Standard | fine for files of a small team (region restriction UNVERIFIED) |
| Pub/Sub | 10 GB messages/month | enough if I55 is built |
| Secret Manager | 6 secret versions/month | enough if secrets are few (**very tight**) |
| Cloud Scheduler | free jobs allowance **UNVERIFIED** | 1 job (`tick-1m`) is enough |
| Cloud SQL | **no free tier**: 30-day trial only | external Postgres (Neon free tier, UNVERIFIED) or self-hosted on a paid small VM |
| Credits | USD 300 for new customers | time-boxed |
Steps: Artifact Registry image; Cloud Run service (`cpu-boost`, `min-instances=1` if the in-process queue worker must stay alive, otherwise `http` tick + Pub/Sub later); Cloud SQL or Neon DSN in Secret Manager mounted as env; GCS bucket + HMAC key for the S3-compat adapter (`presign=put`, because POST policy support through interoperability is UNVERIFIED); Cloud Scheduler job with OIDC to `POST /internal/tick`; Cloud Armor/CDN optional. Workload identity federation for CI (ci-cd 15).

### 10.3 AWS and others for baseline
AWS: Free plan credits of up to USD 200 for 6 months, 30+ always-free services in usage limits **(VERIFIED headline only)**; no permanent free managed Postgres. Hetzner: from EUR 5.49 per month excl. VAT for the entry "Regular performance" cloud server **(VERIFIED)**; the cost-optimised line showed "Currently not available" on the fetch date. A EUR 5-8 VPS is the realistic cheap baseline when the OCI free tier is not available or too uncertain.

### 10.4 Which company sizes fit a $0 deployment
Estimates (UNVERIFIED until spike S9 measures an A1 2 OCPU / 12 GB VM with Postgres co-located, using the S4/S8 harness):
| Fits | Does not fit |
|---|---|
| teams up to ~50 active users on one A1 VM (our reference load: 500 issues/week, 50 concurrent) with push off; ~100-200 users if polling is relaxed to 8-15 s | HA or contractual uptime/RTO below the restore time |
| workspace of up to ~1 M issues if RAM is spent on Postgres cache (S8 numbers) | collab editing for 25 concurrent editors (CPU), heavy imports during working hours |
| outbound mail <= 3 000 per month, IMAP inbound | high support-desk email volume, SES-style inbound with reputation |
| internal tools, open-source/community instances, evaluation, staging | regulated tenants that need WORM audit, multi-region DR, 24x7 on-call |

## 11. Requests to F00

F00 is owned by another agent. These are change requests, not edits. Each one maps to a gap row in section 8.

| # | Request | Why |
|---|---|---|
| R1 | Move `adapters/apigw.go`, `sqs.go`, `eventbridge.go`, `lambdaenv.go` to `internal/platform/adapters/aws/`; keep only `adapters/http.go` generic. Update 8.1 layout and U15 paths | lint rule and zip size; paths in U15 |
| R2 | Config: add `DRAQEN_CONFIG`, define env-over-file precedence; the env table 8.12 becomes the compiled form of `draqen.yaml` | portable runtime config |
| R3 | `DB_MODE` add `pg`; `DB_AUTH` default `dsn`; `DB_CA_FILE`; RDS CA bundle only for `rds*` | Cloud SQL, OCI, Neon, self-hosted |
| R4 | `secrets.Seal/Open` call `ports/keybox`; boot secrets through `ports/secretstore` refs; no direct KMS/SSM client in `bootstrap` | Vault/OCI/GCP/localfile |
| R5 | `files.Presigner` returns `objectstore.Upload{Method, URL, Fields, Headers, VerifyAfter}`; `files.Complete` re-verifies when `VerifyAfter` | presigned POST not guaranteed outside AWS |
| R6 | `obs.Metrics` backed by a `MetricSink` list (`emf`, `otlp`, `prometheus`, `none`); `obs.Span` already OTel | CloudWatch only on Lambda |
| R7 | `bootstrap.Build` constructs ports from `runtimecfg`; add `Capabilities` to `App` | startup validation |
| R8 | `scheduler`: define `Source` interface, `HandleHTTP` for `/internal/tick` (HMAC/OIDC), keep `Handle` for Lambda | any cron |
| R9 | `queue`: add `Caps()`, `Dispatcher` (push-delivery brokers) and an internal HTTP push endpoint; `QUEUE_MODE` becomes `QUEUE_PROVIDER` with `postgres` default everywhere except Lambda | Pub/Sub, OCI Queue |
| R10 | `cmd/server` (or `cmd/draqen`) supports `--roles=api,events,jobs,tick` in one process; SIGTERM drains all roles | single VM profile |
| R11 | Replace `AWS_ENDPOINT_URL`/`FLOCI_BASE_URL` wording in the env table by `OBJECTS_ENDPOINT` etc. with the AWS names kept as aliases | MinIO/OCI endpoints |
| R12 | `reqctx` real client IP: `edge.trusted_proxies` list instead of "only from API Gateway" | Caddy, Cloud Run, ingress |
| R13 | `mw_cors`/edge verification: `edge.verify_header` generic instead of CloudFront-specific naming | any CDN |
| R14 | Add the lint `providerimports` to U25 list of lints (unit I59 owns the code) | enforcement |

## 12. DECISIONS-NEEDED

| ID | Question | Options | Recommended default | Impact if wrong |
|---|---|---|---|---|
| PD-1 | Adapters at launch | (a) AWS only, (b) AWS + container + VM + compose, (c) + native GCP/OCI queues | **(b)** | (a) leaves the owner question unanswered; (c) delays launch |
| PD-2 | Support level of OCI | first-class / supported with monthly smoke on a real Always Free tenancy / docs only | **supported, monthly smoke** (free to run) | surprises from quota or capacity changes |
| PD-3 | GCP Cloud Functions gen2 | build separately / treat as Cloud Run | **treat as Cloud Run** (same image) | none; revisit if a customer cannot use containers |
| PD-4 | One S3 adapter vs native GCS/OCI SDKs | s3compat only / add native | **s3compat only** at launch | POST policy and Object Lock differences on GCS/OCI handled by caps and PUT+verify |
| PD-5 | Audit WORM on non-AWS | require Object Lock / allow `witness` mode | **allow `witness`**, UI claim only with lock | compliance claims limited on VM |
| PD-6 | Default queue on Cloud Run | Postgres + min-instances 1 / Pub/Sub push | **Postgres + min-instances 1** at launch | about one always-on instance of cost; Pub/Sub later (I55) |
| PD-7 | Default key custody on VM | localfile / Vault / cloud KMS | **localfile**, warn in prod | key loss = data loss; separate backup of the key |
| PD-8 | OpenTofu vs Terraform | OpenTofu / Terraform | **OpenTofu** (ADR-005) | none |
| PD-9 | Free-tier promise | advertise "$0 on OCI" / mention only as possible | **mention as possible**, never promise (idle reclamation, capacity, quota changes) | support burden |
| PD-10 | Spike S9 | run a 2 OCPU A1 load test before marketing the VM profile | **yes**, before launch | unknown capacity |
| PD-11 | Sub-minute ticks on `http` sources | accept 1 min / add in-process | **accept 1 min** (matches AWS) | SLA timers granularity |
| PD-12 | Where the inbound SMTP listener lives | I66 with VM profile / defer | **defer** (IMAP is enough at launch) | desk inbound on VM needs mailbox |
