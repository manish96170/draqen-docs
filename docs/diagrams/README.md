# Draqen architecture diagrams

Mermaid diagrams for the Draqen design docs. Each file has 2-8 diagrams, a short explanation and a legend. Names of tables, events, queues, Lambdas and modules are the real ones from the ADRs, feature docs, data model and catalogs.

## Index

| File | Topic | Main sources |
|---|---|---|
| [A01-system-context.md](A01-system-context.md) | Users, host dashboard, customers, IdPs, Slack/Teams/Git/email, billing, three deployment shapes | ADR-003, 005, 006, F20, F25 |
| [A02-aws-deployment.md](A02-aws-deployment.md) | CloudFront, API Gateway, all Lambdas, RDS / proxy / Neon, SQS, EventBridge, S3, KMS, SES, WAF, multi-region and DR, on-prem compose | ADR-011, F27 |
| [A03-backend-modules.md](A03-backend-modules.md) | Deployables, platform kit layers, module map by feature, key interfaces, request pipeline | ADR-002, F00 |
| [A04-frontend-architecture.md](A04-frontend-architecture.md) | Host, `draqen-app` shadow root, shell, store, sync worker, ui-kit, features, routing, theming, i18n | ADR-003, F26, design-system |
| [A05-sync-and-realtime.md](A05-sync-and-realtime.md) | Bootstrap, delta, hybrid push/poll, mutation queue, conflicts, tombstones, offline | ADR-012, F17, F26 |
| [A06-security-layers.md](A06-security-layers.md) | Token, realm, authz, RLS, visibility predicate, customer visibility, security levels, org grants, view-as, ban lock | ADR-008, data-model 01, S1 |
| [A07-data-flow-write-path.md](A07-data-flow-write-path.md) | Request to commit, gates in transaction, outbox, `sync_id`, relay, consumers, loop guard | catalogs/events.md |
| [A08-tenancy-and-data-model-map.md](A08-tenancy-and-data-model-map.md) | Tenancy overview and six domain ERDs | data-model 00-06 |
| [A09-environments-and-cicd.md](A09-environments-and-cicd.md) | `dq dev` / `dq up`, dev, staging, prod, CI stages, canary, migration pipeline | ci-cd.md, F27 |
| [A10-plans-licensing-ban.md](A10-plans-licensing-ban.md) | Entitlements, trial/grace/ban state machine, superadmin console, vouchers, seats | F25, 16-editions, data-model 06 |
| [A13-browser-database.md](A13-browser-database.md) | The browser-side local-first IndexedDB store: layers, stores and keys, bootstrap/delta/outbox, quota and eviction, multi-tab, wipe, lifecycle, encryption key flow (strict data rules, D-BDB-8), size budget | ADR-012, F26, S7, [browser-database.md](../browser-database.md) |

## How to view

1. **GitHub, GitLab, VS Code**: open any `A*.md`. GitHub and GitLab render `mermaid` code blocks natively. In VS Code use the built-in Markdown preview with the "Markdown Preview Mermaid Support" extension.
2. **Standalone viewer** (`viewer.html`): left navigation, dark mode, zoom and pan per diagram, SVG download. It loads the `.md` files with `fetch`, so serve the folder over HTTP (browsers block `fetch` on `file://`):
   ```bash
   cd draqen/docs/diagrams
   python3 -m http.server 8080
   # open http://localhost:8080/viewer.html
   ```
   Needs internet access once for the CDN scripts (`marked`, `mermaid`). Controls: drag to pan, Ctrl or Cmd + wheel to zoom, double click to fit, `Tall` for a near full-height view.
3. **Static images**: `./render.sh` writes SVG and PNG per diagram into `rendered/`.

## Rendering and validation (`render.sh`)

```bash
./render.sh                 # all files, SVG + PNG into rendered/
./render.sh --format svg    # SVG only
./render.sh --check         # syntax check only, exit 1 on any parse error
./render.sh A07-data-flow-write-path.md
```

The script uses `mmdc` if installed, otherwise `npx -y @mermaid-js/mermaid-cli`. If Puppeteer cannot download a browser, point it at Chrome:

```bash
PUPPETEER_EXECUTABLE_PATH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" PUPPETEER_SKIP_DOWNLOAD=1 ./render.sh --check
```

Last validation: all diagrams in A01-A10 parsed and rendered with `@mermaid-js/mermaid-cli`.

## Running the Mermaid check

`./render.sh --check` needs `PUPPETEER_EXECUTABLE_PATH` set to a Chrome or Chromium binary. Without it every diagram fails, which looks like broken diagrams when it is only a missing browser.

```bash
export PUPPETEER_EXECUTABLE_PATH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"   # macOS
./render.sh --check
```

Parallel browser launches can fail now and then. `db/validate_mermaid.py` retries once; if a single diagram fails, re-run before assuming a syntax error.

## Conventions

- Diagram types: `flowchart` (C4-like context and container views), `sequenceDiagram`, `stateDiagram-v2`, `erDiagram`.
- Node labels are quoted; ids avoid Mermaid keywords. Keep each diagram readable: split rather than grow past ~25 nodes.
- A diagram states a decision from the docs; when a doc changes, update the diagram in the same PR. If a number or name here disagrees with an ADR or feature doc, the ADR or feature doc wins.
- Cylinders are data stores, solid arrows are synchronous calls or event delivery, dotted arrows are optional or failover paths.

## Reading order

New to the project: A01, A02, A03, A07, A06, then A04 and A05 for the UI, A08 for data, A09 for delivery, A10 for commercial rules.
