# Repository layout (draqen-api and draqen-ui)

Binding sources: `ci-cd.md` section 1, `features/F00-platform-kit.md` 8.1, `features/F26-ui-shell-sync-engine.md` 9.1, `features/F27-*` 6.2, `features/F28-*` 8.1, `design-system.md` 7.1, ADR 002/011/012. Scaffolding lives in `draqen/draqen-api` and `draqen/draqen-ui` (configuration, stubs, no feature code). When this file and a feature doc disagree, the feature doc wins; update this file.

Deviations from the original brief, all following the binding docs: UI platform code is under `src/platform/*` (store, sync, router, keymap, i18n are subfolders, not top-level in `src/`), i18n catalogs are `src/platform/i18n/catalogs/en/`, e2e is `e2e/` (not `tests/e2e`), the small-files tool is `tools/lint-lines` (docs call the spec `tools/lint/smallfiles`).

## draqen-api (Go 1.26, module `github.com/manish96170/draqen-api`)

| Path | Contents | Owner |
|---|---|---|
| `cmd/server` | net/http adapter (containers, Cloud Run, `dq dev`) | F00 |
| `cmd/lambda` | API Gateway / Function URL adapter (`api` function) | F00 |
| `cmd/worker` | queue consumer, `--role=events|jobs` | F00 |
| `cmd/scheduler` | EventBridge Scheduler target / container ticker | F00 |
| `cmd/dq` | developer CLI (`dev up migrate gen seed lint ...`) | F00, F28 |
| `internal/<module>/` | feature code; `doc.go` (owner, contract), `ports.go` (public interface), `handler_<op>.go`, `service_<op>.go`, `repo_<op>.go` | table below |
| `internal/platform/*` | shared kit (clock, ids, apperr, db, authz, visibility, router, events, queue ...) | F00 |
| `internal/gen/` | generated (routes, eventcat, permcat, sqlc, oapi); excluded from line lint | F00 |
| `internal/testkit/` | test server, testdb, fakes, seed | F00 |
| `contract/<module>.yaml` | OpenAPI fragment per module; merged into generated `openapi.yaml` | feature owner, merge tool F28 |
| `db/migrations/<module>/`, `modules.yaml` | expand/contract SQL, module order | feature owner, F00 runner |
| `db/queries/<module>/` | sqlc input | feature owner |
| `deploy/cdk` | CDK app skeleton (F27 6.2) | F27 |
| `deploy/compose` | `docker-compose.yml` (postgres+pgvector, minio, mailpit, floci profile), `.env.example` | F27 |
| `deploy/gcp`, `deploy/helm` | OpenTofu / Helm placeholders | F27 |
| `tools/lint-lines` | small-files rule (real Go program, allow-list `allow.txt`) | F00 |
| `tools/codegen` | generators (routes, eventcat, permcat, registry) | F00 |
| `sdk/`, `perf/`, `testdata/` | SDK output, k6, fixtures | F28, F00 |
| `.github/` | `workflows/ci.yml` (stages of ci-cd.md 3), PR template, CODEOWNERS | F27 |
| `Makefile` | `lint lint-lines test build-arm64 gen up down migrate seed` | F27 |

