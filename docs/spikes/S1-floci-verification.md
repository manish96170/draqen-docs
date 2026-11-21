# S1: Floci verification (Wave 0, Spike A, 2 days)

Read `README.md` "Common rules" first. Sources: `ci-cd.md` sections 17 and 18 (Spike A), ADR-011 section 6, `testing-strategy.md` (D-test-9), `features/F27` (I22), `features/F00` (`dq up`).

## 1. Goal
Decide whether Floci (`floci/floci`, MIT, port 4566) is the CI integration backbone (`dq up`, CI stage 7) or whether we use `sam local` + testcontainers + a nightly real-AWS CI smoke. Produce a gaps matrix mapping every emulator gap to a fallback and the test layer that covers it.

## 2. Why it matters
Decides: CI stage 7 design and its 12 min budget, what `dq up` does, which tests run only in a real AWS account (D-test-9), the flake budget of the merge queue. Blocks `F27:I22`, `F00:U30`, `F00:U26`, `F01:F01-U29`, all "integration (Floci)" tests.

## 3. Hypotheses (numeric; evaluate each as PASS/FAIL)
| ID | Hypothesis | Pass threshold |
|---|---|---|
| H1 | Image start and footprint match claims | start (container running to `GET /_floci/health` or equivalent 200) <= 2 s; idle RSS <= 150 MB (claim 13 MiB, we allow slack); image <= 300 MB |
| H2 | Full dev-local stack comes up fast on a CI-size runner (2 vCPU / 7 GB) | `dq up`-equivalent (Floci start + CDK deploy + arm64 zips) <= 90 s; memory of Floci + Lambda containers <= 1.5 GB |
| H3 | Go arm64 `provided.al2023` Lambda runs real `bootstrap` | on arm64 host and on amd64 host with qemu: invoke succeeds; cold <= 2 s, warm p95 <= 50 ms; env vars passed; reserved concurrency honoured (second concurrent invoke throttled at limit 1) |
| H4 | API Gateway v2 HTTP API behaves like AWS | `ANY /v1/{proxy+}` + explicit routes, payload format 2.0, CORS preflight, JWT authorizer (JWKS from a local mock server) and Lambda authorizer with 60 s cache (second call does not invoke authorizer), `X-Request-Id` echoed; `/v1/health` p95 <= 100 ms warm over 500 calls |
| H5 | Function URL `RESPONSE_STREAM` streams | first chunk <= 500 ms, chunks arrive incrementally (>= 10 chunks with arrival gaps >= 100 ms apart), survives 60+ s, client abort observed by function |
| H6 | SQS ESM works | batch size 10, partial batch response honoured, visibility timeout, DLQ after 5 receives; throughput >= 1,000 msg/s sustained 30 s with zero loss |
| H7 | EventBridge Scheduler fires | one-time, `rate(1 minute)`, cron with timezone `Europe/Berlin` across DST date; fire accuracy within +-5 s over 30 fires; retries on target error; flexible window honoured |
| H8 | SES send capture + inbound | outbound captured and retrievable; inbound receipt rule -> S3 -> Lambda works, else documented gap with fallback "POST MIME to `email-in`" |
| H9 | S3 presign + events | presigned PUT/GET with CORS and checksum, multipart (3 parts), S3 event -> Lambda within 5 s |
| H10 | CDK compatibility | CDK `deploy` of the minimal stack with custom resources, `AWS::Lambda::Alias`, outputs, SSM refs succeeds with `AWS_ENDPOINT_URL=http://localhost:4566` |
| H11 | Persistence and isolation | reset between suites <= 3 s; two parallel stacks with different prefixes do not interfere (50 interleaved operations) |
| H12 | Flake | CI job green 20 consecutive runs; flake < 5% (1 failure in 20 is the limit) |
| H13 | Overall adoption rule | >= 80% of checklist items PASS without custom patches AND H3, H4, H6, H7 PASS |

Also record (no threshold, informational): RDS Postgres via Floci (v16, pgvector?), Lambda-in-VPC reaching RDS, RDS Proxy, CodeDeploy/aliases traffic shifting, WebSocket API + `postToConnection` (feeds S2 criterion S-7 and S6), Cognito, KMS, Secrets Manager, CloudWatch Logs, licence and release cadence, testcontainers-go status.

