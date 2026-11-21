# A12 Portability: ports, adapters and deployment shapes

Companion of `portability.md` and ADR-014. The core never imports a provider SDK; it talks to ports, and configuration (`draqen.yaml`) selects the adapter. Provider facts are in `portability.md` with VERIFIED/UNVERIFIED marks (fetched Nov 2026).

## 1. Ports and adapters map

```mermaid
flowchart LR
  core["Draqen core<br/>modules, authz, outbox, sync<br/>(no provider SDK imports)"]

  subgraph ports["Ports: internal/platform/ports and existing interfaces"]
    pq["Queue + Dispatcher"]
    ps["Scheduler Source"]
    po["ObjectStore"]
    pm["EmailSender / InboundSource"]
    pk["Keybox + SecretStore"]
    pr["Pushfan / collab Transport"]
    pa["AIProvider / Translator"]
    pob["MetricSink / Tracer"]
    pd["DB: Postgres 16 DSN"]
  end

  subgraph aws["adapters/aws"]
    aq["sqs"]
    as["eventbridge"]
    ao["s3 (s3compat)"]
    am["ses, sns verify"]
    ak["kms, ssm"]
    ar["apigw ws, function url sse"]
    aa["bedrock"]
    ao2["emf"]
  end
  subgraph gcp["adapters/gcp"]
    gq["pubsub push (later)"]
    gk["cloud kms, secret manager"]
    gs["cloud scheduler via http tick"]
  end
  subgraph oci["adapters/oci"]
    ok["vault keys and secrets"]
    oq["oci queue (later, unverified)"]
  end
  subgraph neutral["Provider neutral adapters"]
    nq["postgres SKIP LOCKED queue"]
    ns["inproc leader ticker, systemd, http tick"]
    no["s3compat: MinIO, R2, GCS interop, OCI compat<br/>localfs"]
    nm["smtp, imap, smtp listener"]
    nk["localfile key, vault transit"]
    nr["inproc SSE and WS hub"]
    nai["openai-compatible"]
    nob["otlp, prometheus"]
  end

  core --> pq & ps & po & pm & pk & pr & pa & pob & pd
  pq --- nq & aq & gq & oq
  ps --- ns & as & gs
  po --- no & ao
  pm --- nm & am
  pk --- nk & ak & gk & ok
  pr --- nr & ar
  pa --- nai & aa
  pob --- nob & ao2
```

## 2. Deployment shapes

```mermaid
flowchart TB
  img["One release: Go binaries + container image<br/>linux amd64 and arm64, same migrations"]

  subgraph s1["S1 AWS Lambda"]
    l1["api, worker-events, worker-jobs,<br/>scheduler, email-in, stream, collab"]
    l2["API Gateway, SQS, EventBridge, S3, SES, KMS, RDS"]
  end
  subgraph s2["S2 Container service"]
    c1["draqen --roles=api,events,jobs,tick"]
    c2["Cloud Run, Fargate, OCI Container Instances, Container Apps"]
    c3["Cloud SQL / RDS / Neon, S3-compatible, SMTP"]
  end
  subgraph s3["S3 Single VM"]
    v1["draqen binary + Postgres + Caddy + systemd"]
    v2["EC2, GCE, OCI Always Free A1, Hetzner"]
    v3["localfs or S3-compatible, SMTP, WAL backups to object store"]
  end
  subgraph s4["S4 Kubernetes"]
    k1["Helm: server, worker, migrate Job"]
    k2["EKS, GKE, OKE, k3s + CloudNativePG"]
  end
  subgraph s5["S5 docker compose on-prem"]
    d1["api, worker, postgres, minio, caddy"]
    d2["customer hardware, offline bundle"]
  end

  img --> s1 & s2 & s3 & s4 & s5
  l1 --> l2
  c1 --> c2 --> c3
  v1 --> v2 --> v3
  k1 --> k2
  d1 --> d2
```

## 3. Per-provider service mapping

