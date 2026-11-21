# S13: AES-GCM overhead on the browser database segments (strict data rules) (1.0 day, brief only, not run)

Created Nov 20 from owner decision batch 14 (D-BDB-8: strict data rules, encryption at rest with a server-issued device key; `browser-database.md` section 16, `features/F17-notifications-realtime.md` 8.9a, `features/F26-ui-shell-sync-engine.md` RULE-51 and units F26-U48..U51). Read `README.md` "Common rules" first. No AWS needed; Docker is not needed either (the unlock server is a 30-line fake). Browsers: Chromium, Firefox and WebKit through Playwright. **Not run**; the numbers in `browser-database.md` 16.9 are estimates and UNVERIFIED.

## 1. Goal
Replace the estimates of 16.9 with measurements taken in a dedicated worker on three engines: how much time encrypting and decrypting the S7 chunk segments costs at 10k, 50k and 100k issues, what 500 per-row `subtle` calls cost on a delta commit, how a `CryptoKey` crosses `BroadcastChannel` between tabs, and what the unlock round trip adds to cold open. The result decides whether per-record encryption of the overlay is acceptable or the overlay must be batched per packet, and fixes the performance gates written into F26-U51.

## 2. Hypotheses and gates
| ID | Hypothesis | Pass threshold |
|---|---|---|
| H1 | Decrypt of all segments at hydrate, 50k issues (50 records of about 183 KB, 9 MB) in a worker | added time p95 <= 60 ms on Chromium and Firefox, <= 120 ms on WebKit; cold open at 50k stays <= 0.6 s excluding the unlock round trip |
| H2 | Encrypt of 50 segments during bootstrap persist | added time p95 <= 80 ms; bootstrap persist at 50k stays within +10% |
| H3 | 500 per-row encrypt calls in one delta commit (overlay rows of about 430 B, async calls in series and `Promise.all`) | added time p95 <= 50 ms; delta commit p95 stays <= 150 ms; else switch to one record per packet |
| H4 | Throughput curve: AES-256-GCM `subtle.encrypt` and `decrypt` for 1 KB, 16 KB, 183 KB, 1 MB, 8 MB buffers | report MB/s per size and engine; flags the size where per-call overhead stops mattering |
| H5 | HKDF `deriveKey` of one generation key and `importKey` of the device key | each < 1 ms; non-extractable AES-GCM key usable in the worker |
| H6 | `CryptoKey` (non-extractable) structured-cloned over `BroadcastChannel` and `postMessage` to a second tab and a worker | works in all three engines (Safari/WebKit and Firefox are the open points, UNVERIFIED today); a clone cannot be exported |
| H7 | Re-key loop: decrypt and re-encrypt 9 MB (graceful rotation) in idle time | total <= 400 ms of worker time at 50k, no frame over 50 ms on the main thread, resumable after kill |
| H8 | Unlock round trip cost on cold open against the fake server with 50, 150 and 300 ms RTT | start-up latency added = max(0, RTT - shell and worker boot) plus decrypt; report p50 and p95 per RTT |
| H9 | `subtle` availability and speed inside the shadow-root host page and in a dedicated worker with a strict CSP (`script-src` without `unsafe-eval`) | no CSP violation; no feature gap in a secure context; document the non-secure-context behaviour (`crypto.subtle` is undefined) and the app message |
| H10 | Random 96-bit IV safety margin: number of records written per generation key in a 30-day synthetic session at 100k issues | far below 2^32 per key (per-generation keys); confirm NIST SP 800-38D wording and cite it in 16.3 |
| H11 | Memory: peak extra heap while decrypting segments (ciphertext, plaintext and decoded rows alive at once) | peak <= +20 MB at 50k; otherwise decrypt and decode segment by segment |

## 3. Method
1. Reuse the S7 prototype (`spikes-work/S7`): seed 10k, 50k and 100k issues, produce the real chunk segments (1,000 rows each), the overlay and a 20-mutation queue.
2. Add `crypto.js` (AES-256-GCM with 12-byte random IV, AAD of db, store, key and epoch, as `browser-database.md` 16.5) and a fake key server returning a fixed 32-byte device key with an artificial delay.
3. Playwright runs per engine with three warm-up and ten measured iterations each of: hydrate with and without encryption, bootstrap persist, delta commit with 100 and 500 rows, re-key, and unlock plus hydrate at three RTTs (use CDP network emulation on Chromium, a delay in the fake server on Firefox and WebKit). Machine state: loaded and unloaded, as in S7.
4. H4 runs a micro-benchmark in a worker with `performance.now()`; report medians and p95, input sizes as listed, 200 iterations.
5. H6 opens two pages of one origin and sends the key both ways; tries `key.extractable`, `exportKey` and records errors.
6. H9 serves the test page with a restrictive CSP and, separately, over plain http on a LAN IP to document the missing `subtle`.
7. Record versions of the three engines, OS, CPU model and whether the machine had hardware AES (the numbers differ by an order of magnitude without it).

## 4. Decision rule
GO (design stands, set budgets from the measurements) if H1, H2, H3 or its mitigation, H6 (on Chromium and Firefox at least) and H9 pass. If H3 fails: encrypt the overlay as one record per delta packet and update `browser-database.md` 16.4 and F26-U48. If H6 fails on an engine: that engine's second tab does its own unlock (needs the network); document it. If H1 or H2 fail on WebKit only: keep the design and set a looser WebKit budget. NO-GO only if decrypt at 50k exceeds 300 ms on Chromium, which would make strict data rules cost more than the offline start it protects; then fall back to option (b) variants or server-only mode for strict workspaces and reopen D-BDB-8.

## 5. Doc changes
`browser-database.md` 16.3 (IV wording), 16.6 and 16.9 (replace estimates, mark measured), 21 (verification table), 19 (performance gate numbers); `features/F26-ui-shell-sync-engine.md` U48 and U51 acceptance (budgets); `features/F17-notifications-realtime.md` 8.9a if the unlock timing changes the endpoint (for example returning the key inside the bootstrap manifest to save a round trip, which would need an owner decision because it couples key issuance to the manifest).

## 6. Report
`reports/S13-report.md`: numbers per gate and engine, GO or NO-GO, patches applied (recorded in `PATCH-LOG.md`). Estimated effort: 1.0 day (0.25 setup, 0.5 measurements, 0.25 report).
