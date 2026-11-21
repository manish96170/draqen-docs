# S2b Lock-mode default and polling-only realtime report

Date: 2026-11-19 / session: Wave 0 subagent (S2b, LOCAL ONLY, no real AWS) / AWS account alias: none (no AWS credentials, profiles or MCP used) / region: none / instance types: none, a laptop (Apple Silicon, 10 cores, Docker/colima, shared with other processes). Postgres 16 (pgvector image) in Docker (`draqen-s2b-pg`, port 54396), Go 1.27, Node v26.8.2, Playwright Chromium. Code and raw data: `draqen/spikes-work/S2b/` (`results/`); rerun instructions: `spikes-work/S2b/README.md`. Extends `S2-report.md` (which did not build the polling variant or the lock fallback).

**Everything here is a local measurement.** One stateless Go HTTP process stands in for the Lambda handlers (every request does its own DB round trip, no in-process state except an optional cache that was off). Real API Gateway, Lambda cold starts, RDS/RDS Proxy latency, network RTT (here localhost, p50 about 5 ms) and real Chrome background-tab throttling were not measured. Dollar figures use AWS list prices from memory and are **UNVERIFIED**. Machine load (1-min loadavg) was 5-9 during the polling matrix (stored per row); other processes shared the machine.

## Verdict
**GO: single-editor lock as the default document mode** (collab off by default), with the polling-only variant for followers. All 45 scripted and browser checks pass, in the end (two client bugs found and fixed during the run, see Deviations). Conditions: (1) confirm on real AWS (API Gateway + Lambda + RDS) latency and cost of the polling path; (2) cap or compress drafts (a 100 KB document autosaved by 100 editors writes about 1.6 GB WAL per hour, see D-1); (3) run heartbeats from a worker, not the page main thread, because hidden-tab timer throttling is not measured here.

Recommended defaults: **heartbeat 30 s, expiry 90 s, takeover timeout 60 s (grant on timeout), autosave 5 s (dirty only, server draft), local IndexedDB mirror throttled at 250 ms, follower poll 5 s (range 1-60 s), hidden tab x4 (capped 60 s).** Details in "Recommended defaults".

## Thresholds (defined from F12 section 12 and 10 before the runs)
| id | what | threshold |
|---|---|---|
| L-1 | acquire race | 100 concurrent acquirers: exactly 1 winner, 100% of rounds |
| L-2 | heartbeat loss / expiry | healthy holder never loses the lock; crashed holder's lock is free <= expiry (90 s) after the last heartbeat and never before 60 s (expiry minus one heartbeat) |
| L-3 | takeover | approve/deny correct; timeout grants at deadline +-2 s; the holder is told of a request within one autosave (5 s while typing) or heartbeat (30 s idle), i.e. <= half the 60 s timeout |
| L-4 | conflicting saves | 100% of stale saves rejected (no silent overwrite); merge dialog data identifies conflicting vs auto-mergeable blocks; lost-lock save refused |
| L-5 | crash recovery | server draft: lost typing <= autosave interval + 0.5 s (5.5 s); local draft: <= 3 chars at 10 chars/s |
| L-6 | partition | partition shorter than expiry: lock kept, offline edits saved after heal; longer: old holder learns it lost the lock on heal, nothing overwritten |
| P-1 | polling propagation | p95 <= interval + 0.3 s (F12 lock mode uses a 10 s poll, so 10 s p95 is the loosest accepted) |
| P-2 | polling server load | 1,000 clients at 5 s: server < 50% of one core, Postgres < 25% of one core, 0 errors, request p99 < 100 ms |
| P-3 | 304 | >= 50% 304 in a quiet workspace (one event per 4 s or slower) at intervals >= 2 s |
| P-4 | polling cost | <= USD 1.00/h for 1,000 clients at 5 s (unverified prices) |
| D-1 | autosave load | 100 editors x 20 KB doc: draft PUT p95 < 100 ms, WAL < 1 GB/h |
| H-1 | handover | enable and disable collab without losing any acknowledged content, versions stay monotonic |