### Modules, owner feature and contract
| `internal/` module | Feature | Contract fragment |
|---|---|---|
| `auth` | F01 | `contract/auth.yaml` |
| `identity` | F02 | `contract/identity.yaml` |
| `config` | F03 | `contract/config.yaml` |
| `issues` | F04 | `contract/issues.yaml` |
| `issuedetail` | F05 | `contract/issue-detail.yaml` |
| `comments` | F05 | `contract/issue-detail.yaml` |
| `timelog` | F05 | `contract/issue-detail.yaml` |
| `attachments` | F05 | `contract/issue-detail.yaml` |
| `richtext` | F05 | `contract/issue-detail.yaml` |
| `workflow` | F06 | `contract/workflow.yaml` |
| `fields` | F06 | `contract/fields.yaml` |
| `gates` | F06 | `contract/workflow.yaml` |
| `filter` | F07 | `contract/views-search.yaml` |
| `views` | F07 | `contract/views-search.yaml` |
| `search` | F07 | `contract/views-search.yaml` |
| `issueviews` | F08 | `contract/issue-views.yaml` |
| `sortkey` | F08 | `contract/issue-views.yaml` |
| `triage` | F09 | `contract/triage-home.yaml` |
| `navigation` | F09 | `contract/triage-home.yaml` |
| `myissues` | F09 | `contract/triage-home.yaml` |
| `home` | F09 | `contract/triage-home.yaml` |
| `planning` | F10 | `contract/projects.yaml` |
| `cycles` | F11 | `contract/planning-cycles-releases.yaml` |
| `releases` | F11 | `contract/planning-cycles-releases.yaml` |
| `docs` | F12 | `contract/docs.yaml` |
| `collab` | F12 | `contract/docs.yaml` |
| `kb` | F13 | `contract/kb.yaml` |
| `customers` | F14 | `contract/customers.yaml` |
| `sla` | F15 | `contract/sla.yaml` |
| `desk` | F16 | `contract/support-desk.yaml` |
| `email` | F16 | `contract/support-desk.yaml` |
| `notify` | F17 | `contract/notifications-realtime.yaml` |
| `realtime` | F17 | `contract/notifications-realtime.yaml` |
| `syncapi` | F17 | `contract/notifications-realtime.yaml` |
| `rules` | F18 | `contract/rules.yaml` |
| `webhooks` | F19 | `contract/webhooks-apikeys-oauth.yaml` |
| `oauth` | F19 | `contract/webhooks-apikeys-oauth.yaml` |
| `apikeys` | F19 | `contract/webhooks-apikeys-oauth.yaml` |
| `incomingwh` | F19 | `contract/webhooks-apikeys-oauth.yaml` |
| `integrations` | F20 | `contract/integrations.yaml` |
| `importer` | F21 | `contract/import-sync-export.yaml` |
| `syncer` | F21 | `contract/import-sync-export.yaml` |
| `exporter` | F21 | `contract/import-sync-export.yaml` |
| `audit` | F22 | `contract/audit-retention-security.yaml` |
| `security` | F22 | `contract/audit-retention-security.yaml` |
| `retention` | F22 | `contract/audit-retention-security.yaml` |
| `reporting` | F23 | `contract/dashboards.yaml` |
| `dashboards` | F23 | `contract/dashboards.yaml` |
| `analytics` | F23 | `contract/dashboards.yaml` |
| `translation` | F24 | `contract/translation.yaml` |
| `billing` | F25 | `contract/billing.yaml` |
| `instance` | F25 | `contract/billing.yaml` |
| `usage` | F25 | `contract/billing.yaml` |
| `licensing` | F25 | `contract/billing.yaml` |
| `shell` | F26 | `contract/shell.yaml` |
| `devplatform` | F28 | `contract/developer-platform.yaml` |
| `mcp` | F28 | `contract/developer-platform.yaml` |

Other contracts: `_base`, `platform`, `common` (F00), `ops` (F27), `kb-public` (F13). `internal/platform/*` packages:

| Package | Purpose |
|---|---|
| `platform/clock` | time source (never time.Now elsewhere) |
| `platform/ids` | id generation |
| `platform/fracindex` | fractional index keys |
| `platform/sqlb` | safe SQL builder |
| `platform/reqctx` | request context |
| `platform/apperr` | error model (problem+json) |
| `platform/obs` | logging, metrics, tracing |
| `platform/db` | pools, modes, transactions |
| `platform/pgtx` | sync id and tx helpers |
| `platform/migrate` | migration runner |
| `platform/authz` | authorization engine |
| `platform/visibility` | visibility composer |
| `platform/router` | generated route table and middleware |
| `platform/tenancy` | tenant resolution |
| `platform/events` | one-transaction emit helper |
| `platform/queue` | queue adapters |
| `platform/jobs` | jobs |
| `platform/scheduler` | scheduler ticks |
| `platform/idempotency` | idempotency keys |
| `platform/entitlements` | entitlements |
| `platform/usage` | usage buffers |
| `platform/flags` | feature flags |
| `platform/ratelimit` | rate limiting |
| `platform/settings` | settings framework |
| `platform/config` | drafts/versions engine |
| `platform/partition` | partition management |
| `platform/bootstrap` | env and instance config, wiring (Go package `github.com/manish96170/draqen-api/internal/platform/bootstrap`; `App` is built with keyed fields; `Files` is added by F05-U05) |
| `platform/adapters` | apigw, sqs, eventbridge, http |
| `platform/testkit` | test server, db, fakes, seed hook |

## draqen-ui (plain JS, React 19, Vite, Redux Toolkit)

