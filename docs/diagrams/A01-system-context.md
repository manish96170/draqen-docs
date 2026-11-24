# A01 System context

Who and what Draqen talks to, and the three ways the same artifact is deployed.
Sources: ADR-003, ADR-005, ADR-006, ADR-011, F20, F25, F27 (6.8, 8.3), `catalogs/events.md` (1.3, 5.3).

## 1. Context: people and external systems

Draqen is one product with one API. People reach it through the host dashboard (embedded `draqen-app` element), the standalone page, the public API (keys, Applications, MCP, CLI, SDKs) or email. Everything else is an integration at the edge.

```mermaid
flowchart LR
  subgraph people["People"]
    staff["Staff<br/>member_type internal"]
    cust["Customers and guests<br/>member_type customer / guest"]
    sadmin["Instance super admin<br/>instance_admins"]
    devs["Developers and agents<br/>API key, OAuth app, MCP, CLI"]
  end

  host["Host dashboard<br/>React 17, Firebase sign-in"]

  subgraph dq["Draqen"]
    ui["draqen-ui bundle<br/>draqen-app element"]
    api["Draqen API<br/>Go modular monolith"]
    console["Instance console<br/>separate realm"]
  end

  subgraph idp["Identity providers"]
    fb["Firebase Auth<br/>default realm"]
    oidc["OIDC IdPs<br/>Okta, Entra, Keycloak"]
    saml["SAML IdPs<br/>native SP"]
  end

  subgraph chat["Chat and Git"]
    slack["Slack"]
    teams["Microsoft Teams"]
    git["GitHub / GitLab<br/>git adapters"]
  end

  subgraph mail["Email"]
    ses["Amazon SES<br/>outbound and inbound"]
    imap["Customer IMAP / SMTP<br/>optional channel"]
  end

  subgraph ext["Other external services"]
    bill["Billing provider<br/>Stripe or manual"]
    trans["Translation providers<br/>AWS Translate, Google, DeepL, LLM"]
    sync["Linear / Jira<br/>sync connectors"]
    sink["Audit sinks<br/>S3, webhook, Splunk"]
    hooks["Customer systems<br/>outgoing and incoming webhooks"]
  end

  staff --> host
  host -->|"lazy import, token provider"| ui
  staff -.->|"standalone mode"| ui
  cust -->|"customer portal layout"| ui
  ui -->|"REST /v1 + sync + push"| api
  devs -->|"REST /v1"| api
  sadmin --> console
  console --> api

  host -.->|"Firebase ID token"| fb
  api -->|"verify JWT via JWKS"| fb
  api --> oidc
  api --> saml

  api <-->|"events, commands"| slack
  api <-->|"events, commands"| teams
  git -->|"webhooks"| api
  api -->|"status, links"| git

  cust -->|"emails"| ses
  ses -->|"inbound: S3 + email-in"| api
  api -->|"notifications, replies"| ses
  api <-.-> imap

  api <--> bill
  api --> trans
  api <--> sync
  api --> sink
  api <--> hooks
```

## 2. Integration contracts (who initiates, how it is authenticated)

```mermaid
flowchart TB
  subgraph inbound["Inbound to Draqen (public routes, signed or token checked)"]
    i1["/v1/integrations/git/events<br/>provider signature"]
    i2["/v1/integrations/slack/events and teams<br/>signing secret"]
    i3["/v1/webhooks/in/rule_id<br/>incoming_webhook_endpoints secret"]
    i4["SES inbound -> S3 mail bucket -> email-in<br/>idempotent by Message-Id"]
    i5["Billing provider webhook<br/>SyncSubscription, idempotent"]
    i6["Auth realm callbacks<br/>OIDC, SAML ACS, magic link"]
  end

  core["api Lambda<br/>router, authz, handlers"]

  subgraph outbound["Outbound from Draqen (queue consumers, retried)"]
    o1["webhooks consumer<br/>HMAC signed, retries 1 min / 1 h / 6 h"]
    o2["notify-slack / notify-teams<br/>provider rate limits"]
    o3["notify-email<br/>SES, suppression list"]
    o4["events-sync<br/>Linear and Jira connectors"]
    o5["siem consumer<br/>events-audit-siem.fifo"]
    o6["jobs-translate<br/>provider budget cap"]
  end

  inbound --> core
  core -->|"outbox -> SQS"| outbound
```

## 3. One artifact, three deployment shapes

The Go module builds a Lambda zip set and a container image from the same code (ADR-002, ADR-011). The deployment shape changes adapters, not behaviour.

```mermaid
flowchart TB
  art["Build artifact<br/>Go module + draqen-ui bundle<br/>same commit sha"]

  subgraph hosted["Hosted by us (deployment.hosting = ours)"]
    h1["AWS serverless<br/>Lambda, API Gateway, RDS or Neon<br/>primary us-west-2, DR us-east-1"]
    h2["Ban lifecycle enforced<br/>vouchers, Stripe"]
  end

  subgraph custcloud["Customer cloud (CDK or OpenTofu)"]
    c1["Same CDK app<br/>customer account and region"]
    c2["Signed licence file<br/>no vouchers"]
  end

  subgraph onprem["On-prem / self-host"]
    p1["docker compose<br/>server, worker, collab, postgres, minio, ui-proxy"]
    p2["Postgres jobs table as queue<br/>SSE instead of WebSocket"]
    p3["Local auth provider optional<br/>licence gates features only"]
  end

  art --> hosted
  art --> custcloud
  art --> onprem
  h1 --- h2
  c1 --- c2
  p1 --- p2 --- p3
```

## Legend

| Shape | Meaning |
|---|---|
| Solid arrow | Request or data flow initiated by the source |
| Dotted arrow | Optional or indirect flow (standalone mode, optional channel) |
| Double-headed arrow | Both sides initiate (events in, commands out) |
| Subgraph | Group of related actors or systems |

`member_type` is a hard boundary (ADR-008): customers and guests can never receive internal-only permissions. Instance super admins use `instance_auth_realms` and never receive tenant data permissions.