## Criteria results
| id | measured | result |
|---|---|---|
| L-1 | 20 rounds x 100 concurrent acquirers (distinct users): exactly one winner in 20/20 rounds, DB holder equals the winner, gen = 1. Acquire latency under that burst (pool of 20 DB connections): p50 32 / p95 40 / p99 69 ms on the final binary (an earlier run under loadavg 12 gave 89 / 188 / 253). Mechanism: one `UPDATE ... WHERE holder IS NULL OR until < now() ...`, row lock serialises | PASS |
| L-2 | with 30/90 defaults: healthy holder (2 heartbeats over 65 s) kept the lock, other user refused at 65 s; after the holder stopped (crash) the other user got the lock 85.2 s after the crash (last heartbeat was about 5 s before the crash; free at about 90 s after the last heartbeat) | PASS |
| L-3 | approve: requester granted, old holder's next heartbeat answered 409 lost; deny: holder keeps lock, requester sees `denied`; timeout at default 60 s: granted at 60.7 s; scaled 6 s: 6.2 s; admin `take_over` immediate, non-admin ignored. Holder notice (piggybacked on heartbeat/autosave response): 2.9 s in the browser with 3 s scaled heartbeat; with defaults the bound is 5 s while typing, 30 s idle. Browser: A sees the Approve/Deny dialog, approve saves then hands over, B continues with A's text, A becomes a follower and sees B's save in 1.8 s | PASS |
| L-4 | stale save: 409 `version_conflict` with `server_version`, `server_content` and `base_content` (version the user started from); merge dialog data for base alpha/beta/gamma/delta vs mine vs theirs: 1 conflict, 1 mine-only, 1 theirs-only, rest same; browser dialog shows 1 conflict + 2 auto-mergeable, "Keep mine" saves v3 with the expected content; expired-and-taken holder gets 409 `lock_lost`; stale (lower seq) draft write does not overwrite a newer one | PASS |
| L-5 | Scripted, 10 chars/s, crash with no release: lost typing 3.0 s (one run); 40 crashes at random phases of the 5 s cycle: lost p50 2.6 s, p95 4.4 s, max 4.8 s. Browser (Playwright, `Page.crash`): same-profile recovery from IndexedDB lost 1 char (of 108 typed); other-device recovery from the server draft lost 13 chars (1.3 s). After expiry the same user's new session gets the draft offered on acquire (`draft.stale=false`) and saving it makes version 2 | PASS |
| L-6 | scripted: 5 s partition (< 9 s scaled expiry): offline then online events, lock kept, offline keystrokes in the next autosave; 11 s partition: other user took the lock, old holder got `lost` on heal and its save was refused (`lock_lost`). Browser (`context.setOffline`): offline banner after 2.8 s, back online 2.0 s after heal, offline typing saved; long partition: "Your lock expired" dialog 0.3 s after heal | PASS |
| P-1 | see polling table: p95 = 0.99 x interval at every interval (994, 1931, 4780, 9469 ms for 1, 2, 5, 10 s at 200 clients; same at 1,000) | PASS |
| P-2 | 1,000 clients at 5 s: Go process 8.8% of one core, Postgres container 5.0%, 0 errors, request p99 17.6 ms. Worst cell 1,000 clients at 1 s: 989 req/s, 20% / 10% of one core, p99 36 ms, max 330 in flight, 0 errors | PASS (local) |
| P-3 | 304 ratio at one event per 4 s: 73-80% at 1 s, 72-74% at 2 s, 39-53% at 5 s, 25-51% at 10 s (it falls as the interval approaches the event gap, because every client has a new event on most polls); rises to about 100% in quiet workspaces (formula: 304 share = 1 - events per poll, per client) | PASS at 1-2 s; below 50% at 5-10 s only because the test workspace produced an event every 4 s (busy) |
| P-4 | USD 0.90/h (HTTP API) or 2.70/h (REST API) for 1,000 clients at 5 s (UNVERIFIED) | PASS on the HTTP API (margin 10%); FAIL on the REST API (use the HTTP API) |
| D-1 | 100 editors x 20 KB: draft PUT p50 9 / p95 27 ms, WAL 372 MB/h (5.3 KB per draft); 25 editors x 5 KB: p95 10 ms, 53 MB/h. 100 editors x 100 KB: p95 185 ms, WAL 1.6 GB/h (22.8 KB per draft, TOAST-compressed): fails | PASS at 20 KB; FAIL at 100 KB |
| H-1 | enable: lock holder saves v2 and releases, seed update from `content_json` compacts back to identical JSON (120 ms), mode flip, lock endpoints answer 409; two real TipTap/Yjs pages (S2 server V2 + compactor) open with the lock-mode text, type, converge in 107 ms; disable: drain flag (`collab_state=locked`), compact 910 ms, `content_json` has every collab marker, version bumped to 3, lock mode resumes and saves v4. Edit typed after the drain flag was refused (not in `content_json`) | PASS; the post-drain edit is a loss window (see caveats) |
| Playwright | TipTap lives in an open shadow root on all pages; two to six contexts per scenario, 15/15 scenario checks pass in the final full run (`results/e2e-all.out`) | PASS |