## 4. Environment
- Docker 24+ with 4 CPU / 8 GB allocated; arm64 host preferred (this Mac) plus an amd64 run via `--platform linux/amd64` (qemu).
- Tools: Go >= 1.23, Node >= 20, AWS CDK v2 (`npx aws-cdk`), `aws` CLI v2, `hey` or `k6` for load, `jq`.
- AWS: **not required**. Optional H-compare against real AWS only through `awsquery` in a dev account; skip if not verified (record `BLOCKED` for the comparison only).
- Pin the Floci image by digest: `docker pull floci/floci:latest`, then `docker inspect --format='{{index .RepoDigests 0}}'`; use that digest everywhere and write it to the report.

## 5. Procedure
1. `mkdir -p <DRAQEN_ROOT>/spikes-code/S1/{cdk,lambda/api,lambda/worker,lambda/scheduler,lambda/stream,tests,results}`. Create `docker-compose.yml` with the pinned Floci image, port 4566, a named volume for persistence tests, and a second service definition for parallel-stack tests (port 4567).
2. Measure H1: `time docker run -d ...`, poll health until 200; `docker stats --no-stream`; `docker image ls`. 10 repetitions, report median and max.
3. Write the minimal Go Lambdas (single module `go.mod`, `GOOS=linux GOARCH=arm64 CGO_ENABLED=0 go build -tags lambda.norpc -ldflags="-s -w" -o bootstrap`; zip each):
   - `api`: routes `GET /v1/health` (returns JSON + `X-Request-Id`), `ANY /v1/{proxy+}` echo, a `POST /v1/sqs/send` that sends to SQS, `GET /v1/s3/presign`, prints env var `STAGE`.
   - `worker`: SQS handler that fails messages whose body contains `"fail"` and returns `batchItemFailures`.
   - `scheduler`: appends `{now, scheduled_for}` to an S3 object or SQS message so accuracy can be computed.
   - `stream`: Function URL handler writing 20 chunks, one every 500 ms (and a 90 s mode).
   - `authorizer`: Lambda authorizer (simple payload format) returning allow for token `good`, with `resultTtlInSeconds=60`; plus a mock JWKS server (`tests/jwks/main.go`) issuing RS256 tokens for the JWT authorizer.
4. CDK app in `cdk/` (TypeScript): stack `dev-local` with HttpApi (+ routes, both authorizers, CORS), Lambdas (arm64, `provided.al2023`, reserved concurrency 1 on a probe function), SQS + DLQ + ESM (batch 10, `reportBatchItemFailures`), S3 + CORS + notification, Scheduler schedules (one-time at now+30 s, `rate(1 minute)`, cron with tz), SES identity + receipt rule set to S3 + Lambda, SSM parameter, KMS key, Secrets Manager secret, Log groups, a `CustomResource`, and a Lambda `Alias`. Deploy: `AWS_ENDPOINT_URL=http://localhost:4566 AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_REGION=us-west-2 npx cdk bootstrap && npx cdk deploy --require-approval never`. If CDK bootstrap fails, record the error and fall back to `aws cloudformation deploy` of the synthesised template.
5. Write Go integration tests in `tests/` (plain `go test`, one test per hypothesis H3..H11) that talk to the endpoint override; each writes a row into `results/s1-results.csv` (`id,item,pass,metric,notes`).
6. Load numbers: `hey -n 500 -c 5` on `/v1/health`; SQS `send-message-batch` 1,000 msg/s for 30 s with a counter in the worker; Scheduler accuracy over 30 minutes of 1-minute fires (start this early, it runs in the background while other items are tested).
7. Run the arm64 and the amd64-qemu variants of H3; record cold and warm latency in each.
8. H11: `docker restart` with persistence on and off; measure reset (`DELETE`/volume wipe) time; deploy a second stack with prefix `b-` on the same instance and on port 4567, run interleaved operations.
9. H12: add a GitHub Actions-style script `spikes-code/S1/run-ci.sh` that does start, deploy, test, teardown; execute it 20 times in a loop (about 3-5 min each; run in the background, count failures, keep logs). If an actual CI runner is not available, the local loop counts but state the host.
10. Fill the checklist from `ci-cd.md` section 17 (all 19 lines) with PASS/FAIL/GAP and build the **gaps matrix**: gap -> fallback (`sam local`, in-process `httptest` via `cmd/server`, dedicated CI AWS account smoke) -> which test layer covers it.
11. Write the report. Also write the pointer `docs/spikes/floci.md` ("see reports/S1-report.md").

