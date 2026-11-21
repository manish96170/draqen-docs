# S1 Floci verification report

Date: 2026-11-18 / session: Wave 0 subagent (S1 + S5, local only, no real AWS) / host: Apple Silicon Mac (aarch64), Docker 29.9.2 via colima (VZ, 4 CPU, 8 GiB, qemu-x86_64 binfmt registered in the VM), Go 1.27.1, Node v26.8.2, aws CLI v2, CDK 2.1148.1. The machine was shared with another spike's Postgres container (S8, up to 100% CPU at times), so latencies are upper-biased and the host is not the 2 vCPU / 7 GB CI runner.
Floci image: `floci/floci@sha256:a0fbf944d7f338cc0856f1ef83831ea749ff2be71956eb7a7fce08fc21458e19` (tag `latest` on 2026-11-18 = release **2.5.0**, native Quarkus build, arm64), licence MIT (GitHub API), last release 2026-11-15; releases 2.0.0 (2026-09-01), 2.1.0 (09-15), 2.2.0 (10-06), 2.3.0 (10-15), 2.4.0 (10-31), 2.5.0 (11-15): about one release every 2 weeks; 213 open issues; about 32k GitHub stars.
Pull size 74.8 MB compressed (README claims about 90 MB), on-disk 391 MB (containerd image store).

Safety: every command ran with `env.sh` (fake `test`/`test` credentials, `AWS_PROFILE` unset, `AWS_CONFIG_FILE=/dev/null`, `AWS_ENDPOINT_URL` set to the Floci port, `sts get-caller-identity` returned account `000000000000` before every deploy). The company AWS credentials on the machine were never used; nothing was created in any real account.

## Verdict: GO-WITH-FALLBACK (adopt Floci for CI stage 7 with tuned config; fallbacks for the documented gaps)

The strict H13 rule in the brief is **not met**: H4 fails on one explicit item (Lambda authorizer result caching for HTTP APIs is not implemented) and H6/H7 fail with default settings (they pass with two environment variables, no code patches). Checklist PASS count without partials is 9/18 (50%); PASS or PARTIAL is 17/18. Going strictly by the decision table the outcome would be "H13 fails -> `sam local`". I recommend overriding that for these reasons, which the integrator should confirm:
- Every FAIL is either a documented Floci setting (`FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS`, `FLOCI_SERVICES_SCHEDULER_TICK_INTERVAL_SECONDS`) or a feature that our design already routes elsewhere (authorizer caching: F01 says the authorizer annotates and never denies, caching is a latency optimisation verified in the nightly real-AWS smoke; Go streaming: use own 40-line streaming helper locally or test streaming nightly on AWS; SES inbound: POST MIME to `email-in`; pgvector/RDS Proxy: Postgres container via testcontainers, nightly AWS).
- The three load-bearing paths all work end to end on the pinned image: Go arm64 `provided.al2023` Lambda behind API Gateway v2 (p95 15 ms), SQS to worker with partial batch failure and DLQ (993 msg/s, zero loss once tuned), Scheduler targets (within 3.2 s with a 1 s tick), CDK bootstrap + deploy of the full stack in 51 s, plus WebSocket API with `postToConnection` (a real surprise for S2/S6).
- `sam local` has none of API Gateway v2 + SQS ESM + Scheduler + CDK-deploy in one place.
Set `FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS=5`, `FLOCI_SERVICES_SCHEDULER_TICK_INTERVAL_SECONDS=1` in the compose file, pin the digest, and list the gaps below as documented skips.

## Checklist (ci-cd.md section 17)
The file has 18 checklist lines (the brief says 19). Scoreboard: **PASS 9, PARTIAL 8, NOT TESTED 1 (of 18)**.