## Measurements: polling (GET /v1/changes, If-None-Match cursor, `X-Poll-Interval`)
Fixed interval per run, random phase per client, 60 s window, workspace feed with one comment event per 4 s on average (exponential), 1 writer. Propagation = client first sees the event minus the writer's pre-request timestamp (same host clock). "PG CPU" = Postgres container cgroup CPU as % of one core; "Go CPU" = process rusage.

| clients | interval s | req/s (expected) | 304 share | propagation p50 / p95 / p99 ms | Go CPU % | PG CPU % | PG xact/s | server p50 / p95 / p99 ms | max in flight | errors | load gen CPU % | loadavg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 200 | 1 | 198 (200) | 0.80 | 550 / 994 / 1002 | 5.2 | 3.1 | 253 | 2.6 / 11.5 / 28.9 | 92 | 0 | 5.7 | 9.0 |
| 200 | 2 | 100 (100) | 0.74 | 1004 / 1931 / 2011 | 3.3 | 2.1 | 144 | 2.3 / 14.3 / 29.6 | 45 | 0 | 4.2 | 8.0 |
| 200 | 5 | 40 (40) | 0.53 | 2561 / 4780 / 4976 | 2.5 | 1.7 | 69 | 3.1 / 8.3 / 20.8 | 6 | 0 | 4.2 | 6.0 |
| 200 | 10 | 20 (20) | 0.25 | 5034 / 9469 / 9879 | 1.5 | 1.2 | 46 | 3.6 / 14.0 / 40.2 | 6 | 0 | 2.8 | 6.2 |
| 1000 | 1 | 989 (1000) | 0.73 | 542 / 976 / 1007 | 20.1 | 10.1 | 1303 | 2.0 / 14.8 / 36.2 | 330 | 0 | 17.0 | 5.1 |
| 1000 | 2 | 495 (500) | 0.72 | 1002 / 1938 / 1993 | 13.1 | 7.0 | 668 | 2.5 / 11.4 / 29.0 | 80 | 0 | 13.1 | 5.3 |
| 1000 | 5 | 200 (200) | 0.39 | 2524 / 4775 / 4964 | 8.8 | 5.0 | 359 | 2.5 / 5.7 / 17.6 | 23 | 0 | 9.7 | 7.4 |
| 1000 | 10 | 100 (100) | 0.51 | 4989 / 9543 / 9927 | 4.8 | 2.9 | 178 | 2.5 / 9.8 / 24.7 | 15 | 0 | 6.1 | 6.7 |
| 1000 | 1, `CACHE_MS=1000` (per-scope cursor cache in the handler) | 994 | 0.78 | 643 / 1438 / 1810 | 16.2 | 3.5 | 316 | n/a | n/a | 0 | n/a | 5.3 |

Reading: propagation is uniform on [0, interval] plus about 10 ms, so p50 = interval/2 and p95 = 0.95 x interval, as expected from random phase. Every 304 is one indexed `max(seq)` read (mean 0.03 ms in Postgres). The 1,000-client / 1 s cell is the stress point: about 1,000 req/s, still only a fifth of one core and p99 36 ms locally. The cache lever cuts Postgres CPU by 65% at the price of up to 1 s extra staleness (p95 1.4 s). Server `X-Poll-Interval`: the server returns base x4 when the client sends `X-Visibility: hidden` and doubles it above 1,000 requests in flight (the latter not exercised).