## 6. Measurements to record
| Metric | Host arm64 | Host amd64 (qemu) | Claim | Threshold | Result |
|---|---|---|---|---|---|
| Container start (median/max of 10) | | | 24 ms | <= 2 s | |
| Idle RSS | | | 13 MiB | <= 150 MB | |
| Image size | | | 90 MB | <= 300 MB | |
| `dq up` equivalent total | | | | <= 90 s | |
| Peak memory full stack | | | | <= 1.5 GB | |
| Lambda cold / warm p95 | | | | <= 2 s / <= 50 ms | |
| `/v1/health` p95 (500 calls) | | | | <= 100 ms | |
| SQS msg/s, loss | | | | >= 1000, 0 | |
| Scheduler accuracy (p95, max abs error) | | | | <= 5 s | |
| Stream first chunk / chunk count | | | | <= 500 ms / >= 10 | |
| Reset time | | | | <= 3 s | |
| 20-run loop: failures | | | | <= 1 | |
Checklist scoreboard: items PASS / total, percentage.

## 7. Time box and deliverables
2 days: day 1 items 1-6, day 2 items 7-11 (the 20-run loop starts by mid day 1 evening at the latest). Deliverables: `docs/spikes/reports/S1-report.md`, `spikes-code/S1/` (CDK app, Lambdas, tests, `run-ci.sh`, results CSV), the gaps matrix inside the report, and the pinned image digest.

## 8. Decisions per outcome
| Outcome | Decision and doc changes |
|---|---|
| H13 passes | Adopt Floci. Write the digest into `deploy/compose/docker-compose.floci.yml` plan (F27 I22). Gaps become documented skips: F00 `dq up` and `ci-cd.md` stage 7 list them. Real-AWS nightly smoke covers only gaps (D-test-9 "small dedicated ci account", choose that option). |
| H13 fails (< 80% or H3/H4/H6/H7 FAIL) | Use `sam local` + testcontainers-go + `dq dev` in-process `httptest`; stage 7 becomes "sam local smoke" (10 min) plus nightly real-AWS smoke in the CI account; update ADR-011 section 6, `ci-cd.md` sections 3/13/17, F00 `dq up` description, F27 I22 (rename to "sam local stack"), `testing-strategy.md` line 25. Cancel `F00:U30` Floci wording. |
| Only H5 (streaming) or H8 (SES inbound) fails | Adopt Floci; streaming covered by real-AWS nightly; SES inbound by direct `email-in` POST; note in F17/F10 test plans. |
| Only H3 amd64 qemu fails | Adopt Floci with arm64 runners required for stage 7 (record cost of arm64 runners). |
| H12 flake >= 5% | Adopt for nightly only; PR runs the 5 min smoke subset on `dq dev` instead; open upstream issues (list them). |

## 9. Cost cap, cleanup, safety
- Cost: $0 expected (local). If the optional real-AWS comparison runs: cap USD 5, tags per README rule 4, region `us-west-2`.
- Cleanup: `docker compose down -v`, `docker rm -f` of `floci*` and Lambda runtime containers, remove dangling images from the spike (`docker image prune` only for images created by the spike, check `--filter label`), delete `cdk.out`. If AWS was used: `aws resourcegroupstaggingapi get-resources --tag-filters Key=draqen-spike,Values=S1` must return empty.
- Safety: endpoint override only; set `AWS_ENDPOINT_URL` explicitly per command and never export fake keys globally (a leaked `test` key against real AWS is harmless, but an unset endpoint with real keys could deploy to real AWS). Check `aws sts get-caller-identity --endpoint-url http://localhost:4566` before `cdk deploy`. Do not use the company AWS profile in this spike's shell.

## 10. Report template (`reports/S1-report.md`)
```
# S1 Floci verification report
Date / session / host (arch, CPU, RAM, Docker version):
Floci image digest, version, licence, last release date:
## Verdict: GO | GO-WITH-FALLBACK (<name>) | NO-GO
## Checklist (ci-cd.md section 17)   item | PASS/FAIL/GAP | evidence | fallback
## Hypotheses H1..H13               id | measured | threshold | verdict
## Measurements table (section 6)
## Gaps matrix                      gap | fallback | test layer | owner doc
## Flake log (20 runs)              run | result | note
## Deviations / BLOCKED items
## Doc changes required (file, section, change)
## Upstream issues to file
## Teardown proof
```