| # | Item | PASS/PARTIAL/FAIL | Evidence | Fallback |
|---|---|---|---|---|
| 1 | Pinned image; start time, idle memory, disk | PASS (note disk) | start (docker run to `/_floci/health` 200) median 0.90 s, max 2.14 s over 10 runs (includes colima `docker run` overhead); idle 23.7-25.5 MiB (`docker stats`); pull 74.8 MB; unpacked 391 MB (> the 300 MB threshold if read as unpacked, README's 90 MB is the pull size) | none needed |
| 2 | CDK deploy of the minimal stack with endpoint override | PARTIAL | `cdk bootstrap` 38 s, `cdk deploy` 12 s (Lambda arm64 Go, alias+version, HTTP API L1 with routes/CORS/stage, SQS+DLQ+ESM, S3+CORS, KMS key+alias, SSM param, Secrets Manager secret, LogGroup, Scheduler schedule, SES receipt rule, custom resource, outputs, SSM `valueForStringParameter`). Failure: `AWS::SES::ReceiptRuleSet` is not implemented (CFN creates a phantom id `RuleSet-xxxx` and the rule fails "Rule set does not exist"). Worked after creating the rule set outside CDK | create the receipt rule set with `aws ses create-receipt-rule-set` in the `dq up` script; stage 7 does not test inbound anyway |
| 3 | Lambda runs real arm64 Go `bootstrap`; arm64 and amd64 qemu; cold/warm; env; reserved concurrency | PASS | arm64: cold p50 268 ms, max 462 ms (8 fresh functions, image cached), warm p50 1.8 ms, p95 2.4 ms (100 invokes). amd64 binary (Floci uses the same arm64 base image, binfmt qemu in the VM executes x86_64): cold p50 402 ms, max 704 ms, warm p95 up to 17 ms. `STAGE` env visible. Reserved concurrency 1: second concurrent invoke returned `TooManyRequestsException` | none |
| 4 | API GW v2: routes, JWT authorizer, Lambda authorizer with caching, payload 2.0, CORS, body limits, headers | PARTIAL | `ANY /v1/{proxy+}` plus explicit routes (explicit wins), payload 2.0 (`version":"2.0"`), `X-Request-Id` echoed (handler-set), CORS preflight returns the configured origin/methods/headers/max-age and nothing for a disallowed origin. JWT authorizer works against a local JWKS issuer (valid 200 with claims; missing, garbage, expired, wrong audience all 401; JWKS fetched once). Lambda authorizer (simple response): allow 200, deny 403, missing identity source 401, context available at `requestContext.authorizer.lambda`; "annotate, never deny" mode (always `isAuthorized:true` plus `valid:"false"` context) works. **Caching not applied**: with `authorizerResultTtlInSeconds: 60`, 5 identical calls produced 5 authorizer invocations (docs implement caching for REST APIs only). Body limits: 7 MB POST accepted (AWS rejects above 6 MB Lambda sync payload) | cache behaviour and body-limit rejection covered in the nightly real-AWS smoke; unit-test the authorizer in process |
| 5 | Function URL `RESPONSE_STREAM` | PARTIAL | Works for a Node function (`streamifyResponse`) and for a Go function that speaks the streaming protocol without HTTP trailers (custom runtime loop): first chunk 4.8-10.5 ms, 20 chunks with gaps 489-511 ms, a 70 s stream delivered 70/70 chunks (70.28 s). **The official `aws-lambda-go/lambdaurl` streaming helper (v1.55.1) returns `200` with an empty body** (the function runs to completion; Floci's runtime API does not read the HTTP trailers Go's runtime sends). Client abort is **not** propagated: the function kept writing until its loop finished (log `FINISHED loop` 15 s after a 2 s abort, no write error) | for local use a ~40-line streaming helper (`spikes-work/S1/lambda/cmd/rawstream`); streaming correctness and abort covered nightly on AWS; this is the `stream` Function URL (pushTransport `sse`) only |
| 6 | SQS ESM: batch, partial batch response, visibility timeout, DLQ, 1k msg/s | PASS (tuned) | batch 10 with 2 failing: only the 2 reappear, receive count 2..5 about 5 s apart (queue visibility timeout 5), then both in the DLQ. **Default config processes only about 10-12 msg/s** (poll 1 s, one batch per poll, serial per ESM): 29,990 messages sent at 999/s, only 1,500 processed in 150 s. With `FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS=5`: 29,780 sent at 993 msg/s for 30 s, 29,780 processed (CloudWatch log sum), 0 errors, queue empty 1 s after the send ended. `MaximumConcurrency` is stored but not enforced (documented) | set the env var in compose |
| 7 | EventBridge Scheduler: one-time, rate/cron, +-5 s accuracy, target Lambda, flexible window, retries, timezone | PARTIAL | Default tick 10 s: `rate(1 minute)`, 38 fires in 40 min, lag vs scheduled time median 10.5 s, max 12.6 s (**FAIL +-5 s**), interval 59.5-72.1 s with +200 s cumulative drift (the next fire is computed from the last actual dispatch). `at()` 7.5 s late. Cron with `Europe/Berlin` fired at the right instant (11:05 Berlin = 10:05 UTC, 8.5 s late); DST-date behaviour not testable without clock control. With `...TICK_INTERVAL_SECONDS=1` (second instance): 22 fires, lag median 1.3 s, max 3.2 s (PASS), interval 58.1-61.3 s, cumulative drift +9 s; `at()` 0.3 s. Retry policy and DLQ work (missing target, `MaximumRetryAttempts=2`: DLQ got the materialised request with `RETRY_ATTEMPTS=2`, `ERROR_MESSAGE`). Deviations: the first `rate()` fire happens at creation (AWS waits one interval), the flexible window (`rate(5 minutes)`, 2 min window) produced no jitter | set 1 s tick; Scheduler timing/DST/flex jitter not claimed by tests; nightly AWS covers cron DST |
| 8 | SES send (capture) and inbound | PARTIAL | `aws ses send-email`, `aws sesv2 send-email` captured and listed at `GET /_aws/ses`. Inbound: receipt rule sets/rules are stored inertly ("Floci has no inbound-mail endpoint"); an S3 action rule was accepted and listed but nothing runs | POST MIME to `email-in` directly (brief fallback) |
| 9 | S3 presigned PUT/GET, CORS, checksum, multipart, event to Lambda | PASS | presigned PUT with signed `x-amz-checksum-sha256` 200, tampered body rejected 400, presigned GET returns the object, CORS preflight returns ACAO/ACAM, multipart 3 x 5 MiB completes (15 MiB), S3 ObjectCreated to Lambda: handler ran within 10 ms of the PUT (warm; a cold start adds about 0.3 s). Presigned/queue URLs use `FLOCI_BASE_URL` (port 4566) unless set | set `FLOCI_BASE_URL` when the host port differs |
| 10 | RDS Postgres via Floci (v16, pgvector) vs testcontainers | PARTIAL | `create-db-instance` runs a real `postgres:16-alpine` container, endpoint `172.17.0.2:7001` (a Floci TCP relay, only reachable on the Docker network unless 7001-7099 are published), 89.6 s to `available` on first use (image pull included). Lambda reached it. **No pgvector** (`CREATE EXTENSION vector` fails; uuid-ossp, pg_trgm, pgcrypto, btree_gin, ltree present). Lambda to a plain `pgvector/pgvector:pg16` container via `host.docker.internal:<port>` works (pgx pool, `select version()`) | **Decision: testcontainers (pgvector/pgvector:pg16) for the DB regardless**, as the checklist already assumed; do not use Floci RDS |
| 11 | Lambda in VPC with RDS reachable; RDS Proxy | PARTIAL | Function with `VpcConfig` (ec2 vpc + subnet + SG created in Floci) accepted and reached the RDS container (no network isolation, just metadata). `CreateDBProxy` (2 subnets) returns `available` with an endpoint; docs: control plane only, the TCP relay does not implement pooling/pinning, no distinct proxy endpoint | RDS Proxy behaviour (pinning, S4) tested only on real AWS |
| 12 | CodeDeploy/aliases | PARTIAL | Weighted alias routing works (`AdditionalVersionWeights {"2":0.5}`: 21 vs 19 executions over 40 invokes). `aws deploy` application/group/deployment (Lambda, `LambdaCanary10Percent30Minutes`) accepted; deployment shows `Succeeded` within seconds and the alias is flipped to the new version with no canary stepping, no hooks, no alarm rollback | canary and rollback only in staging AWS |
| 13 | CloudFormation features used by CDK | PASS | custom resource (Go provider, cfn response PUT to the pre-signed URL: output `CustomGreeting=hi`), `AWS::Lambda::Version/Alias`, outputs, SSM parameter reference, stack update (env var change) in 12 s, delete-stack. Exception: SES ReceiptRuleSet (row 2) | |
| 14 | Persistence modes, reset speed, parallel isolation | PASS | `POST /_floci/state/reset` 0.77 s and empties Lambda/S3/SQS/IAM (but 5 spawned Lambda containers stayed running: leak, clean them); `docker restart` to healthy 1.24 s (memory mode loses state). `FLOCI_STORAGE_MODE=persistent` with a volume kept S3 bucket, SQS queue and SSM parameter across a restart. Two stacks with prefixes `""` and `b-` on one instance: 100 interleaved operations (S3 puts, API calls through each stack), 0 cross-talk; a second instance on its own port ran concurrently with no interference | |
| 15 | Testcontainers Go module status | NOT TESTED | README table: Java 1.14.0, Node 0.1.0, Python 0.1.1, .NET, **Go "In progress"** (repo `floci-io/testcontainers-floci-go`). Not tried: generic container with a wait strategy on `/_floci/health` (works the same as the `docker run` loop used here) | `testcontainers-go` generic container, wait for HTTP 200 on `/_floci/health` |
| 16 | Resource limits: stack up < 60 s, memory < 1.5 GB | PASS (local) | `dq up` equivalent: Floci 1 s + CDK bootstrap 38 s + deploy 12 s = **51 s**; CLI deploy path 18-57 s (host contention); memory of Floci plus 7 Lambda containers about 110 MiB (docker stats at idle). Not run on a 2 vCPU/7 GB runner | cache the bootstrap (persistent volume) to save 38 s |
| 17 | Gaps matrix | PASS | below | |
| 18 | Licence and cadence; digest pin | PASS | MIT; 2.5.0 on 2026-11-15; 6 releases in 11 weeks; digest above | |

## Hypotheses H1..H13
| id | measured | threshold | verdict |
|---|---|---|---|
| H1 start / idle / image | median 0.90 s (max 2.14 s) / 24-25 MiB / 74.8 MB pull, 391 MB unpacked | <= 2 s / <= 150 MB / <= 300 MB | PASS on start (median) and memory; image PASS by pull size, FAIL by unpacked size (threshold ambiguous) |
| H2 `dq up` equivalent / memory | 51 s (CDK) or 18-57 s (CLI) / about 110 MiB | <= 90 s / <= 1.5 GB | PASS (not on a 2 vCPU runner) |
| H3 Go arm64 Lambda | cold p50 268 ms (max 462), warm p95 2.4 ms; amd64-qemu cold p50 402 ms (max 704), warm p95 <= 17 ms; env ok; reserved concurrency throttles | cold <= 2 s, warm <= 50 ms | PASS |
| H4 API GW v2 | health p95 **15.0 ms** (p50 4.2, p99 47.2, 500 calls, c=5, warm-up 20 excluded, 0 failures); routes, payload 2.0, CORS, JWT, request id ok; **Lambda authorizer 60 s cache not honoured** | cache must skip the second call; p95 <= 100 ms | **FAIL** (cache), rest PASS |
| H5 streaming | first chunk 4.8 ms, 20 chunks, gaps 489-511 ms, 70 s survived (custom runtime/Node); Go `lambdaurl` empty body; abort not observed | first chunk <= 500 ms, >= 10 chunks, >= 60 s, abort observed | PARTIAL (FAIL for abort and for the official Go helper) |
| H6 SQS ESM | partial batch, visibility, DLQ ok; 993 msg/s zero loss tuned; **about 10 msg/s default** | >= 1000 msg/s (993 achieved: the generator tick, not Floci, limited it; queue drained within 1 s) | PASS tuned, FAIL default |
| H7 Scheduler | tick 10 s: lag max 12.6 s, drift 200 s/38 fires; tick 1 s: lag max 3.2 s over 22 fires; retries ok | +-5 s over 30 fires | PASS tuned (22 fires, below the 30 asked for), FAIL default |
| H8 SES | send captured; inbound unsupported | outbound captured; inbound or documented gap | PASS (documented gap) |
| H9 S3 | presign PUT/GET + checksum + CORS, multipart 3 parts, event within 10 ms | event <= 5 s | PASS |
| H10 CDK | bootstrap + deploy ok, custom resource, alias, outputs, SSM ref; SES RuleSet gap | succeeds | PASS (with one workaround) |
| H11 reset / isolation | 0.77 s reset; 100 interleaved ops, 0 errors | <= 3 s; no interference | PASS |
| H12 flake | 0 failures in 20 runs | <= 1 failure in 20 | PASS (0/20 = 0% flake; local host, not a CI runner) |
| H13 adoption rule | 9 PASS / 18 (50%); PASS+PARTIAL 17/18; H4 FAIL, H6 and H7 pass only when tuned | >= 80% PASS and H3, H4, H6, H7 PASS | **Not met under the strict reading**; recommendation above |

Informational: Lambda in VPC accepted; RDS Proxy control-plane only; WebSocket API: supported (see below); Cognito not tested; KMS, SSM, Secrets Manager, CloudWatch Logs below.

### Other capabilities checked
| Capability | Result | Evidence |
|---|---|---|
| API Gateway v2 **WebSocket** (S2/S6) | Supported with one URL surprise | `$connect`/`$disconnect`/`$default`/custom route (route selection `$request.body.action`), Lambda proxy integration. Documented path form `ws://host/ws/{apiId}/{stage}` returned **403**; the host form `ws://{apiId}.execute-api.localhost.floci.io:{port}/{stage}` (resolves to 127.0.0.1) works. Client message to Lambda to `PostToConnection` echo 112 ms (cold function); `@connections` POST from outside to the client 17.6 ms; GetConnection ok; DeleteConnection closes the client with 1000; PostToConnection to a deleted connection returns 410 Gone. Lambda gets `AWS_ENDPOINT_URL` injected |
| KMS | Supported | create key + alias, encrypt/decrypt round trip, generate-data-key, RSA sign |
| SSM | Supported | String and SecureString (`--with-decryption`), get-parameters-by-path |
| Secrets Manager | Supported | create, get, put new version (2 versions listed) |
| CloudWatch Logs | Supported | Lambda log groups created, `filter-log-events` with patterns, retention policy |
| Cognito | Not tested | out of scope of the brief (Firebase JWKS is our IdP) |
| Lambda container image Lambdas | Not tested | |

## Measurements table (section 6)
| Metric | Host arm64 | Host amd64 (qemu binfmt) | Claim | Threshold | Result |
|---|---|---|---|---|---|
| Container start (median/max of 10) | 0.90 s / 2.14 s | not run (image is arm64 only) | 24 ms (process only) | <= 2 s | PASS (median) |
| Idle RSS | 23.7-25.5 MiB | | 13 MiB | <= 150 MB | PASS |
| Image size | 74.8 MB pull / 391 MB unpacked | | 90 MB | <= 300 MB | PASS / FAIL (see H1) |
| `dq up` equivalent total | 51 s (CDK) / 18-57 s (CLI) | | | <= 90 s | PASS |
| Peak memory full stack | about 110 MiB idle | | | <= 1.5 GB | PASS (invocation peaks not captured) |
| Lambda cold / warm p95 | 268 ms / 2.4 ms | 402 ms / <= 17 ms | | <= 2 s / <= 50 ms | PASS |
| `/v1/health` p95 (500 calls) | 15.0 ms | | | <= 100 ms | PASS |
| SQS msg/s, loss | 993 (tuned), 0 loss; about 10 default | | | >= 1000, 0 | PASS tuned (generator-limited), FAIL default |
| Scheduler accuracy (p95, max abs error) | tick 10 s: max 12.6 s; tick 1 s: max 3.2 s | | | <= 5 s | FAIL default / PASS tuned |
| Stream first chunk / chunk count | 4.8 ms / 20 (and 70 over 70 s) | | | <= 500 ms / >= 10 | PASS (custom runtime; official Go helper FAIL) |
| Reset time | 0.77 s (restart 1.24 s) | | | <= 3 s | PASS |
| 20-run loop: failures | 0 failures in 20 runs | | | <= 1 | PASS (0/20 = 0% flake; local host, not a CI runner) |
Checklist scoreboard: PASS 9, PARTIAL 8, NOT TESTED 1 of 18 (50% PASS, 94% PASS or PARTIAL). Raw data: `spikes-work/S1/results/` (`s1-results.csv`, `h1-start.csv`, `h6.log` default-config SQS run, `h6-b.log` tuned run, `sched-A-fires.txt` / `sched-B-fires.txt`, `cdk-outputs.json`, `flake-loop.log`, `ci-test-*.log`). Percentiles are exact order statistics of the sample listed (no interpolation); warm-up requests are excluded and said so.

## Gaps matrix
| Gap | Fallback | Test layer that covers it | Owner doc |
|---|---|---|---|
| Lambda authorizer result cache (HTTP API v2) not implemented | unit-test the authorizer in process; verify cache TTL on AWS | nightly real-AWS smoke (`ci` account), `integration (AWS)` | F01, `testing-strategy.md` D-test-9 |
| 6 MB Lambda payload limit and API GW body limits not enforced | `httptest` unit test of the router body cap | unit + nightly AWS | F00 |
| Function URL streaming: Go `lambdaurl` unusable, client abort not propagated | local streaming helper; keep `stream` function on `provided.al2023` custom loop in dev-local, official helper in prod | nightly AWS for the real helper and abort | F17, F27 (I22) |
| SES inbound (receipt rules inert) | POST raw MIME to `email-in` | integration (Floci) for parser; nightly AWS or manual for SES to S3 | F10/F27 |
| CFN `AWS::SES::ReceiptRuleSet` unsupported | create the rule set in `dq up` | | F27 |
| SQS ESM default poll 1 s, serial per ESM, `MaximumConcurrency` ignored | env `FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS=5` in compose; no concurrency-limit tests | concurrency caps on AWS | F27 compose |
| Scheduler default tick 10 s; rate drift; first fire at create; flexible window ignored; DST untestable | tick 1 s; assert +-5 s only with that setting; do not assert exact next fire | cron/DST/flex on AWS | F00, F27 |
| RDS: no pgvector; RDS Proxy no data plane | testcontainers `pgvector/pgvector:pg16`; Proxy only on AWS (S4) | integration (testcontainers) | ADR-011 section 6 |
| CodeDeploy gradual shifting/hooks/alarms not emulated | staging AWS canary | staging | F27 |
| `state/reset` leaves Lambda containers running | `docker rm` containers with the label/namespace in teardown (`FLOCI_DOCKER_RESOURCE_NAMESPACE`) | | CI scripts |
| URLs (queue URL, presign, function URL host) embed `FLOCI_BASE_URL` | set to the mapped port | | compose |
| WebSocket path-form URL 403 | use the execute-api host form (`*.localhost.floci.io` resolves to 127.0.0.1) | | S2/S6 harness |
| Go testcontainers module "in progress" | generic container + HTTP wait | | |

## Flake log (20 runs)
`run-ci.sh` = start Floci (own port 45664, namespace `dqci`, tuned env) + `aws` CLI deploy of the stack (7 Lambdas, SQS+DLQ+ESM, S3, HTTP API, 4 routes) + Go test (`TestCISmoke`: 50 API calls with request-id check, S3 presigned PUT, SQS partial-batch to DLQ, one-time schedule fired by Floci within 25 s, DLQ holds exactly the 2 failing messages) + teardown. Host: this Mac (not a CI runner), other spikes running concurrently. The loop process was killed once after run 5 (cause unknown, not a test failure); it was killed after runs 5 and 10 (cause unknown, probably the tool harness reaping detached children) and restarted each time at the next run, so the 20 runs are three consecutive series with the same configuration.

| run | result | Floci start s | deploy s | test s | note |
|---|---|---|---|---|---|
| 1 | OK | 1.9 | 56.8 | 34.7 |  |
| 2 | OK | 1.1 | 43.1 | 32.4 |  |
| 3 | OK | 0.5 | 21.1 | 28.7 |  |
| 4 | OK | 0.3 | 18.2 | 30.5 |  |
| 5 | OK | 0.5 | 23.5 | 30.5 |  |
| 6 | OK | 1.4 | 44.3 | 31.2 | series restarted here (loop process killed) |
| 7 | OK | 0.4 | 24.3 | 31.4 |  |
| 8 | OK | 0.4 | 19.6 | 31.5 |  |
| 9 | OK | 0.7 | 28.6 | 30.8 |  |
| 10 | OK | 0.6 | 23.1 | 32.7 |  |
| 11 | OK | 1.1 | 24.0 | 29.8 | series restarted here (loop process killed) |
| 12 | OK | 0.4 | 18.2 | 30.5 |  |
| 13 | OK | 0.4 | 16.4 | 29.3 |  |
| 14 | OK | 0.4 | 17.5 | 29.0 |  |
| 15 | OK | 0.4 | 17.6 | 29.8 |  |
| 16 | OK | 0.3 | 16.6 | 30.2 |  |
| 17 | OK | 0.4 | 17.4 | 30.2 |  |
| 18 | OK | 0.4 | 16.8 | 30.2 |  |
| 19 | OK | 0.4 | 17.0 | 29.4 |  |
| 20 | OK | 0.4 | 18.6 | 30.2 |  |

## Deviations / BLOCKED items
- Work dir `spikes-work/S1` (instructed) instead of `spikes-code/S1`; no GitHub-Actions run (local loop counts, host stated above).
- Port 45661 (instructed) instead of 4566; second instance on 45662, CI loop on 45664, persistence test 45666 (all removed).
- Not measured: Floci behaviour on a 2 vCPU/7 GB runner; amd64 *host* (only amd64 binary under qemu binfmt on the arm64 host; Floci does not select an amd64 base image); Cognito; Lambda container images; Scheduler over 30 minutes at 1 s tick (22 fires, 21 minutes, not 30); real-AWS comparison skipped by design (no AWS).
- The "authorizer annotates, never denies" design (F01) was tested as an authorizer that always returns `isAuthorized:true` with context; behaviour is as in AWS.
- The checklist in `ci-cd.md` has 18 lines, not 19.
- H1 start time is measured through `docker run` and polling at 20 ms in colima, not the 24 ms process start of the claim.
- Scheduler first run measured only about 40 minutes; the default-config 30-fire requirement is met (38 fires), the tuned one has 22.

## Doc changes required (file, section, change) — not applied
1. `adr/011-serverless-architecture.md` section 6 ("Phase 0 spike must verify"): replace by the verified facts: Go arm64 Lambda, API GW v2 JWT/Lambda authorizer, SQS ESM, Scheduler, S3, KMS/SSM/Secrets, CDK bootstrap+deploy, WebSocket API work; Lambda authorizer cache, Function URL abort/Go `lambdaurl`, SES inbound, RDS pgvector/Proxy, CodeDeploy canary do not; DB for integration tests = testcontainers pgvector, not Floci RDS. Add the two required env vars and `FLOCI_BASE_URL`.
2. `ci-cd.md` section 3 / 13 / 17 / 18 Spike A: stage 7 uses Floci pinned by digest with `FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS=5`, `FLOCI_SERVICES_SCHEDULER_TICK_INTERVAL_SECONDS=1`, `FLOCI_DOCKER_RESOURCE_NAMESPACE=dqci`; budget about 1 min for start+deploy plus 30 s tests; list gaps as documented skips and the nightly real-AWS smoke contents (authorizer cache, payload limits, streaming helper and abort, SES inbound, RDS Proxy, CodeDeploy canary, cron DST); fix "all 19 lines" to 18.
3. `features/F27` I22 (Floci stack): add the compose snippet with digest `sha256:a0fbf944...e19`, create the SES rule set outside CDK, teardown must remove Lambda containers (reset leaves them), cache the CDK bootstrap in a volume; I15 collab WebSocket route and I35 hybrid push: WebSocket API available locally via the execute-api host URL.
4. `features/F00` `dq up`: `dq up` equals start + `cdk bootstrap` + `cdk deploy` + `ses create-receipt-rule-set` (51 s measured); DB via testcontainers; `U30` Floci e2e confirmed; `U26` as above.
5. `testing-strategy.md` line 25 / D-test-9: choose "small dedicated ci account" option, scope listed in doc change 2; Go testcontainers: generic container.
6. `features/F01` (auth): note Floci does not cache Lambda authorizer results, so no test may depend on "second call does not invoke the authorizer" locally.
7. `features/F17` streaming (`stream` function): use a custom runtime streaming loop locally; do not use `aws-lambda-go/lambdaurl` in `dev-local`; abort handling untestable locally.
8. `98-decisions-register.md` (integrator): record "Floci adopted with tuned config, GO-WITH-FALLBACK (H13 strict reading not met: H4 authorizer cache)".
9. `docs/spikes/floci.md` pointer (created, one line).

## Upstream issues to file (floci-io/floci)
1. `aws-lambda-go/lambdaurl` (streaming with HTTP trailers) answers an empty 200 on RESPONSE_STREAM function URLs; the same protocol without trailers works.
2. HTTP API v2 Lambda authorizer `authorizerResultTtlInSeconds` is ignored (REST only).
3. SQS event source mapping: default poll interval gives about 10 msg/s with batch 10; consider immediate re-poll when a batch was full, and parallel batches up to `MaximumConcurrency`.
4. Scheduler: `rate()` next fire computed from last actual dispatch (cumulative drift), first `rate()` fire at creation, flexible time window ignored, default 10 s tick (lag up to 12.6 s measured).
5. Docs say `ws://localhost:4566/ws/{apiId}/{stage}`; it returns 403 in 2.5.0 (execute-api host form works).
6. CloudFormation `AWS::SES::ReceiptRuleSet`: unsupported but reported as created (phantom id).
7. Streaming Function URL: client disconnect not propagated to the handler.
8. `POST /_floci/state/reset` leaves Lambda containers running.
9. Lambda payload limit (6 MB) not enforced via API Gateway.
10. Lambda container image for `x86_64` functions is the arm64 image (works only with binfmt emulation); document it.

## Teardown proof
Containers started by the spike (`draqen-s1-floci`, `draqen-s1-floci-b`, `draqen-s1-ci`, `draqen-s1-pg`, `draqen-s1-pers`, `draqen-s1-h1`, all `floci-aws-*` Lambda/RDS/ECR containers spawned by Floci, volume `draqen-s1-vol`) were removed at the end; `docker ps -a` shows only the other spikes' containers (`draqen-s8-pg` etc., untouched). `cdk.out` deleted. No AWS resources were created (all calls went to the local endpoint with fake credentials; no tag query applies).
