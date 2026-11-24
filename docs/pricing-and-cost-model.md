# Pricing and cost model (proposal, Nov 20 2026)

Status: **PROPOSAL for the owner**. Nothing here is a decision except where it quotes a decided document. Author: cost/pricing subagent. All numbers are USD per month unless stated. Machine-readable scenarios: `pricing-model.csv` (same folder). A small Python model (not committed) produced every table; formulas are in section 7 so the numbers can be recomputed in a spreadsheet.

**Owner decisions of Nov 20 reflected in this version.** (1) **Neon is the default database in all environments including production** (`dbAccess=neon`); RDS direct and RDS Proxy remain selectable and are kept as comparison rows. Tenancy default is pooled; AWS Lambda is the launch target. **No Neon project or API key exists yet**, so every Neon number below that is not a published list price (CU sizing, wake latency, pooler capacity, burst behaviour) is **UNMEASURED** until spike S4 (Neon arm) and S8 H14 run. (2) **Seat policy: "everyone counts" (P0) is the chosen policy**; section 5.5 quantifies its risk and lists the alternatives, which are switchable through the `seat_policy` plan setting without code changes.

**Verification convention.** `V` = read on a public page or AWS documentation search on **Nov 20 2026** (fetch date). `V3` = read on a third-party page dated Nov 19 2026. `D` = derived from a `V` figure. `U` = **UNVERIFIED** (remembered or taken from the Draqen docs, which themselves mark it unverified). Websearch was unavailable, so only URLs fetched directly are `V`.

## 0. Headline

| Question | Answer |
|---|---|
| Smallest viable floor for ONE company (Neon Launch 0.25 CU always awake, no VPC, no NAT, no RDS) | **~USD 20.8 / month idle** (compute 19.34 + storage 0.90 + zone 0.50). Previous default RDS `db.t4g.micro` public: 18.1 (comparison row, `dbAccess=rds`) |
| Dev team, dedicated deployment (Neon Launch), 10 / 30 / 50 / 100 users | **22.1 / 25.0 / 35.4 / 44.0** (RDS: 19.5 / 22.0 / 36.2 / 42.4) |
| Dev team, pooled (Neon Scale, 50 companies share one project) | **2.9 / 5.4 / 8.6 / 14.9** per company (C=200: 2.2 / 4.7 / 7.6 / 14.1; Neon Launch C=50: 2.3 / 4.8 / 7.6 / 13.9) |
| Support company, 10 / 30 / 50 / 100 agents, dedicated (customers cost ~0) | **24.8 / 33.2 / 49.0 / 71.0**; pooled C=50 (Scale): **5.6 / 13.5 / 22.2 / 41.9** |
| Variable cost | ~USD 0.125 per dev user-month at 5 s polling (0.30 at 1 s, 0.10 at 10 s); ~USD 1.81 per 1,000 tickets; USD 0.16 per 1,000 emails; ~USD 0.00002 per idle customer account |
| What one account's always-free quota covers | Lambda's 1 M free requests are used up by **~22 dev users or ~10 support agents at 5 s polling** (about two 10-user companies). Free quotas are a rounding error; the Neon compute floor is the real standing cost |
| Gross margin at proposed prices | infra margin 89 to 96 % pooled, 69 to 93 % dedicated (card fee 2.9 % + 0.30 included, U), before support labour |
| **Seat policy** | **Chosen (owner, Nov 20): everyone counts (P0).** It makes a support company with 5 customers per agent **4.5x** the price of Jira Service Management and with 20 per agent **15.6x** (all customers logged in). The risk is accepted knowingly; the alternatives (P1 internal only, P2 internal + guests + customer packs, P3 weighted) stay available through the `seat_policy` plan setting with no code change (section 5.5) |

## 1. Method, assumptions and unit prices

### 1.1 Unit prices used (us-east-1 / us-east-2 / us-west-2 list; same for these services per F27, U)
| Item | Price used | Status |
|---|---|---|
| Lambda requests | 0.20 per M; free 1 M / month always | V (AWS docs search, Lambda "always free ... Free and Paid plan") |
| Lambda duration arm64 | 0.0000133334 per GB-s (x86 is 0.00001667, V; arm is 20 % lower, V from the Graviton2 post); free 400,000 GB-s | D |
| API Gateway HTTP API | 1.00 per M (first 300 M), metered in 512 KB steps; free 1 M calls **only for 12 months** | V |
| API Gateway REST API | 3.50 per M (3x; do not use) | V |
| RDS PostgreSQL `db.t4g.micro` single-AZ | 0.016 per hour = 11.68 / month | V3 (Vantage, region not stated, updated 11/19/2026) |
| `db.t4g.small` / `medium` / `large` | 0.032 / 0.065 / 0.129 per hour (doubling rule; small matches F27) | U |
| RDS gp3 storage | 0.115 per GB-month, minimum 20 GiB (min size is V from RDS docs: "20 GiB to 64 TiB") | price U |
| Public IPv4 address (also RDS public) | 0.005 per hour = 3.65 / month | V |
| Route 53 hosted zone | 0.50 | V |
| SES (new accounts, Essentials plan from Jul 21 2026) | **0.16 per 1,000 emails**, outbound per recipient and inbound via Mail Manager; older à-la-carte 0.10 (F27, U); free 3,000 message charges/month for first 12 months | V (SES pricing page via docs search) |
| SQS | free 1 M requests/month always (V); 0.40 per M after (U, F27 implies it) | mixed |
| EventBridge Scheduler | free 14 M invocations/month, then 1.00 per M | V |
| SNS | free 1 M publishes always | V |
| CloudWatch Logs | 0.50 per GB ingested (Lambda logs first 10 TB tier); free 5 GB/month; 10 alarms and 10 custom metrics free | V |
| S3 | 0.023 per GB-month (U); free 5 GB / 20k GET / 2k PUT (12-month or credit, not always-free, see 3.1) | U / V |
| Data transfer out to internet | 0.09 per GB (U); **100 GB/month free aggregated across services** | V |
| CloudFront | 1 TB + 10 M requests + 2 M functions free every month; beyond 10 M requests about 1.00 per M (U) | V / U |
| KMS | AWS-managed keys free; customer key 1.00 per month (U); 20,000 requests/month free | V (free tier) / U |
| WAF | 5.00 web ACL + 1.00 per rule + 0.60 per M requests | V |
| Secrets Manager | 0.40 per secret per month (we use SSM, free) | V |
| Neon (V, neon.com/pricing 'last updated 2026-11-04' and docs/introduction/plans 'last updated 2026-11-12', fetched Nov 20 2026) | Free: 100 projects, 100 CU-h and 1 GB per project, suspend after 5 min (cannot be disabled), 10 branches, 6 h history. **Launch**: 0.106 per CU-hour, 0.35 per GB-month storage, 0.20 per GB-month instant-restore history (up to 7 days), 0.09 per GB-month snapshots, 100 projects, 10 branches per project (extra 1.50 per branch-month), 500 GB public transfer per project then 0.10 per GB. **Scale**: 0.222 per CU-hour, same storage, history up to 30 days, 1,000 projects, 25 branches, IP Allow, Private Networking (PrivateLink, 0.01 per GB both ways), SOC 2, HIPAA, uptime SLA. No monthly minimum and no per-project fee on paid plans; invoices under 0.50 are not collected. 1 CU = ~4 GB RAM; autoscaling up to 16 CU | V |
| Card fees (Stripe) | 2.9 % + 0.30 | U |

### 1.2 What the "smallest viable architecture" is
Lambda arm64 `api` (512 MB) + `worker-events` + `worker-jobs` + `scheduler` + `email-in`, HTTP API with a regional custom domain (API is **not** fronted by CloudFront, section 6 risk R4), SQS, EventBridge Scheduler, SES, S3, SSM Parameter Store, AWS-managed KMS keys, CloudWatch at `observability.level=minimal`, **no NAT, no RDS Proxy, no VPC endpoints, no WAF (optional line), push off, collab off, lock mode**. **Postgres: Neon (owner decision, Nov 20), reached over the public pooled endpoint (`-pooler` host, TLS, strong credentials) from Lambda outside any VPC**, so there is no NAT, no VPC endpoint, no public IPv4 and no RDS. Variants kept for comparison and for deployments that need them: (a) RDS `db.t4g.micro` / `small` single-AZ publicly addressable (`dbAccess=rds`, the previous default; F27 10.1 rates this posture weakest); (b) VPC + NAT instance + RDS or RDS Proxy; (c) Neon Scale with PrivateLink (hardened profile, Lambda in a VPC); (d) one pooled Neon project shared by many companies (default hosted shape).