| Path | Contents | Owner |
|---|---|---|
| `src/main.js` | library entry, defines `<draqen-app>` (<= 6 KB gz) | F26 |
| `src/element/` | custom element, Shadow DOM host, portals, modes | F26 |
| `src/app/` | boot, providers, error boundaries | F26 |
| `src/platform/` | `index.js` public barrel; `api/ store/ sync/ (engine, adapters) query/ router/ keymap/ command/ theme/ i18n/ shell/ prefs-ui/ chrome/ pwa/ perf/ telemetry/` | F26 |
| `src/ui-kit/` | tokens, primitives, components, patterns, icons (barrel `index.js`) | design-system.md |
| `src/features/<name>/` | one folder per UI feature (table below); generated registry `src/features/index.generated.js` | feature owner |
| `e2e/` | Playwright fixtures and `tests/<feature>/` specs | F26 harness, feature owners |
| `scripts/`, `tools/mock-server/`, `testdata/`, `dev/` | build scripts, mock API, fixtures, host demo | F26 |
| `size-limit.json`, `perf-budget.json` | bundle budget: first load <= 180 KB gz (warn 160) | F26, ci-cd |
| `eslint.config.js` | max-lines, `no-restricted-imports` (cross-feature, deep barrel imports), no `document.body` | F26 |
| `jsconfig.json` | JSDoc checking (`tsc --noEmit`), alias `@` -> `src` | F26 |
| `.github/` | CI, PR template, CODEOWNERS | F27 |

### UI features
| `src/features/<name>/` | Feature |
|---|---|
| `auth` | F01 |
| `instance-login` | F01 |
| `access-tools` | F02 |
| `admin-access` | F02 |
| `customer-people` | F02 |
| `issue-share` | F02 |
| `org-sharing` | F02 |
| `admin-teams` | F03 |
| `admin-workspace` | F03 |
| `blueprints` | F03 |
| `config-drafts` | F03 |
| `settings-kit` | F03 |
| `issue-create` | F04 |
| `issue-lifecycle` | F04 |
| `attachments` | F05 |
| `comments` | F05 |
| `issue-detail` | F05 |
| `rich-text` | F05 |
| `worklog` | F05 |
| `admin-fields` | F06 |
| `admin-issue-types` | F06 |
| `admin-workflow` | F06 |
| `fields` | F06 |
| `gates` | F06 |
| `filters` | F07 |
| `search` | F07 |
| `views` | F07 |
| `issue-list` | F08 |
| `home` | F09 |
| `my-issues` | F09 |
| `navigation` | F09 |
| `triage` | F09 |
| `projects` | F10 |
| `roadmap` | F10 |
| `cycles` | F11 |
| `releases` | F11 |
| `docs` | F12 |
| `kb` | F13 |
| `customer-portal` | F14 |
| `customers` | F14 |
| `sla` | F15 |
| `sla-admin` | F15 |
| `support-admin` | F16 |
| `support-desk` | F16 |
| `support-public` | F16 |
| `inbox` | F17 |
| `notifications` | F17 |
| `automation` | F18 |
| `admin-api-keys` | F19 |
| `admin-oauth` | F19 |
| `admin-webhooks` | F19 |
| `api-usage` | F19 |
| `oauth-consent` | F19 |
| `integrations` | F20 |
| `admin-data` | F21 |
| `audit` | F22 |
| `bulk` | F22 |
| `retention` | F22 |
| `security-levels` | F22 |
| `dashboards` | F23 |
| `translation` | F24 |
| `billing` | F25 |
| `instance-admin` | F25 |
| `instance-console` | F25 |
| `preferences` | F26 |
| `api-explorer` | F28 |

Rules: a feature imports only `@/platform` and `@/ui-kit` barrels; other features are never imported (use store, events, routes). Limits: components <= 150 lines, hooks <= 100, ui-kit <= 200 (design-system 7.3).

## Shared repos (not scaffolded here)
`docs` (this repo), `draqen-sdks` (js/python/go + conformance), `draqen-docs` (developer site). See `ci-cd.md` section 1 and F28 8.1.

## Portability additions (Nov 20 2026, ADR-014)
New in `draqen-api`: `internal/platform/ports/` (capability interfaces, conformance suites), `internal/platform/adapters/<provider>/` (`aws`, `gcp`, `oci`, `s3compat`, `localfs`, `localkey`, `vault`, `otel`, `tick`; **the only place provider SDKs may be imported**), `internal/platform/runtimecfg/` (`draqen.yaml` loader), `tools/lint/providerimports/`, `deploy/oci/`, `deploy/vm/`, `deploy/examples/`, `deploy/ci/portability/`. Details: `portability.md` sections 6-7; units F27 I47-I69.

**`.gitignore` note (draqen-api).** The Lambda binary rule must be anchored (`/bootstrap`, not `bootstrap`): the unanchored rule ignored the Go package `internal/platform/bootstrap`, and a fresh checkout failed `go build`. Every `.gitignore` rule that names a build artefact is anchored to the repo root.
