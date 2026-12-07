# ADR-004: Webhook delivery queue and background jobs

Status: **Accepted** (owner, Dec 7 2026, `features/DECISIONS-ANSWERED.md` B50-3; earlier note below kept for history)

**Stage 1 review note (Dec 4 2026):** the status word is unchanged. No batch records an owner acceptance of this ADR, yet the Postgres queue unit F00-U14 merged in Wave 1 batch 5 (`features/DECISIONS-ANSWERED.md` batch 30) and later units build on it. The decision is therefore in use but not recorded as owner-approved: Proposed, awaiting owner acceptance (register: `review/stage1/DECISION-REGISTER.md` ADR-004).

## Short answer
Yes, Postgres can be the queue (`SELECT ... FOR UPDATE SKIP LOCKED`). It is good up to thousands of jobs/sec, transactional (enqueue in the same transaction as the issue change, so no lost or phantom webhooks), and needs no extra infra. Use it by default.

## Caveat for serverless
A Postgres queue needs a worker that polls. Lambda does not run continuously. So the queue is behind a small Go interface with two adapters:

| Mode | Adapter | Notes |
|---|---|---|
| Container / on-prem / Cloud Run | Postgres (`jobs` table, SKIP LOCKED) with `cmd/worker` | zero extra services, cheapest |
| AWS serverless | Transactional outbox table -> relay to SQS -> Lambda consumer | SQS free tier 1M req/month; EventBridge Scheduler for timers |
| GCP serverless | Outbox -> Cloud Tasks or Pub/Sub -> Cloud Run | free tiers exist |

The **outbox pattern** (write the event in the same DB transaction, relay asynchronously) keeps correctness in every mode.

## Webhooks specifics
Signed (HMAC), retried with exponential backoff, dead-letter after N tries, delivery log visible in UI (J2). DynamoDB is not needed.

## Alternatives
Kafka/RabbitMQ/Redis: more ops, not needed at this scale. Revisit past ~5k events/sec.