### 1.3 Workload assumptions (all U; from F27 15, jobs-and-schedulers 9, S2b)
- **Dev team** (internal users only): 60 % daily active, 4 h/day, 22 days, tab visible 70 %, hidden tabs poll every 60 s. At 5 s one named user makes ~27,600 visible polls plus ~1,000 hidden polls per month (F27 6.7a: 5.5 M polls for 120 daily actives, which matches). Non-poll API 15,000 requests per user-month (F27: ~3 M per 200 users), worker invocations 3,500 per user-month (jobs 9.2: ~0.69 M per 200 users), SQS 15,000 requests per user-month (F27: 3 M per 200 users), emails 100 out and 5 in per user-month (F27: 20,000 out and 1,000 in per 200 users), S3 0.5 GB per user (F27: 100 GB per 200 users), ~500 issues/week at 200 users scaled proportionally. Scheduler: 60,000 invocations per deployment per month (jobs 9.2, independent of users) plus 750 per workspace.
- **Support company**: agents 90 % daily active, 6 h/day, visible 80 % (68,400 visible polls per agent-month at 5 s); **150 tickets per agent-month**; per ticket 46 API requests (40 agent + 6 customer), 48 worker invocations (about 15 mutations x 1.6 events x 3 topics / batch 1.5), 216 SQS requests, 2.5 inbound and 5 outbound emails (acknowledgement, replies, status notifications, internal notifications), 1 MB attachments (six-month average stock), 72 customer polls at 5 s (two 3-minute portal visits). SLA ticks are part of the fixed scheduler load. Customers add only 10 API requests per account-month plus their tickets, so **customer count barely changes cost** (table 2.4); only tickets, emails and agents do.
- Lambda billing profile: poll 20 ms, other API 60 ms, worker 150 ms, all 512 MB. Logs 0.45 KB per request (F27: 5 GB per 11 M requests).
- Poll default 5 s, push off, collab off, lock mode, no WAF, no CloudFront for API. Prices exclude taxes, domain registration (~USD 12/year, U), CI, support plan, Bedrock/AI, DR region (F27 15 variants).

## 2. Our real cost to run ONE company

### 2.1 Fixed floor (what costs money when idle) with Neon as the default database
Owner decision (Nov 20): **Neon is the default database (`dbAccess=neon`)** in every environment; RDS and RDS Proxy stay selectable. There is **no VPC, no NAT, no public IPv4 and no RDS instance** in the default stack. Neon has **no monthly plan fee and no per-project fee** (V: "no monthly minimum and no per-project fee", neon.com/pricing, last updated 2026-11-04): the floor is compute that is awake plus stored data.
| Line | USD/month | Switch |
|---|---:|---|
| Neon Launch compute 0.25 CU always awake (182.5 CU-h x 0.106) | 19.34 | V rates. **Always awake**, because the 1-minute scheduler tick wakes a scale-to-zero compute (jobs-and-schedulers 9.3); Free plan caps at 100 CU-h per project, so Free is demo-only |
| Neon storage 2 GB x 0.35 + instant-restore history 1 GB x 0.20 | 0.90 | V rates |
| Route 53 zone | 0.50 | `domain: null` |
| Lambda, HTTP API, SQS, SES, SNS, Scheduler, S3 (empty), CloudWatch (<=10 alarms) | 0.00 | per use, free allowances |
| **Floor, dedicated deployment, 0.25 CU** | **20.75** | previous RDS `db.t4g.micro` floor 18.13 (11.68 + 2.30 + IPv4 3.65 + zone 0.50) |
| Same with working-hours peak at 0.5 CU (50+ users; +264 h x 0.25 CU) | **29.09** | previous RDS `db.t4g.small` floor 29.81 |
| Idle-aware ticks (tick Lambda skips the database when nothing is due; **option D-PRC-10, not built**) | ~8.4 for a 10-user company (66 CU-h x 0.106 + 0.90 + 0.50) | would let Launch compute scale to zero outside working hours |
| Neon Free (100 CU-h, 1 GB per project, suspend after 5 min, cannot be disabled) | 0.00 | **demo/trial and dev only**: staging with 15-minute ticks uses ~61 CU-h, but 1 GB is too small for a realistic seed |
| Neon Scale instead of Launch (SLA, SOC 2, IP Allow, Private Networking, 30-day history): compute x 2.09 | 20.75 -> 41.9 | V (0.222 vs 0.106 per CU-hour) |
| Private Networking (AWS PrivateLink; Scale only; hardened profile) | + ~15 interface endpoint (2 AZ x 0.01/h, **U**) + ~8 NAT instance, + 0.01 per GB on Neon | requires Lambda in a VPC (`networkMode: vpc-privatelink`); not default |
| Optional WAF | +9.00 + 0.60 per M requests (polls included) | `waf: false` |
| Customer-managed KMS (3 keys) | +3.00 | `kmsMode: aws-managed` |
| F27 production-grade floor for **our own hosted prod** on Neon Scale (0.25 to 2 CU autoscaling, average 0.4 CU, U) + CMKs + WAF + 20 alarms, no VPC | ~126 (all environments ~140; standard DR ~152; warm standby ~200), all U (F27 15) | previous RDS-based prod ~93 (all environments ~103) |
| **RDS comparison** (selectable `dbAccess=rds`): micro public 18.13, small 29.81, small plus NAT instance in a VPC ~42 | | RDS auto-restarts a stopped instance after 7 days (U), cannot scale to zero |

### 2.2 Dev team, ONE dedicated deployment (internal users only)
Itemised, list prices, no free quota (conservative). Requests per month: 0.52 M | 1.44 M | 2.36 M | 4.67 M. Database on **Neon Launch** (dedicated deployments); Neon prices V (neon.com/pricing, fetched Nov 20 2026), CU sizing and data size U (S4 pending).
| Item (USD/month) | dev 10 | dev 30 | dev 50 | dev 100 |
|---|---:|---:|---:|---:|
| Neon Launch compute (0.25 CU always on; 0.5 CU peak above 30) | 19.34 | 19.34 | 26.34 | 26.34 |
| Neon storage + instant-restore history (0.1 GB per user, min 2 GB) | 0.90 | 1.35 | 2.25 | 4.50 |
| Route 53 zone | 0.50 | 0.50 | 0.50 | 0.50 |
| **Fixed floor** | 20.75 | 21.20 | 29.09 | 31.34 |
| Lambda requests + GB-s | 0.30 | 0.74 | 1.19 | 2.31 |
| HTTP API | 0.43 | 1.28 | 2.13 | 4.26 |
| SQS | 0.06 | 0.18 | 0.30 | 0.60 |
| SES (out + in) | 0.17 | 0.50 | 0.84 | 1.68 |
| S3 storage | 0.12 | 0.34 | 0.57 | 1.15 |
| CloudWatch logs (minimal) | 0.12 | 0.32 | 0.53 | 1.05 |
| Data transfer out | 0.16 | 0.47 | 0.78 | 1.56 |
| Neon public network transfer (500 GB per project included) | 0.00 | 0.00 | 0.00 | 0.00 |
| **Variable** | 1.34 | 3.84 | 6.35 | 12.61 |
| **Total, Neon Launch (default)** | 22.08 | 25.04 | 35.44 | 43.95 |
| Same on Neon Scale | 43.25 | 46.21 | 64.27 | 72.78 |
| RDS comparison (`dbAccess=rds`, previous default; public RDS, no VPC) | 19.47 | 21.97 | 36.16 | 42.42 |

Always-free allowances (Lambda, SQS, logs, 100 GB transfer) reduce these totals by only 0.63 / 1.63 / 2.53 / 4.59 USD and only if the deployment is alone in the account. Neon Launch is 0.7 to 3.1 dearer than the RDS line at 10, 30 and 100 users and 0.7 cheaper at 50 users (compute follows the tier).

### 2.3 Support company, ONE dedicated deployment
Agents + customers, 150 tickets per agent-month, k = 20 customers per agent (almost identical for every k, see 2.4). Tickets per month: 1,500 | 4,500 | 7,500 | 15,000. Emails (in + out): 11,250 | 33,750 | 56,250 | 112,500. Database on **Neon Launch**.
| Item (USD/month) | agents 10 | agents 30 | agents 50 | agents 100 |
|---|---:|---:|---:|---:|
| Neon Launch compute (0.25 CU always on; 0.5 CU peak above 30) | 19.34 | 19.34 | 26.34 | 26.34 |
| Neon storage + instant-restore history (0.1 GB per user, min 2 GB) | 0.90 | 1.35 | 2.25 | 4.50 |
| Route 53 zone | 0.50 | 0.50 | 0.50 | 0.50 |
| **Fixed floor** | 20.75 | 21.20 | 29.09 | 31.34 |
| Lambda requests + GB-s | 0.51 | 1.39 | 2.27 | 4.46 |
| HTTP API | 0.92 | 2.75 | 4.58 | 9.16 |
| SQS | 0.14 | 0.42 | 0.71 | 1.42 |
| SES (out + in) | 1.80 | 5.40 | 9.00 | 18.00 |
| S3 storage | 0.20 | 0.61 | 1.01 | 2.02 |
| CloudWatch logs (minimal) | 0.24 | 0.69 | 1.14 | 2.27 |
| Data transfer out | 0.23 | 0.70 | 1.17 | 2.34 |
| Neon public network transfer (500 GB per project included) | 0.00 | 0.00 | 0.00 | 0.00 |
| **Variable** | 4.04 | 11.96 | 19.87 | 39.66 |
| **Total, Neon Launch (default)** | 24.79 | 33.15 | 48.96 | 71.00 |
| Same on Neon Scale | 45.96 | 54.32 | 77.79 | 99.83 |
| RDS comparison (`dbAccess=rds`, previous default; public RDS, no VPC) | 22.17 | 30.09 | 49.68 | 69.47 |

