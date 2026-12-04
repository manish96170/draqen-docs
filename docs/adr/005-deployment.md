# ADR-005: Deployment, free tiers, easy updates

Status: **Proposed**

**Stage 1 review note (Dec 4 2026):** the status word is unchanged. Owner-approved elsewhere: AWS Lambda is the primary launch target (batch 9, register PLT-2); the other targets named here stay planned or optional (ADR-014 is also Proposed). No batch accepts this ADR as a whole (register: ADR-005).

## Targets (same artifact everywhere)
1. **Docker image / docker compose** (api + worker + Postgres + MinIO): local dev, self-host, on-prem. Free and open source.
2. **AWS (CDK)**: Lambda (or Fargate) + API Gateway/Function URL, RDS or Aurora Serverless v2 or external Neon, S3, SQS, CloudFront for the UI bundle.
3. **GCP**: Cloud Run (container, scales to zero, generous free tier) + Cloud SQL or Neon + GCS + Cloud Tasks. IaC with OpenTofu (open-source Terraform).
4. Later: Helm chart for Kubernetes.

## Free-tier reality check (verify current limits before committing)
- Compute is the easy part: Lambda and Cloud Run both have monthly free request allowances.
- The database is the hard part: managed Postgres is rarely free long-term. Options: Neon/Supabase free tiers (work from any cloud), a small RDS/Cloud SQL instance (~$10-15/month), or Postgres in the compose stack on one VM.
- Static UI on CloudFront+S3 or Cloud Storage costs close to nothing.

## Serverless constraints we design for
- Short-lived instances: use a DB pooler (RDS Proxy, Neon pooler, PgBouncer); keep connections minimal.
- Realtime: Postgres LISTEN/NOTIFY needs a long-lived connection. In container mode the API holds SSE streams. In pure Lambda mode, use polling or a managed push service (API Gateway WebSocket / Pusher-style) behind a `Realtime` interface.
- No local disk state; files go to object storage via presigned URLs.

## Updates never a bottleneck
- One versioned image/binary; semver; API versioned under `/v1`.
- Migrations run automatically at start (`goose`/`atlas`), always expand/contract (add, backfill, then remove in a later release), so old and new versions run together during rollout.
- Config only via env vars; same image for dev/staging/prod stacks.
- Release notes and a `draqen upgrade` check command for self-hosters.

> Update Nov 16: AWS serverless is our first production target; see ADR-011 for function layout, local emulation (Floci) and console-edit policy. GCP/on-prem run the same handlers through the `http` adapter.

> Update Nov 17 (product owner answers): the cloud region is configurable per deployment (`primaryRegion`, `secondaryRegions`); our own production is multi-region with `us-west-2` primary. Standard disaster recovery is RPO 5 min / RTO 4 h with manual failover, and automatic failover is a switchable profile (`failover: manual|auto`). The realtime note above is refined: pure Lambda deployments use the hybrid model (push for open issue, inbox and comment thread over API Gateway WebSocket; polling for the rest), container deployments hold SSE streams. See ADR-011 section 9, ADR-012 item 7 and F27 sections 6.7, 6.10 and 11.
