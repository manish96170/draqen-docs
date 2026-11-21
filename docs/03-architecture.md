# Architecture (draft)

```
Dashboard (React 17) --lazy import--> draqen-ui (own React)
                                         | REST + SSE (JWT from host)
                                         v
                                   draqen-api (Go modular monolith)
        modules: tenancy, auth, issues, workflow, fields, projects, comments,
                 search, notifications, webhooks, import, files, audit
                                         |
              Postgres (RLS, JSONB, FTS, pgvector) | S3/MinIO | queue (SQS or pg-boss)
```

- Realtime: Postgres LISTEN/NOTIFY -> API -> SSE per workspace (container mode); Realtime interface for serverless (see ADR-005).
- Jobs: Postgres queue by default, SQS/Cloud Tasks adapters for serverless (ADR-004).
- Workflow rules stored as JSON (trigger, conditions, actions), evaluated in `workflow` module inside the same transaction as the issue update, so gates cannot be bypassed.
- Custom fields: typed definitions table + JSONB values on issue with GIN index.
- Activity/audit: append-only events table; issue history derived from it.
- Config: one env file per stack (`dev`, `staging`, `prod`); same image everywhere.

TBD: data model ERD, ID strategy (UUIDv7 + per-team sequence), permission model, pagination/filter conventions.

Related ADRs: 001 database, 002 Go backend, 003 Shadow DOM UI, 004 queue/jobs, 005 deployment.

Scale target (Nov 14): up to 10k users and 1M issues per workspace. Keyset pagination only (no OFFSET), partitioned event tables, load test at 1M issues before Phase 2.
