# ADR-002: Backend language and shape

Status: **Accepted (re-confirmed Nov 16 after weighing console-editable Node/Python; console editing dropped). See ADR-011.**

## Decision
**Go**, one modular monolith, Postgres via `sqlc` (type-safe SQL) + `goose` or `atlas` migrations, HTTP via `chi`, OpenAPI via `oapi-codegen` from `contract/openapi.yaml` (see ADR-010).

## Why Go for Draqen
- Serverless and containers: tiny static binary, cold start in tens of milliseconds on Lambda (`provided.al2023`) and Cloud Run, low memory means we stay inside free tiers longer.
- Same binary runs on AWS Lambda, Google Cloud Run, a VM or on-prem. Customers get one file/one image to run.
- Easy maintenance: small language, stable stdlib, backward compatibility promise, few dependencies, fast upgrades.
- Fast enough for tens of thousands of requests/sec; the DB is the bottleneck, not the language.
- AI sessions write and review Go well; explicit code means fewer surprises in parallel work.

## Cost of this choice
We lose shared types with the React UI. Mitigation: `contract/openapi.yaml` is the single source of truth; the UI generates a typed client (and RTK Query endpoints) from it. Contract-first is already our rule.

## Alternatives
- Rust: faster and smaller, but much slower to build features. Not worth it for CRUD plus workflow rules.
- Kotlin/Java: heavy cold starts unless native-image; good for big teams.
- C#/.NET: fine, but larger runtime footprint for free-tier serverless.
- Python: great for the later AI workers (K1-K4), not for the core API. Allowed as a separate worker if needed.
- TypeScript: rejected by team preference.

## Layout
```
draqen-api/
  contract/openapi.yaml        # source of truth
  cmd/server/                  # HTTP server (containers, Cloud Run, on-prem)
  cmd/lambda/                  # Lambda entrypoint, same router
  cmd/worker/                  # queue consumer (container mode)
  internal/<module>/           # tenancy, auth, issues, workflow, fields, projects, comments, search, notifications, webhooks, importer, files, audit
  db/migrations/  db/queries/  # sql + sqlc
  deploy/cdk/  deploy/gcp/  deploy/compose/
```