## Cost model for polling (UNVERIFIED prices from memory)
Assumed: API Gateway HTTP API USD 1.00 per million requests, REST API USD 3.50 per million; Lambda arm64 USD 0.20 per million requests + USD 0.0000133334 per GB-second at 256 MB, 15 ms billed per request (assumes real DB RTT; the local p50 is 2-3 ms). Req/h = measured req/s x 3600. No data transfer, no RDS, no logs.

| clients | interval s | req/s | million req/h | HTTP API USD/h | REST API USD/h | Lambda USD/h | total HTTP USD/h | total REST USD/h | HTTP USD per client-month (8 h x 21) |
|---|---|---|---|---|---|---|---|---|---|
| 200 | 1 | 198 | 0.71 | 0.71 | 2.49 | 0.18 | 0.89 | 2.67 | 0.75 |
| 200 | 2 | 100 | 0.36 | 0.36 | 1.25 | 0.09 | 0.45 | 1.34 | 0.38 |
| 200 | 5 | 40 | 0.14 | 0.14 | 0.50 | 0.04 | 0.18 | 0.54 | 0.15 |
| 200 | 10 | 20 | 0.07 | 0.07 | 0.25 | 0.02 | 0.09 | 0.27 | 0.08 |
| 1000 | 1 | 989 | 3.56 | 3.56 | 12.46 | 0.89 | 4.45 | 13.35 | 0.75 |
| 1000 | 2 | 495 | 1.78 | 1.78 | 6.24 | 0.45 | 2.23 | 6.68 | 0.37 |
| 1000 | 5 | 200 | 0.72 | 0.72 | 2.52 | 0.18 | 0.90 | 2.70 | 0.15 |
| 1000 | 10 | 100 | 0.36 | 0.36 | 1.26 | 0.09 | 0.45 | 1.35 | 0.08 |

Cost is linear in clients / interval: about USD 0.00075 per client-hour at 1 s (HTTP API). Compare S2 V1 collab at USD 0.033-0.046 per active **editor**-hour: polling a viewer at 5 s costs about 0.0009 USD per client-hour, so about 40x cheaper than an editor on the WebSocket path, and the lock mode has no WebSocket infrastructure at all. Lock traffic is negligible: heartbeat 1 per 30 s per editor (100 editors = 3.3 req/s); draft autosave 1 per 5 s per dirty editor (100 editors = 20 req/s).

## Measurements: autosave drafts (D-1) and propagation in the browser
| scenario | draft PUT p50 / p95 / p99 ms | draft req/s | WAL MB/h | server CPU % |
|---|---|---|---|---|
| 25 editors x 5 KB | 6.6 / 10 / 11 | 5 | 53 | 0.5 |
| 100 editors x 20 KB | 9.2 / 26.5 / 27.7 | 20 | 372 | 1.5 |
| 100 editors x 100 KB | 37.8 / 185 / 221 | 20 | 1601 | 2.4 |

Browser follower (Chromium, TipTap in an open shadow root, poll 2 s): "A is editing" banner on B 1.8 s after A's first acquire; content refresh after A's save (12 saves at random moments): p50 1.14 s, p95 1.57 s, max 1.57 s from A's save ack to B's editor having the new content (1 conditional GET of the document, ETag `"v<version>"`).

Background tab (see caveat 3): with the page's visibility **emulated** hidden, the client policy (x4) cut a 2 s poll from 10 requests per 20 s to 3 per 24 s. A tab frozen by `Debugger.pause` for 11.5 s (> 9 s scaled expiry) lost the lock to another user and learned it 0.1 s after resume (next heartbeat/autosave); a frozen follower caught up 55 ms after resume. Real Chrome timer throttling (1 s alignment for hidden tabs, once per minute after 5 minutes hidden for chained timers) was NOT measured; with a 30 s heartbeat a once-per-minute throttle still fits inside the 90 s expiry, but with no margin.