```mermaid
flowchart LR
  subgraph need["Capability needed"]
    n1["HTTP compute"]
    n2["Queue"]
    n3["Schedule tick"]
    n4["Object store"]
    n5["Email out"]
    n6["Email in"]
    n7["Keys and secrets"]
    n8["Postgres"]
    n9["Metrics and logs"]
    n10["AI"]
  end

  subgraph a["AWS"]
    a1["Lambda + API GW, or Fargate"]
    a2["SQS or Postgres"]
    a3["EventBridge Scheduler"]
    a4["S3"]
    a5["SES or SMTP"]
    a6["SES receipt rule or IMAP"]
    a7["KMS + SSM"]
    a8["RDS, Aurora, Neon"]
    a9["CloudWatch EMF"]
    a10["Bedrock"]
  end
  subgraph g["GCP"]
    g1["Cloud Run (also functions gen2)"]
    g2["Postgres, Pub/Sub later"]
    g3["Cloud Scheduler to POST /internal/tick"]
    g4["Cloud Storage via S3 interop HMAC"]
    g5["SMTP relay (no native mail service)"]
    g6["IMAP"]
    g7["Cloud KMS + Secret Manager"]
    g8["Cloud SQL, AlloyDB, Neon"]
    g9["Cloud Logging, OTLP"]
    g10["Vertex or openai-compatible"]
  end
  subgraph o["OCI"]
    o1["Always Free A1 VM or Container Instances"]
    o2["Postgres on VM, OCI Queue later"]
    o3["inproc ticker or systemd timer"]
    o4["Object Storage S3 compat API"]
    o5["Email Delivery SMTP 587"]
    o6["IMAP"]
    o7["Vault keys and secrets, or local file"]
    o8["Postgres on VM, OCI Database with PostgreSQL (paid)"]
    o9["Prometheus, OTLP, OCI Logging agent"]
    o10["OCI GenAI or openai-compatible"]
  end
  subgraph h["Hetzner / bare VM"]
    h1["VPS + systemd"]
    h2["Postgres queue"]
    h3["inproc ticker"]
    h4["Hetzner Object Storage S3 or localfs"]
    h5["any SMTP"]
    h6["IMAP"]
    h7["local key file or Vault"]
    h8["Postgres on VM"]
    h9["Prometheus"]
    h10["openai-compatible or none"]
  end

  n1 --> a1 & g1 & o1 & h1
  n2 --> a2 & g2 & o2 & h2
  n3 --> a3 & g3 & o3 & h3
  n4 --> a4 & g4 & o4 & h4
  n5 --> a5 & g5 & o5 & h5
  n6 --> a6 & g6 & o6 & h6
  n7 --> a7 & g7 & o7 & h7
  n8 --> a8 & g8 & o8 & h8
  n9 --> a9 & g9 & o9 & h9
  n10 --> a10 & g10 & o10 & h10
```

## 4. Request path per shape

```mermaid
sequenceDiagram
  autonumber
  participant U as Browser
  participant E as Edge
  participant R as Draqen router (mw_auth, authz, handler)
  participant DB as Postgres
  participant Q as Outbox relay and queue
  participant W as Worker role

  Note over U,W: S1 AWS Lambda
  U->>E: HTTPS (CloudFront, WAF)
  E->>R: API Gateway HTTP API, Lambda api (adapters/aws converts event)
  R->>DB: one tx: change, outbox, change_log
  R-->>U: 200 + sync id
  DB-->>Q: relay publishes to SQS (tick or post-commit kick)
  Q->>W: SQS event source mapping, Lambda worker-events

  Note over U,W: S2 Container (Cloud Run, Fargate, OCI CI)
  U->>E: HTTPS (load balancer or Cloud Run URL)
  E->>R: net/http server, same router
  R->>DB: same transaction
  R-->>U: 200 + sync id
  DB-->>W: in-process relay claims outbox rows (SKIP LOCKED)

  Note over U,W: S3 Single VM
  U->>E: HTTPS (Caddy, automatic TLS)
  E->>R: reverse proxy to 127.0.0.1:8080
  R->>DB: same transaction on local Postgres
  R-->>U: 200 + sync id
  DB-->>W: same process roles events and jobs, LISTEN/NOTIFY wake
```

## 5. Config selection at startup

```mermaid
flowchart TD
  start["process start"] --> load["runtimecfg.Load:<br/>DRAQEN_CONFIG file, then env overrides"]
  load --> schema{"JSON schema valid?"}
  schema -- no --> fail["print violations, exit 78"]
  schema -- yes --> matrix{"capability matrix ok for profile?<br/>(e.g. lambda needs eventbridge, push ws only on aws)"}
  matrix -- error --> fail
  matrix -- warn --> warn["log warning, set instance health flags<br/>(keys.custody=local, audit_anchor=degraded)"]
  matrix -- ok --> build
  warn --> build["bootstrap.Build: construct adapters from provider blocks"]
  build --> probe{"adapter Probe within 2 s?"}
  probe -- hard fail --> fail
  probe -- soft fail --> degrade["mark component degraded in /v1/ready"]
  probe -- ok --> run
  degrade --> run["start roles: api, events, jobs, tick"]
```

## 6. Capability and degradation decision (object store example)

```mermaid
flowchart TD
  up["browser needs to upload a file"] --> c1{"store has presign_post?"}
  c1 -- yes --> post["POST policy with size and type cap"]
  c1 -- no --> c2{"store has presign_put?"}
  c2 -- yes --> put["signed PUT, VerifyAfter=true:<br/>files.Complete does HEAD, checks size, type, sha256"]
  c2 -- no --> proxy["PUT-PROXY: Draqen endpoint streams to the store<br/>(not on Lambda)"]
  post --> done["file row: pending, then scan, then clean"]
  put --> done
  proxy --> done

  anchor["hourly audit anchor"] --> l1{"store has object_lock?"}
  l1 -- yes --> lock["PUT with retention, IfNoneMatch when conditional_put"]
  l1 -- no --> witness["anchor_mode=witness:<br/>second sink + daily signed manifest,<br/>health shows audit_anchor degraded"]
```