### 2.4 Sensitivity to customer count (dedicated, Neon Launch, total USD/month)
| Agents \ customers per agent | 1 | 5 | 20 | 100 |
|---|---:|---:|---:|---:|
| 10 agents (1,500 tickets/mo) | 24.78 | 24.78 | 24.79 | 24.80 |
| 30 agents (4,500 tickets/mo) | 33.13 | 33.14 | 33.15 | 33.20 |
| 50 agents (7,500 tickets/mo) | 48.93 | 48.94 | 48.96 | 49.04 |
| 100 agents (15,000 tickets/mo) | 70.96 | 70.97 | 71.00 | 71.18 |

Seats under the **decided policy** (all humans counted) for the same grid:
| Agents \ customers per agent | 1 | 5 | 20 | 100 |
|---|---:|---:|---:|---:|
| 10 | 20 | 60 | 210 | 1,010 |
| 30 | 60 | 180 | 630 | 3,030 |
| 50 | 100 | 300 | 1,050 | 5,050 |
| 100 | 200 | 600 | 2,100 | 10,100 |

Customers do not drive cost; tickets, emails and agent polling do. **Marginal infra cost: ~0.000024 per idle customer account-month, ~1.81 per 1,000 tickets (SES 1.20 of it), 0.16 per 1,000 emails, 0.023 per GB-month stored + 0.09 per GB out (first 100 GB free), ~0.125 per active dev user at 5 s.**

### 2.5 Three deployment shapes
**(a) Dedicated deployment per company**: tables 2.2 and 2.3 (one stack per company; if you keep all stacks in one AWS account the free quotas are shared, so ignore them).

**(b) SHARED deployment, pooled tenancy on ONE Neon project** (RLS, one `api`, one Neon project; per-workspace scheduler rows; instance-wide jobs run once). **Neon Scale is the hosted-production plan** (SLA, SOC 2, IP Allow, Private Networking, 30-day history; V plan page); the Launch and RDS figures are shown for comparison. Compute is autoscaled: floor 0.25 CU always awake (ticks) plus 330 working-hours per month at the tier size (micro 0.25 CU up to 300 named users in the shared deployment, small 0.5 CU up to 1,500, medium 1 CU up to 6,000, large 2 CU above; **U, capacity unmeasured, S4 pending**; the CU of Neon = 4 GB RAM, so 0.25 CU ~ 1 GB ~ RDS micro class). CU-hours per month = 730 x 0.25 + 330 x (tier CU - 0.25) = 182.5 / 265 / 430 / 760 CU-h. **Compute-hours per active tenant** (the marginal figure the owner asked for): total CU-h / C, e.g. 265 / 50 = 5.3 CU-h per company-month at the small tier (about 1.2 USD on Scale), 430 / 200 = 2.2 CU-h at medium. Storage 1 GB per company at 0.35 plus 0.5 GB of instant-restore history at 0.20. Neon public network transfer (DB to Lambda over the public pooled endpoint, ~0.3 KB per poll and 3 KB per API call, U) is counted per project against 500 GB included, then 0.10 per GB: only the C=200 / 50-100 user cells exceed it (3 to 57 USD per deployment). Cost **per company per month**, format **Scale** (Launch; RDS; tier; per-company floor):

Dev teams:
| Company size \ companies sharing | C=10 | C=50 | C=200 |
|---|---|---|---|
| users 10 | **5.81** (Launch 3.70; RDS 3.08; 0.25CU; floor 4.55) | **2.89** (Launch 2.28; RDS 1.92; 0.5CU; floor 1.64) | **2.18** (Launch 1.93; RDS 1.63; 1.0CU; floor 0.93) |
| users 30 | **8.32** (Launch 6.20; RDS 5.58; 0.25CU; floor 4.55) | **5.40** (Launch 4.78; RDS 4.43; 0.5CU; floor 1.64) | **4.69** (Launch 4.44; RDS 4.13; 1.0CU; floor 0.93) |
| users 50 | **12.66** (Launch 9.58; RDS 9.25; 0.5CU; floor 6.38) | **8.63** (Launch 7.64; RDS 7.41; 1.0CU; floor 2.37) | **7.58** (Launch 7.14; RDS 6.87; 2.0CU; floor 1.30) |
| users 100 | **18.92** (Launch 15.84; RDS 15.52; 0.5CU; floor 6.38) | **14.90** (Launch 13.90; RDS 13.68; 1.0CU; floor 2.37) | **14.11** (Launch 13.66; RDS 13.13; 2.0CU; floor 1.30) |

Support companies (k = 20 customers per agent):
| Company size \ companies sharing | C=10 | C=50 | C=200 |
|---|---|---|---|
| agents 10 | **8.52** (Launch 6.40; RDS 5.78; 0.25CU; floor 4.55) | **5.60** (Launch 4.98; RDS 4.63; 0.5CU; floor 1.64) | **4.89** (Launch 4.64; RDS 4.33; 1.0CU; floor 0.93) |
| agents 30 | **16.43** (Launch 14.32; RDS 13.69; 0.25CU; floor 4.55) | **13.51** (Launch 12.90; RDS 12.54; 0.5CU; floor 1.64) | **12.80** (Launch 12.55; RDS 12.25; 1.0CU; floor 0.93) |
| agents 50 | **26.18** (Launch 23.10; RDS 22.78; 0.5CU; floor 6.38) | **22.16** (Launch 21.16; RDS 20.94; 1.0CU; floor 2.37) | **21.12** (Launch 20.68; RDS 20.39; 2.0CU; floor 1.30) |
| agents 100 | **45.97** (Launch 42.89; RDS 42.56; 0.5CU; floor 6.38) | **41.94** (Launch 40.95; RDS 40.72; 1.0CU; floor 2.37) | **41.19** (Launch 40.75; RDS 40.18; 2.0CU; floor 1.30) |

| Shared deployment total (USD/month, Neon Scale) | C=10 | C=50 | C=200 |
|---|---:|---:|---:|
| dev, 10 users per company | 58 | 145 | 437 |
| dev, 30 users per company | 83 | 270 | 938 |
| dev, 50 users per company | 127 | 432 | 1,515 |
| dev, 100 users per company | 189 | 745 | 2,821 |
| support, 10 agents per company | 85 | 280 | 978 |
| support, 30 agents per company | 164 | 676 | 2,561 |
| support, 50 agents per company | 262 | 1,108 | 4,224 |
| support, 100 agents per company | 460 | 2,097 | 8,238 |

Pooling removes the idle floor (Neon is always awake, so the 41 to 169 USD of Scale compute is shared by C companies) but not usage cost; at 100 users variable cost is 66 to 89 % of the pooled figure. Neon Scale makes a pooled company about **0.5 to 3.4 USD per month dearer than RDS** (the 2.09x CU-hour rate buys SLA, SOC 2, PrivateLink and 30-day history); Neon Launch is within 0.3 to 0.7 of RDS. On a pooled deployment the **production-grade floor** of F27 (~126 to 152 with Neon) divided by C adds 12.6 / 2.5 / 0.6 per company at C = 10 / 50 / 200.

**(c) Silo DB for a large company** inside a shared app tier (shared Lambdas, **one dedicated Neon project per silo company**, created through the Neon API by the provisioning flow, `multi-company-deployment.md` section "Neon placement"; routing by workspace): database floor + own usage (Neon Launch; Scale in brackets; 0.1 GB per user):
| Large company | Neon CU | CU-hours | DB floor | Variable | Total/month |
|---|---|---:|---:|---:|---:|
| dev 100 users | 0.5 | 248.5 | 30.84 (59.67) | 12.53 | 43.37 (72.20) |
| dev 250 users | 1 | 380.5 | 51.58 (95.72) | 31.31 | 82.89 (127.03) |
| dev 500 users | 2 | 644.5 | 90.82 (165.58) | 62.63 | 153.45 (228.21) |
| support 50 agents (k=20) | 0.5 | 248.5 | 28.59 (57.42) | 19.70 | 48.29 (77.12) |
| support 100 agents (k=20) | 0.5 | 248.5 | 30.84 (59.67) | 39.40 | 70.24 (99.07) |
| support 250 agents (k=20) | 1 | 380.5 | 51.58 (95.72) | 98.50 | 150.08 (194.22) |
RDS comparison for the same rows (previous model): 45.30, 96.80, 189.21, 49.59, 72.17, 163.98. A Neon silo is cheaper than RDS from 250 users up because compute follows the load; below that it is within 3 USD.