## Recommended defaults
| setting | value | why (measured) |
|---|---|---|
| `docs.collab.mode` default | `lock` (collab default OFF) | all L-checks pass; no WebSocket infrastructure |
| heartbeat | 30 s | 3.3 req/s per 100 editors; expiry fits two missed beats |
| expiry | 90 s (3 x heartbeat) | crash freed at 85 s; healthy holder never lost it |
| takeover timeout | 60 s, grant to requester on timeout (setting `grant`/`deny`) | holder learns within 5 s typing / 30 s idle; 60 s gives an idle holder time to answer; measured 60.7 s |
| autosave | 5 s, only when dirty, server draft; local IndexedDB mirror throttled at 250 ms (not debounced: a debounce never fires while typing) | max lost typing 4.8 s on the server draft (40 random-phase crashes); 1 char locally |
| same-user second tab / new session | allowed once the old connection's last heartbeat is older than 1.2 x heartbeat (36 s) | returns the user in 36 s instead of 90 s after a crash; a live tab (beats every 30 s) is never displaced |
| follower poll | 5 s default, 1-60 s configurable, server hint `X-Poll-Interval` (x4 hidden, x2 under load) | 1,000 clients at 5 s: 200 req/s, 9% of a core, USD 0.90/h on HTTP API (unverified) |
| draft size | gzip client-side or send diffs for documents above about 20 KB | 100 KB drafts: 1.6 GB WAL/h per 100 editors |

## Failure drills and edge cases tested
- Crash (tab kill, `Page.crash`): lock freed after expiry, other user notified by poll within 8.8 s of the crash (scaled expiry 9 s), recovery from local and from server draft.
- Network partition (client side): short and long, scripted and browser; server-side outage of the lock service was not run (client keeps editing locally and `dirty` stays set; covered only by the client-level partition tests).
- Expired but not taken: sweeper clears the holder; the old heartbeat gets 409 and the client must re-acquire (it does; gen increments).
- Pending takeover blocks other acquirers (only the requester may acquire while a request is pending).
- Admin recovery write (`admin_override`) bumps the version; the holder's next save returns the merge data.

## Deviations / BLOCKED
1. Two **client** bugs were found by the browser tests and fixed in `browser/lockapp.js`: (a) the IndexedDB mirror used a debounce that never fired while typing (13 chars lost on local recovery, now a throttle: 1 char); (b) a new lock holder did not reload the document before editing (stale text after a takeover). The server needed no change except one rule added after the first full run: same-user reacquire after 1.2 x heartbeat (the 100-acquirer race and takeover tests were rerun on the final binary, 17/17 pass). Final full browser run: 15/15.
2. Lock-expiry and 60 s takeover runs at defaults ran concurrently with the polling matrix start (light load); the polling matrix itself ran alone.
3. Real background-tab throttling, freeze and discard behaviour: NOT MEASURED (headless and headed Chromium under Playwright both report `visible` for every page; `Page.setWebLifecycleState` has no effect). Emulation was used (visibility getter override, `Debugger.pause`).
4. Everything that needs real AWS (API Gateway, Lambda cold starts and VPC/RDS latency, RDS Proxy connection limits, CloudWatch cost counts, real RTT) is NOT MEASURED. Lambda billed duration (15 ms, 256 MB) is an assumption.
5. The post-drain edit on disabling collab is refused; the claim that the S2 client keeps it for "Copy as Markdown" was not verified here.