### 2.6 Archive tiering (F30, owner decision Nov 20, batch 13): Neon storage versus object storage

Note (D-F30-3, Nov 20): stubs also keep `issue_external_ids` rows (about 1 to 3 short rows per migrated issue, a few hundred bytes with indexes each) and one `issue_archive_search` row (about 0.2 KB, plus up to 200 characters of text only when the excerpt is on). These add roughly 0.5 to 1.5 KB of hot data per archived issue (estimate, unverified; S12 H9 and H3 measure it) and are small against the 12 KB per hot issue assumed below, but they are why the saving per issue is slightly lower than the table shows.

Owner sizing: median workspace about 2,000 issues; 90th percentile (p90) about 100,000 issues over 5 years (the owner's follow-up put p90 totals at 100,000 to 130,000, most of them archived). Issues closed more than `archive.after_days` (default 365) move to object storage. All unit prices are listed prices (Neon: V in section 1.1; S3 and KMS: U, section 1.1 and R8). **Per-issue sizes are assumptions (U), not measurements; S12 measures them.**

| Quantity | Value | Basis |
|---|---|---|
| Hot size per issue incl. comments, history, indexes | 12 KB | U: S8 index sizes plus typical comments and `issue_events`; replace with measurement |
| Archived size per issue (JSONL zstd frame, about 4x) | 3 KB | U |
| Neon storage + restore history (0.35 + 0.5 x 0.20) | 0.45 per GB-month | V price, history factor from R9 |
| S3 Standard | 0.023 per GB-month | U |
| Restore-on-read request cost | S3 GET 0.0004 per 1,000 plus KMS 0.03 per 10,000 (data key cached 5 min) | U |

| Workspace | Issues | Archived share (assumption) | Hot GB saved | Neon saved per month | S3 cost per month | Net per month |
|---|---|---|---|---|---|---|
| Median | 2,000 | 50% | 0.011 | 0.005 | 0.0001 | about 0.005 |
| p90 at 100,000 | 100,000 | 70% | 0.84 | 0.38 | 0.005 | about 0.37 |
| p90 at 130,000 | 130,000 | 80% | 1.25 | 0.56 | 0.007 | about 0.55 |
| Fleet of 1,000 p90 workspaces (pooled) | 100M | 70% | 840 | 378 | 4.8 | about 373 |

Reading it: **per workspace the saving is cents to about 55 cents a month**, so the archive is not a revenue lever; it matters at fleet scale (about USD 370 a month per 1,000 p90 workspaces under these assumptions) and for the hot database itself: smaller tables and indexes (S8 plans stay fast), shorter `pg_dump` and restore times (RTO 4 h), and a bounded `ix_issues_ws_sync` bootstrap query. If the real per-issue size is 5 KB or 30 KB the table scales linearly. Not modelled: S3 versioning and replication for the multi-region profile (adds a second S3 copy, about 2x the S3 line, still under 0.02 per p90 workspace), Intelligent-Tiering or Glacier Instant Retrieval for objects older than 2 years (cheaper storage, higher retrieval fee; deferred, D-F30-5), Neon branches and snapshots (archived data leaves them too, which lowers the 0.09 per GB-month snapshot cost).

Metering: `usage_counters` gets `archive_bytes` and `archive_issues`; the plan limits keep counting archived issues toward the Free plan's 250-issue cap (existing owner rule), so archiving cannot be used to dodge a limit.

### 2.7 Strict data rules (D-BDB-8, owner decision Nov 20, batch 14): plan gate and cost

**Plan gate chosen: Enterprise includes it; Free, Pro and Plus can get it as the add-on `strict_data_rules`** (same mechanism as `docs_collab`, `data-model/06` 13.5a; price placeholder below). Entitlement key `strict_data_rules`; the policy `security.strict_data_rules` is off by default. Reason for a gate: it is a compliance feature that costs support effort (offline start is not available, key rotation questions), it targets regulated buyers who already sit in Enterprise (SAML, audit, IP allow-list), and the add-on keeps it reachable for a small regulated customer on Plus.

Our run cost is negligible (all inputs are assumptions, U): one unlock call per page load of a strict workspace, each needing one in-memory HKDF and, per cold Lambda container, one KMS Decrypt of the workspace data key (cached per container). At 50 users x 3 cold loads a day x 22 working days = 3,300 unlocks a month; at about 1 KMS request per 20 unlocks (container cache) that is about 165 requests, inside the 20,000 free KMS requests per month (V, table 1.1), and the Lambda time is about 3 ms per call. One extra table of about 10 rows per active user (about 300 B each). Support cost, not infrastructure, is the reason for the gate.

Add-on price (**owner-approved Nov 21**, D-PRC-6 resolved; per-user form corrected by the owner Nov 20): priced **per user** (billing model `per_unit`, quantity = the workspace's billable seats, the same count as the plan seat line), about **15 per user per month** list price, **owner-approved Nov 21** (no market comparison was made, so no competitor claim is made; the earlier proposal of a flat 49 per workspace was wrong and is withdrawn). The amount is **configurable and never hardcoded**: it lives in the add-on catalogue price entry `billing.addon_prices.strict_data_rules` (instance config; provider price id plus interval, as for `docs_collab`, F25 7.12) and the superadmin sets or changes it in the instance console (price setting, audited); code carries no amount. On licensed or self-hosted deployments a toggle without billing. Enterprise includes it. Not in `pricing-model.csv` scenarios (zero marginal infra cost in every scenario row). Worked example at the approved price: 40 users on Plus = 40 x 15 = 600 per month on top of 40 x 16 = 640 for seats (illustrates the order of magnitude only).

## 3. AWS free-quota analysis

### 3.1 What is free for an account of any age (verified Nov 20 2026)
New accounts (since Jul 15 2025) choose a **Free plan** or a **Paid plan** (V, aws.amazon.com/free). Free plan: USD 100 credits at signup plus up to 100 more for activities, the account **closes after 6 months or when credits run out**, limited to selected services, no charges. Paid plan: full services, pay-as-you-go, same credits eligible. Credits expire 12 months after opening (V, Free Tier terms). Accounts opened before Jul 15 2025 keep the legacy 12-month free tier (V, RDS page). "30+ AWS services are always free within monthly limits on both plans" (V). So for a **production** account:

| Allowance | Always free (any age) | Credit or 12-month only | Relevance to us |
|---|---|---|---|
| Lambda 1 M requests + 400,000 GB-s | yes (V) | | binds first, but worth only 0.20 + 0.7 USD |
| SQS 1 M requests | yes (V) | | ~67 dev users at 5 s |
| SNS 1 M publishes | yes (V) | | unused |
| EventBridge Scheduler 14 M invocations | yes (V) | | ticks use 0.06 M, fully free |
| CloudWatch: 5 GB logs, 10 alarms, 10 metrics, 3 dashboards | yes (V) | | covers small deployments |
| CloudFront 1 TB, 10 M requests, 2 M functions | yes (V) | | covers UI; API only if fronted |
| KMS 20,000 requests, AWS-managed keys | yes (V) | | |
| Data transfer 100 GB out | yes (V) | | |
| DynamoDB 25 GB, 25 RCU/WCU | yes (V) | | not used (Postgres) |
| **API Gateway HTTP API 1 M calls** | **no, 12 months** (V) | yes | the line that matters (1.00 per M) is not free after year one |
| SES 3,000 messages | | 12 months (V) | |
| S3 5 GB / 20k GET / 2k PUT | not in the "always free" list I could verify | 12 months or credits (U) | |
| RDS `db.t4g.micro` / `t3.micro` single-AZ | | **credits only** on the Free plan (V: "Use credits ... Free plan is available on db.t3.micro and db.t4g.micro") | not free for a production account |

### 3.2 How many companies, customers and tickets fit in the always-free quotas
Binding quota is **Lambda requests**; the table gives the cap of each quota in units per account at 5 s polling (formula `cap_i = allowance_i / requests_per_unit_i`):
| Always-free allowance (monthly) | Allowance | Dev users it covers (5 s) | Support agents it covers (5 s) |
|---|---:|---:|---:|
| Lambda requests | 1,000,000 | 22 | 10 |
| Lambda compute (GB-s) | 400,000 | 405 | 228 |
| SQS requests | 1,000,000 | 67 | 28 |
| CloudWatch Logs ingest | 5 GB | 241 | 112 |
| CloudFront requests (only if API is fronted) | 10,000,000 | 235 | 110 |

Companies per account inside the Lambda request quota (after reserving the 60,000 scheduler invocations), by poll interval:
| Poll interval | Dev 10 users | Dev 30 | Dev 50 | Dev 100 | Support 5 agents | Support 10 | Support 30 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 s | 0.6 | 0.2 | 0.1 | 0.1 | 0.5 | 0.2 | 0.1 |
| 2 s | 1.1 | 0.4 | 0.2 | 0.1 | 0.9 | 0.4 | 0.1 |
| 5 s | 2.0 | 0.7 | 0.4 | 0.2 | 1.9 | 0.9 | 0.3 |
| 10 s | 2.9 | 1.0 | 0.6 | 0.3 | 3.2 | 1.6 | 0.5 |

**Reading:** one shared deployment stays at "DB floor only" for roughly **2 ten-user dev companies or 2 five-agent support companies** at the default 5 s poll (in tickets: ~6,000 tickets per month, each costing 166 requests including its customer polls, if agent polling were excluded). One more 10-user company costs about 1.9 (pooled), so the "free" region ends almost immediately; **do not plan the business on free quotas**. Beyond it the per-company price is the section 2.5 table.

**Capacity by DB tier instead** (the other definition of "lowest cost tier"; U until S4): Neon 0.25 CU (about 1 GB RAM, ~20 USD on Launch) carries ~300 named users = **30 ten-user companies or 10 thirty-user companies**; 0.5 CU ~1,500 users = 50 companies of 30; 1 CU ~6,000 users; 2 CU ~20,000 users. Neon autoscaling means the tier is a ceiling, not a purchase: the bill follows CU-hours (section 2.5b).

### 3.3 Sensitivity: polling interval is the dominant variable (dev team, 30 users)
| Poll interval | Requests per dev user-month | Variable USD per dev user-month (list) | 30-user company, dedicated, Neon Launch (USD/mo) | 30-user company, pooled C=50, Neon Scale (USD/mo) | Dev users per 1 M free Lambda requests | Support agents per 1 M free Lambda requests |
|---|---:|---:|---:|---:|---:|---:|
| 1 s | 152,506 | 0.296 | 30.16 | 10.52 | 6.6 | 2.4 |
| 2 s | 85,978 | 0.189 | 26.96 | 7.32 | 11.6 | 4.6 |
| 5 s | 46,061 | 0.125 | 25.04 | 5.40 | 21.7 | 10.1 |
| 10 s | 32,755 | 0.104 | 24.40 | 4.76 | 30.5 | 16.8 |

Variable cost per user is 2.4x higher at 1 s than at 5 s and 0.83x at 10 s; free-quota capacity scales the same way. The requests per user at 1 s are 3.3x those at 5 s because hidden tabs and API traffic are fixed. Push (WebSocket, F27 6.7a: ~0.0009 per daily active in connection-minutes plus messages, U) would be cheaper than 5 s polling at low change rates, which is why our own prod runs hybrid; the default template stays poll-only (decided Nov 19). Recommended plan floors: Free >= 10 s, Pro >= 5 s (F17 8.6a proposes 5, 2 and 1 s; the 10 s Free floor is a new proposal, D-PRC-4).

## 4. Hosting alternatives where the whole stack could run for ~USD 0 (single VM: Go binary + Postgres + Caddy)
All figures fetched Nov 20 2026 except where marked.
| Provider | Always-free allowance (V) | Fits the stack? | Limits and risks |
|---|---|---|---|
| **Oracle OCI** (docs.oracle.com Always Free page; the oracle.com/cloud/free page returned 403) | Ampere A1: 1,500 OCPU-hours + 9,000 GB-hours per month = **2 OCPU / 12 GB total**; 2 AMD micro VMs (1/8 OCPU, 1 GB each); **200 GB block (boot + volumes), 5 backups**; 20 GB object storage; **10 TB outbound per month**; 1 flexible LB 10 Mbps; Email Delivery 3,000/month; Monitoring, Logging 10 GB, Vault 150 secrets | **Yes, comfortably**: one A1 VM with 2 OCPU/12 GB holds Postgres, Go and Caddy. CPU-wise S2b measured 1,000 pollers at 5 s = 200 req/s at 9 % of one core (laptop, U on ARM with TLS), so low thousands of named users on one VM | Idle reclaim: instances with p95 CPU, network and (A1) memory below 20 % for 7 days **may be reclaimed**, which an idle trial tenant would trigger; "out of host capacity" errors; no HA, single AD; outbound SMTP port 25 blocked by default (use Email Delivery or SES over 587/443); Autonomous DB and MySQL HeatWave are Oracle/MySQL, not Postgres, so the DB runs on the VM; commercial-use terms of Always Free **UNVERIFIED** (page unreadable); account/region choice is permanent (home region) |
| **GCP** (docs.cloud.google.com free page) | 1 non-preemptible **e2-micro** (US regions us-west1, us-central1, us-east1) + 30 GB standard disk + 1 GB egress from North America per month; Cloud Run 2 M requests, 360k GB-s, 180k vCPU-s, 1 GB egress; Cloud Storage 5 GB and 100 GB egress; Firestore 1 GiB, 50k reads/day; Cloud SQL **not free** (30-day trial only); Cloud Build 2,500 min; Pub/Sub 10 GiB; Logging 50 GiB; Secret Manager 6 versions | e2-micro (1 GB RAM, shared 0.25 vCPU, U) runs the Go binary and Postgres for a **demo/trial of ~10 users**; Cloud Run + Neon Free is possible but Neon Free is exhausted by ticks (section 2.1) | **1 GB free egress binds first**: ~90 MB per dev user-month at 5 s (27,600 polls x ~1 KB + 15,000 API x 4 KB, U), so ~11 users (UNVERIFIED egress sizes); then ~0.12 per GB (U). Cloud Run's 2 M requests = ~43 dev users at 5 s. No free managed Postgres |
| **AWS single VM** (U) | none after credits; `t4g.small` ~0.0168 per hour = ~12.3 + 8 GB gp3 ~0.9 + IPv4 3.65 = **~17** | Yes, same as OCI | no saving over RDS micro + Lambda (18), so only worth it as a self-managed price floor |
| **Neon Free** | 100 projects, each 100 CU-h and 1 GB | demo tenants only | tick wake-ups; 1 GB cap per project |

**Use of free hosting:** trial/Free-plan workspaces and demos on OCI A1 (one VM, `cmd/server` container profile of F27 8, same code) with `realtime.min_poll_interval_s=10`; paying tenants on the AWS shape. This keeps free-tier cost at ~USD 0 plus the engineering to run two targets (D-PRC-9).

## 5. Competitive pricing and recommendation

### 5.1 Competitor price table (fetched Nov 20 2026)
| Product | Plan | Per user or agent per month | Limits | What they charge for customers/guests/portal users |
|---|---|---|---|---|
| **Linear** (V, linear.app/pricing.md) | Free | 0 | unlimited members, 2 teams, 250 issues, 10 MB uploads | Billing = **unsuspended users in any role** (V, billing doc); **guest accounts exist only on Business**; "Customer requests" are records, not users, and are included on every plan |
| | Basic | **10** billed yearly | 5 teams, unlimited issues | |
| | Business | **16** billed yearly | unlimited teams, private teams, guests, triage intelligence, SLAs, Zendesk/Intercom integrations | |
| | Enterprise | custom, annual only | SAML, SCIM, audit log, dashboards, web forms | |
| **Jira (software)** Standard / Premium | | **UNVERIFIED** ~7.5 / ~13.5 (2025 memory; page did not render) | Free up to 10 users (U) | customers are not users in Jira software; portal customers belong to JSM |
| **Jira Service Management / Service Collection** (V, atlassian.com/software/jira/service-management/pricing, the page now shows the Service Collection bundle) | Free | 0 for **3 agents** | | **Customers free, unlimited, unlicensed** (V: "Up to 100,000 agents and unlimited customers", "Customers are free and don't require a license") |
| | Standard | **21.50** per agent (the fetched text does not show whether the page toggle was monthly or yearly; treated as list, U) | custom help center, audit logs | |
| | Premium | **55.28** per agent | AIOps, change mgmt, 99.9 % SLA | |
| | Enterprise | custom, annual | | |
| **Asana** (V page rendered without prices) | Personal / Starter / Advanced | UNVERIFIED ~10.99 / ~24.99 yearly (2025 memory) | Personal 2 users | **Unlimited free guests** on Starter+ (V); Enterprise adds guest invite permissions |
| **ClickUp** (V) | Free / Core / Business | 0 / **9** / **17** yearly (regular 12 / 25) | 60 MB storage on Free | Guest accounts included on every plan; "Unlimited Free Members" on Free |
| **Plane** (V) | Free / Pro / Business | 0 (12 users) / **6** yearly (8 monthly) / **13** yearly (15 monthly) | self-host available | Guests **1:5 per paid member** free; Customers module on Business |
| **Zendesk** (V, India page, USD) | Support Team / Suite Team / Suite Professional | **19** / **55** / **115** yearly (25 / 69 / 149 monthly) | 5 to 10 AI resolutions per agent per month | **per agent**; end users are free |
| **YouTrack** | | UNVERIFIED (page did not render) | | |

Read-across: dev tools sit at **6 to 10 (entry) and 13 to 17 (business)** per user; support desks at **19 to 22 per agent** (entry) and **55+** (suite). Nobody bills a requester or portal customer. Linear bills guests (Business only).

### 5.2 Our recommended price points (proposal, USD, billed yearly; monthly = yearly / 0.8)
| Plan | Dev team | Support company | Notes |
|---|---|---|---|
| Free | 0, Linear limits (2 teams, 250 issues incl. archived), poll floor 10 s | 0, same | cost per free company ~0.18 (5 users, light use, pooled); 1,000 free companies ~ 185 plus floor |
| Pro | **8** / 10 monthly | **8** (basic desk, F14) | within Plane 6 / ClickUp 9 / Linear 10 |
| Plus | **16** / 20 monthly | **16** per agent / 20 monthly | = Linear Business, below JSM Standard 21.50 and Zendesk Support Team 19 annual, with SLAs, KB, email intake |
| Enterprise | from **24** per seat, min 50 seats, annual contract | from 24 per agent | custom roles, SAML, audit; collab included |
| Minimum | 3 paid seats / USD 24 per month; annual discount **20 %** (Atlassian "up to 17 %", ClickUp "up to 33 %") | | |
| Add-ons (flat per workspace, F25 7.12; the strict data rules add-on is per user) | collab **99**/month for 10 editors (cost on V1 ~39 for 840 editor-hours at 0.046 per editor-hour, S2 U; container path ~51 fixed); AI tokens passthrough x1.3; PNG/PDF reports renderer **19** (cost ~1 fixed + 0.0001 per render, F27); **strict data rules about 15 per user per month, per-user add-on, configurable, owner-approved Nov 21** (Enterprise includes it; cost about 0, 2.7) | | decision D-PRC-6 |

### 5.3 Margins against the cost model (infra gross margin after card fee, before labour and tax; database on Neon: dedicated Launch, pooled Scale)
| Company | Seats | Plan @ price | Revenue/mo | Cost dedicated (Neon Launch) | GM dedicated | Cost pooled C=50 (Scale) | GM pooled | Cost pooled C=200 (Scale) | GM pooled |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| dev 10 | 10 | Pro @ $8 yearly | 80 | 22.08 | 69% | 2.89 | 93% | 2.18 | 94% |
| dev 10 | 10 | Plus @ $16 yearly | 160 | 22.08 | 83% | 2.89 | 95% | 2.18 | 96% |
| dev 30 | 30 | Pro @ $8 yearly | 240 | 25.04 | 87% | 5.40 | 95% | 4.69 | 95% |
| dev 30 | 30 | Plus @ $16 yearly | 480 | 25.04 | 92% | 5.40 | 96% | 4.69 | 96% |
| dev 50 | 50 | Pro @ $8 yearly | 400 | 35.44 | 88% | 8.63 | 95% | 7.58 | 95% |
| dev 50 | 50 | Plus @ $16 yearly | 800 | 35.44 | 93% | 8.63 | 96% | 7.58 | 96% |
| dev 100 | 100 | Pro @ $8 yearly | 800 | 43.95 | 92% | 14.90 | 95% | 14.11 | 95% |
| dev 100 | 100 | Plus @ $16 yearly | 1,600 | 43.95 | 94% | 14.90 | 96% | 14.11 | 96% |
| support 10 agents (k=20, customers free under P1/P2 for this table) | 10 | Plus @ $16 yearly | 160 | 24.79 | 81% | 5.60 | 93% | 4.89 | 94% |
| support 30 agents (k=20, customers free under P1/P2 for this table) | 30 | Plus @ $16 yearly | 480 | 33.15 | 90% | 13.51 | 94% | 12.80 | 94% |
| support 50 agents (k=20, customers free under P1/P2 for this table) | 50 | Plus @ $16 yearly | 800 | 48.96 | 91% | 22.16 | 94% | 21.12 | 94% |
| support 100 agents (k=20, customers free under P1/P2 for this table) | 100 | Plus @ $16 yearly | 1,600 | 71.00 | 93% | 41.94 | 94% | 41.19 | 95% |

Dedicated 10-user Pro (80 revenue vs 22.1 cost) is the thinnest line at 69 %; every pooled line is above 89 %. Dedicated deployments are therefore a **premium product** (Enterprise, data residency), not the default. Support rows use the internal-only revenue (P1/P2); under the chosen policy P0 the revenue is higher, see 5.5.

### 5.4 Break-even companies per shared deployment
Contribution of one paying 10-user Pro company is 76 (80 revenue minus ~1.3 variable and 2.6 card fee), a free company costs ~0.2 per month. The floor is the Neon compute of the tier (always awake) plus the Route 53 zone:
| Shared deployment (Neon CU tier) | CU-hours | Floor USD/mo, Launch | Floor, Scale | Break-even paying 10-user Pro companies, Launch | Scale |
|---|---:|---:|---:|---:|---:|
| 0.25 CU (micro class) | 182.5 | 19.84 | 41.02 | 0.26 | 0.54 |
| 0.5 CU (small) | 265 | 28.59 | 59.33 | 0.38 | 0.78 |
| 1 CU (medium) | 430 | 46.08 | 95.96 | 0.61 | 1.26 |
| 2 CU (large) | 760 | 81.06 | 169.22 | 1.06 | 2.22 |
(previous RDS floors 18.13 / 33.26 / 74.60 / 155.82.) Smallest-viable floors break even at **less than one paying company**. The honest bar is the **F27 production-grade floor on Neon Scale**: ~140 (all environments) = **1.8 paying 10-user Pro companies**, ~152 with standard DR = 2.0, ~207 with warm standby / auto failover = 2.7, at zero free companies; 20 free companies per paying one add ~0.05. Real break-even is set by our labour and support, not infrastructure. A dedicated deployment per company needs **0.27 to 0.4 paying-company margin each**, i.e. only the first seat month pays it back.

### 5.5 The seat policy: CHOSEN = everyone counts (P0), with the quantified risk and the switch
**Owner decision (Nov 20, binding):** keep the policy of `16-editions-and-plans.md` / D-identity-2: **every active human counts as a paid seat, including customers and guests**; placeholders, unclaimed email requesters and app users do not. The earlier recommendation to change it (P2) is withdrawn as a default and kept only as an option. This section records the risk the owner accepted and how to change course later without code.

The policy is Linear's rule (unsuspended users in any role) applied to a population Linear does not have: Linear's customers are records, not users. JSM, Zendesk, Freshdesk-style tools bill **agents only** and give customers away.

Monthly bill at Plus 16 per seat for a support company, **all customers have a login** (worst case) versus JSM Standard (21.50 per agent) and Zendesk Support Team (19 annual):
| Agents | Customers/agent (login rate) | P0 all humans (decided) | P1 internal only | P2 internal + customer packs | P3 weighted 5% | JSM Standard (list) | Zendesk Support Team (annual) | P0 ÷ JSM |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 10 | 1 (100%) | 320 | 160 | 160 | 168 | 215 | 190 | 1.5x |
| 10 | 5 (100%) | 960 | 160 | 160 | 200 | 215 | 190 | 4.5x |
| 10 | 20 (100%) | 3,360 | 160 | 160 | 320 | 215 | 190 | 15.6x |
| 10 | 100 (100%) | 16,160 | 160 | 172 | 960 | 215 | 190 | 75.2x |
| 30 | 1 (100%) | 960 | 480 | 480 | 504 | 645 | 570 | 1.5x |
| 30 | 5 (100%) | 2,880 | 480 | 480 | 600 | 645 | 570 | 4.5x |
| 30 | 20 (100%) | 10,080 | 480 | 480 | 960 | 645 | 570 | 15.6x |
| 30 | 100 (100%) | 48,480 | 480 | 518 | 2,880 | 645 | 570 | 75.2x |
| 50 | 1 (100%) | 1,600 | 800 | 800 | 840 | 1,075 | 950 | 1.5x |
| 50 | 5 (100%) | 4,800 | 800 | 800 | 1,000 | 1,075 | 950 | 4.5x |
| 50 | 20 (100%) | 16,800 | 800 | 800 | 1,600 | 1,075 | 950 | 15.6x |
| 50 | 100 (100%) | 80,800 | 800 | 862 | 4,800 | 1,075 | 950 | 75.2x |
| 100 | 1 (100%) | 3,200 | 1,600 | 1,600 | 1,680 | 2,150 | 1,900 | 1.5x |
| 100 | 5 (100%) | 9,600 | 1,600 | 1,600 | 2,000 | 2,150 | 1,900 | 4.5x |
| 100 | 20 (100%) | 33,600 | 1,600 | 1,600 | 3,200 | 2,150 | 1,900 | 15.6x |
| 100 | 100 (100%) | 161,600 | 1,600 | 1,725 | 9,600 | 2,150 | 1,900 | 75.2x |

**With 25 % of customers claiming an account** (the rest stay email-only and free under the decided rule):
| Agents | Customers/agent (login rate) | P0 all humans (decided) | P1 internal only | P2 internal + customer packs | P3 weighted 5% | JSM Standard (list) | Zendesk Support Team (annual) | P0 ÷ JSM |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 10 | 1 (25%) | 200 | 160 | 160 | 162 | 215 | 190 | 0.9x |
| 10 | 5 (25%) | 360 | 160 | 160 | 170 | 215 | 190 | 1.7x |
| 10 | 20 (25%) | 960 | 160 | 160 | 200 | 215 | 190 | 4.5x |
| 10 | 100 (25%) | 4,160 | 160 | 160 | 360 | 215 | 190 | 19.3x |
| 30 | 1 (25%) | 600 | 480 | 480 | 486 | 645 | 570 | 0.9x |
| 30 | 5 (25%) | 1,080 | 480 | 480 | 510 | 645 | 570 | 1.7x |
| 30 | 20 (25%) | 2,880 | 480 | 480 | 600 | 645 | 570 | 4.5x |
| 30 | 100 (25%) | 12,480 | 480 | 480 | 1,080 | 645 | 570 | 19.3x |
| 50 | 1 (25%) | 1,000 | 800 | 800 | 810 | 1,075 | 950 | 0.9x |
| 50 | 5 (25%) | 1,800 | 800 | 800 | 850 | 1,075 | 950 | 1.7x |
| 50 | 20 (25%) | 4,800 | 800 | 800 | 1,000 | 1,075 | 950 | 4.5x |
| 50 | 100 (25%) | 20,800 | 800 | 800 | 1,800 | 1,075 | 950 | 19.3x |
| 100 | 1 (25%) | 2,000 | 1,600 | 1,600 | 1,620 | 2,150 | 1,900 | 0.9x |
| 100 | 5 (25%) | 3,600 | 1,600 | 1,600 | 1,700 | 2,150 | 1,900 | 1.7x |
| 100 | 20 (25%) | 9,600 | 1,600 | 1,600 | 2,000 | 2,150 | 1,900 | 4.5x |
| 100 | 100 (25%) | 41,600 | 1,600 | 1,600 | 3,600 | 2,150 | 1,900 | 19.3x |

Reading the first table: with 1 customer per agent the decided policy is 1.5x JSM; 5 per agent 4.5x; 20 per agent 15.6x; 100 per agent 75x. Even at a 25 % claim rate it is 0.9x at k=1, 1.7x at k=5, 4.5x at k=20, 19x at k=100. ****Quantified risk of the chosen policy:** it is uncompetitive for any support company with more than about 1 customer per agent** and does not even buy us anything: a customer account costs ~0.00002 per month, a ticket 0.0018. Dev teams are unaffected (all internal; contractors as guests are 1 or 2 seats).

**Alternative policies** (columns P1 to P3 above; costs are the same under all of them):
| Policy | Rule | Revenue effect (30 agents, k=20 = 600 customers, 25 % claim = 150 logins) | Cost effect | Verdict |
|---|---|---|---|---|
| **P0 (CHOSEN, default)** `all_humans` | all active humans | 2,880 per month, but lost deals when the buyer compares JSM 645 | none | **chosen by the owner; risk accepted** (4.5x JSM at 5 customers per agent, 15.6x at 20) |
| **P1** `internal_only` | agents and staff billed; customers/guests free | 480 (75 % of JSM) | none | option: simplest, competitive; gives away guests |
| **P2** `internal_plus_guests` (option) | P1 **plus** guests (external collaborators with issue access, Linear-style) stay billed; customers free with **fair use 50 active customers per agent seat**; above it 25 per 1,000 active customers per month (cost ~0.02) | 480 here (150 logins < 1,500 included); 10 agents, k=100, all logged in: 160 + 12.5 | covers abuse; cost to us stays < 1 % of revenue | option (best answer if P0 loses deals) |
| **P3** `weighted` | customer seat = 5 % of a seat | 600 here (k=100: 1,080 at 25 % claim, 2,880 at 100 %) | none | option: still 1.7x to 4.5x JSM at k=100; adds metering and explanation cost |
**Switching without code (owner requirement).** The seat policy is a **plan setting `seat_policy`** (values `all_humans` default, `internal_only`, `internal_plus_guests`, `weighted`; the same switch as `billing.seats.policy` in 16-editions, which already lists internal-only and weighted as alternatives). It is set per plan (and can be overridden per customer contract in Enterprise), read by the seat counter in F25 (RULE-19/20); changing it is an instance-admin configuration change, **no deployment and no code change**. The only new code any alternative could need is the fair-use meter of P2 (50 active customers per agent seat, then 25 per 1,000), a small usage meter; P1 and P3 need none. Mitigations that keep P0 without a code change: quote support companies with their expected number of logged-in customers (the 25 % claim table above is the realistic case, because unclaimed email requesters are free), watch lost deals in the sales log, and revisit the default after the first six months of hosted sales or after three lost support deals attributed to price, whichever comes first (D-PRC-1 stays open for review, not for decision).

### 5.6 What we should ASK customers (proposal)
Seat scope (**owner-approved Nov 24, batch 27**): a person who belongs to two workspaces counts as one seat in each workspace; seats are counted per workspace, never pooled across workspaces. Billing unit (chosen policy P0): **per active human member** (staff, customers and guests; unclaimed email requesters and placeholders free), switchable per plan with `seat_policy` (5.5); annual discount 20 %; minimum 3 paid seats; Pro/Plus seat price as 5.2; flat per-workspace add-ons for collab, AI tokens and PNG/PDF reports; no overage in v1 (decided D-F25-12); Enterprise annual with minimum 50 seats; vouchers as already decided (education, non-profit, startup).

## 6. Risks and assumptions
- **R1 Accounts opened since Jul 15 2025 default to the Free plan**, which ends after 6 months and limits services; **production must be a Paid plan**. New accounts may start with low Lambda concurrency quota (UNVERIFIED), conflicting with reserved concurrency of 40 (F27); request the quota raise early.
- **R2 Network posture with Neon** (default): Lambda outside a VPC reaches Neon over the public pooled endpoint with TLS and strong generated credentials; **IP Allow is not usable** because Lambda egress IPs are not fixed (a NAT instance gives one fixed IP, +8, U). **Private Networking (PrivateLink)** is the hardened profile: Scale plan, Lambda in a VPC, interface endpoint (~15 for 2 AZ, U) plus NAT or endpoints for other AWS services, 0.01 per GB. RDS public without VPC is the weaker comparison posture (+3.65 IPv4).
- **R3 Neon never sleeps** because of the 1-minute tick (jobs-and-schedulers 9.3), so its "scale to zero" saving is lost (the 0.25 CU floor is the cost model's biggest line for small dedicated deployments, ~19 of ~22). Options: idle-aware ticks (D-PRC-10, ~8 for a 10-user company), longer tick interval for dormant companies, or Neon Free for trial and dev only.
- **R4 CloudFront in front of the API charges ~1.00 per M beyond 10 M requests (U)**, as much as the API itself; polls would double their cost. F27 routes `/v1/*` through CloudFront for the UI origin; use `api.<domain>` direct for polls (CORS handled by the app) or accept the cost.
- **R5 WAF costs 0.60 per M requests including polls** (45 % of the polling API cost); use it for edge only or rate-limit at API Gateway stage level.
- **R6 Neon sizing, cold wake and pooler behaviour are UNMEASURED** (S4 Neon arm and S8 H14 are PENDING until the owner creates a Neon project and exports `NEON_API_KEY` / `NEON_DATABASE_URL`). If 0.25 CU fails at 30 users the dedicated 10 and 30-user rows rise by ~7 (+0.25 CU for 264 h x 0.106) and the pooled micro cells by ~0.2 to 1.3 per company.
- **R7 SES**: new accounts start in the sandbox and the new Essentials plan is 0.16 per 1,000 (not 0.10 as F27); 3,000 free messages last 12 months only. Deliverability management and bounce handling cost labour, not infra.
- **R8 Prices marked U** (gp3, S3, SQS beyond free, KMS, CloudFront beyond free, small/medium/large RDS, data transfer, Stripe) may move the totals by a few dollars; none changes a conclusion.
- **R9 Backup and history**: Neon bills instant-restore history at 0.20 per GB-month (modelled at 0.5 x data size, U) and snapshots at 0.09; the nightly `pg_dump` to S3 is a few cents. Cross-region DR on Neon adds ~12 (dump + S3 replication + keys) for the standard profile and ~60 for a warm standby project (F27 15).
- **R12 Vendor lock-in and pricing risk (Neon).** One vendor, one price list (Neon is part of Databricks since 2025, U, per the plan page wording "from Databricks"). Prices can rise: Launch 0.106 and Scale 0.222 per CU-hour are published today (V Nov 20 2026), plan features can move between plans, and a Scale-only dependency (SLA, SOC 2, PrivateLink, IP Allow, 30-day history) sits behind a 2.09x rate. Compute is 60 to 90 % of every database line, so a 2x compute price change moves a pooled company by roughly +25 to +60 %, still under 10 % of revenue at Pro prices. **Exit plan:** Neon is standard Postgres (extensions pgvector, pg_trgm, pg_uuidv7/uuid-ossp are ordinary, no Neon-only SQL is allowed in migrations, lint `neonlint`); the same code runs on `dbAccess=rds`, `rds-proxy` or `pg` (any DSN) by configuration; migration path is logical replication or `pg_dump`/`pg_restore` into the target (per-silo or whole instance), rehearsed once per release in the nightly job against a throwaway RDS/Postgres container. Nightly dump to S3 means the data is never only at Neon.
- **R10 Taxes, support plans, domain, CI, AI (Bedrock) and labour are not in any number.** Free-plan tenants can be abused (spam, bots); the poll floor and 250-issue cap bound it.
- **R11 Competitor facts** read once on Nov 20 2026; Atlassian, Asana and YouTrack prices partly UNVERIFIED (pages render in JS). Reconfirm before publishing a price list.

## 7. Calculator specification
**Inputs:** `company_type` (dev|support), `shape` (dedicated|pooled|silo), `size` (users or agents), `customers_per_agent`, `tickets_per_agent` (150), `companies_sharing` C, `poll_s` (5), `hidden_poll_s` (60), activity profile (dau, hours, days, visible), `login_rate` (customers with accounts), `db_choice` (neon_launch|neon_scale|rds_micro|rds_small|auto; default `neon_launch` dedicated, `neon_scale` pooled hosted), `waf`, `cloudfront_api`, `plan`, `price_per_seat`, `seat_policy` (P0|P1|P2|P3), `region_price_table`.

**Formulas (monthly):**
- `polls = users x dau x (hours x days x vis x 3600 / poll_s + hours x days x (1 - vis) x 3600 / hidden_poll_s)` (support adds `tickets x 72 x 5 / poll_s`).
- `api = users x 15,000` (dev) or `tickets x 46 + agents x 3,000 + customers x 10`; `workers = users x 3,500 + 60,000 + 750 x C` (dev) or `tickets x 48 + agents x 1,500 + 60,000 + 750 x C`; `sqs = users x 15,000` or `tickets x 216 + agents x 3,000`.
- `lambda = (polls x 20 ms + api x 60 ms + workers x 150 ms) x 0.5 GB x 0.0000133334 + (polls + api + workers) x 0.20 / 1e6`.
- `apigw = (polls + api) x 1.00 / 1e6`; `ses = (mail_in + mail_out) / 1000 x 0.16`; `sqs_usd = sqs x 0.40 / 1e6`; `s3 = GB x 0.023`; `logs = max(0, requests x 0.45 KB / 1e6 - free 5 GB) x 0.50` (free only once per account); `egress = max(0, (polls x 0.5 KB + api x 4 KB) / 1e6 + 0.2 x s3 GB - 100 GB free) x 0.09`.
- Neon: `cu_hours = 730 x 0.25 + peak_hours x (tier_cu - 0.25)` (`peak_hours` 264 dedicated, 330 pooled; `tier_cu` 0.25/0.5/1/2 for micro/small/medium/large); `neon_fixed = cu_hours x rate (0.106 Launch, 0.222 Scale) + data_gb x 0.35 + 0.5 x data_gb x 0.20 + 0.50 (zone)`, `data_gb` = max(2, 0.1 x users) dedicated or 1 per company pooled; `neon_egress = max(0, (polls x 0.3 KB + api x 3 KB) / 1e6 - 500) x 0.10` per project; RDS comparison: `fixed_rds = db_hourly x 730 + max(20, GB) x 0.115 + 3.65 + 0.50`; common: `+ (waf ? 9 + 0.60 x requests/1e6 : 0)`; pooled: `per_company = (fixed + sum over the shared deployment) / C`, free allowances applied once.
- `seats(P0) = agents + customers x login_rate`; `P1 = agents`; `P2 = agents + max(0, customers - 50 x agents)/1000 x 25`; `P3 = agents + 0.05 x customers x login_rate`; `revenue = seats x price_per_seat`.
- `gross_margin = (revenue - cost - 0.029 x revenue - 0.30) / revenue`; `break_even_paying_companies = floor / (revenue_per_company - variable - card_fee)`.
- `free_capacity_i = allowance_i / requests_per_unit_i(poll_s)`.
**Outputs:** itemised monthly cost (fixed, each variable line), cost per user, per 1,000 tickets, per company; revenue and margin under the four seat policies; competitor cost for the same agents (JSM 21.50, Zendesk 19); free-quota capacity per service; break-even company count. `pricing-model.csv` materialises the scenarios (Neon default in `fixed_usd`, `total_usd_deployment`, `cost_per_company_usd`; columns `cost_per_company_neon_launch_usd`, `cost_per_company_neon_scale_usd` and `cost_per_company_rds_usd` hold the three database options; `neon_*` columns hold CU-hours, storage and egress): section `cost` (dev and support, dedicated and pooled C = 10/50/200, poll 1/2/5/10 s; all itemised columns, total, per company, revenue and margin), section `policy` (P0 to P3 vs JSM and Zendesk for login 100 % and 25 %) and section `free_cap`. It can be loaded into a spreadsheet; the formulas above reproduce each row. Hook for `dq cost estimate` (F27 section 15 / 16): it would read the same unit-price table (`tools/dq/internal/cost/prices.go`).

## 8. DECISIONS NEEDED (with defaults)
| ID | Question | Default | Impact |
|---|---|---|---|
| **D-PRC-1** | **Seat policy for customers and guests** | **DECIDED Nov 20 (owner): P0 everyone counts** (`seat_policy=all_humans`). Alternatives P1/P2/P3 stay switchable per plan with no code change; risk 4.5x / 15.6x JSM quantified in 5.5; review after six months of hosted sales | support deals |
| D-PRC-2 | Price points (5.2): Pro 8, Plus 16, Enterprise from 24, min 3 seats, 20 % annual discount | as 5.2 | all revenue |
| D-PRC-3 | Database for hosted deployments | **DECIDED Nov 20 (owner): Neon default** in all environments; dedicated on Neon Launch (~22 to 44 per month at 10 to 100 users), pooled hosted production on Neon Scale; RDS / RDS Proxy selectable. Open sub-question: PrivateLink hardened profile as the prod default or only for Enterprise (+~23 plus 0.01/GB) | security posture and floor |
| D-PRC-4 | Poll floor per plan: Free >= 10 s (new), Pro >= 5 s, Plus >= 2 s (F17 8.6a proposed 5/2/1) | as stated | Free-tier COGS |
| D-PRC-5 | Pooled tenancy default for hosted SaaS with silo for large and dedicated for Enterprise (cost 5.3) | pooled | cost and isolation (RLS only, ADR-006/F25 ban policy) |
| D-PRC-6 | Add-on prices: collab 99 per workspace per month, AI x1.3 passthrough, reports renderer 19, strict data rules about 15 per user per month, configurable (Nov 20, corrected from 49 per workspace; owner-approved Nov 21, resolved) | as stated | add-on revenue |
| D-PRC-7 | Hosting free-tier/trial tenants on OCI Always Free (one A1 VM, `cmd/server`) | **no** until legal reads OCI terms and idle-reclaim is tested; use pooled AWS at ~2 per company | engineering cost vs 2 per company |
| D-PRC-8 | Confirm current prices before any price list: Jira, Asana, YouTrack and every `U` AWS price (use `aws pricing`/Pricing API) | do it at S4 | accuracy |
| D-PRC-9 | Currency: USD only first (D-F25-1); local pricing later | USD | |
| D-PRC-10 | Idle-aware scheduler ticks so Neon Launch can scale to zero outside working hours (dedicated 10-user: ~22 down to ~11 per month; needs a tick that skips the database when nothing is due) | not built; decide after S4 measures wake latency | dedicated floor |
| D-PRC-11 | Neon plan for pooled hosted production: Scale (default, SLA/SOC 2/30-day history) vs Launch (0.3 to 3.4 per company per month cheaper, no SLA, 7-day history) | Scale | compliance and recovery window |
| D-PRC-12 | Neon region per deployment = the Lambda region (Neon has no ap-south-1; nearest is ap-southeast-1, or use `dbAccess=rds` there) | as stated | latency, residency |