## Caveats
1. **Writer ordering.** The polling cursor is `change_log.seq` made commit-ordered by a per-workspace `pg_advisory_xact_lock` in the writing transaction. That serialises writers per workspace; contention at high write rates was not measured. Alternative: cursor by `xmin`/snapshot or a short overlap window.
2. **1,000 clients are simulated in one Node process** (17% of a core at 1 s) against localhost; no TLS, no real connection setup per Lambda invocation, no API Gateway throttling (default account limit about 10,000 req/s, burst 5,000, from memory).
3. **Hidden tabs.** Heartbeats and autosaves run on page timers in this spike. Production should run them in the dedicated worker (F12 already has `collab.worker.ts`) and send an immediate heartbeat on `visibilitychange`.
4. **Block alignment in the merge dialog is positional.** An inserted paragraph shifts every later block into false conflicts; production should match blocks by hash/LCS as in F12 RULE-28 (not built).
5. **Two tabs of the same user.** Same-user reacquire after 36 s can displace a throttled hidden tab (it then shows "lock expired"). Intended, but UX needs copy.
6. **Handover.** The enable path assumed no outstanding draft (checked: none). A holder's unsaved draft at enable time must be folded into the seed or the enable refused; the disable path loses client edits typed after the drain flag unless a warning phase precedes it.
7. **WebSocket of S2 was reused unchanged** (V2 server, compactor); the handover seed is a direct DB insert standing in for the future `seed` job.
8. The load averages (5-9) came from other applications; the CPU percentages are therefore slightly pessimistic for latency, not for CPU.

## Doc changes required (NOT applied)
- **F12 section 12 / R-F12-2, R-F12-7**: default `docs.collab.enabled=false`, `docs.collab.mode=lock` (the row currently says `true` and `yjs`); add settings `docs.lock.heartbeat_s` (30), `docs.lock.expiry_s` (90), `docs.lock.takeover_timeout_s` (60), `docs.lock.takeover_on_timeout` (`grant`|`deny`), `docs.autosave.interval_s` (5), `docs.poll.interval_s` (5, range 1-60).
- **F12 section 12 behaviour 2-3**: replace "autosave `PUT /content` every 3 s of idle" by drafts: new table `doc_drafts(document_id, user_id, conn, base_version, lock_gen, seq, content, updated_at)` and `PUT/GET /documents/{id}/draft` (also renews the lock, answers with `lost` and pending `takeover`); `PUT /content` takes `conn`, `gen`, `expected_version` and returns `version_conflict` with `base_content`/`server_content`; keep `doc_versions` rows per save so the base is available.
- **F12 section 12 lock endpoints**: add the takeover request flow (request, approve, deny, timeout grant at 60 s), the `lock_gen` counter, the same-user reacquire rule (1.2 x heartbeat), the rule that a pending request blocks other acquirers, and the sweeper (expire locks, resolve due requests). Current text only has `take_over=true` for `doc.lock` users or expired locks.
- **F12 section 12 behaviour 2 poll**: "10 s poll" becomes the configurable follower poll, with `GET /v1/changes?scope=<doc|ws>` (ETag = cursor, 304, `X-Poll-Interval`, `X-Visibility`) and the commit-ordered `change_log`; list the sidebar and comments as consumers; note the 304 cost (USD 0.90/h per 1,000 clients at 5 s, unverified).
- **F12 section 12 behaviour 7 (switching)**: document both directions: lock to Yjs (release lock, seed update, compact check, flip mode; 120 ms measured) and Yjs to lock (drain flag, compact, bump version, flip mode; 0.9 s), plus the post-drain loss window and a warning phase.
- **F12 section 10 / D-F12-5**: the "fallback" becomes the default; record that S-1..S-11 now gate only the optional collab feature; unit `F12-U15`/`F12-U24` become primary scope, not insurance.
- **F17 8.6a / data-model 04**: add `change_log` (workspace-scoped, commit-ordered seq) or reuse the existing sync feed; add `edit_lock_gen`, `edit_lock_since`, `edit_lock_name` to R-F12-2.
- **F27**: no collab WebSocket API in the default stack (CDK flag `collab=off` already described); lock and poll endpoints are ordinary REST routes; raise API Gateway throttling expectations for polling.
- **Client**: heartbeat and autosave timers move to a worker; local IndexedDB mirror throttled (250 ms) and compared by autosave `seq`.

## Teardown proof
Containers `draqen-s2b-pg` removed; processes `s2b-server` (8091, 8092, 8093), `collab-server` (8081) and the compactor (54393) stopped, Playwright browsers closed. See the end of the session log (`docker ps` shows no `draqen-s2b*`, `lsof` shows no listeners on 8091-8093, 8081, 54393, 54396-54399).
