Paste this as the first message of the new session (start it in <DRAQEN_ROOT>):

---
You are continuing the Draqen project (a self-hostable Linear/Jira-style tracker with a service desk; docs and a clickable mock only, no production code yet). You have zero prior context. Read these in order before doing anything:
1. <DRAQEN_ROOT>/HANDOFF.md (state, numbers, binding decisions, open decisions, AWS runbook, working rules)
2. <DRAQEN_ROOT>/docs/PLAN-FOR-REVIEW.md
3. <DRAQEN_ROOT>/docs/features/DECISIONS-ANSWERED.md (batches 1-10)
4. <DRAQEN_ROOT>/docs/spikes/README.md

Then do these steps in order, telling me briefly what you found after each:
A. Verify the state with the command list in HANDOFF section 10 (work-unit build: 1,103 units 0 problems; catalogue merge: 436 atoms, 806 events, 0 conflicts; db build: 359 tables; mock UI check: 133 tests; size under 160 KB gzip; smoke suites run separately). Report any difference from HANDOFF.
B. Fix any failing check (docs or mock only).
C. If <DRAQEN_ROOT>/docs/review-findings.md exists (Goldfish review), incorporate it: group the findings by theme, ask me the decision questions in batches of 5 (question tool), patch the docs per my answers, record them in DECISIONS-ANSWERED.md and docs/spikes/PATCH-LOG.md. Then ask the open decision lists in HANDOFF section 5 (D-DB, D-BDB, D-MC, D-PRC) the same way.
D. Run the AWS spikes per HANDOFF section 6: first confirm `aws sts get-caller-identity --profile default` is account <SPIKE_AWS_ACCOUNT_ID> (otherwise stop), region us-east-2 only (never us-west-2), CDK TypeScript in spikes-work/aws, dedicated VPC without NAT, every resource `dqspike-*` and tagged, destroy only what we create. Deliver the CDK app and load harness first (no cost), show me the `cdk diff` / resource list and the cost estimate against the caps (S4 40, S6 25, S2 confirm 8, S2b confirm 7, S9 10, S10 8 = 98 ceiling), and wait for my approval before deploying. Neon arms stay PENDING until I export NEON_API_KEY / NEON_DATABASE_URL. Load runs from an in-region EC2 via SSM. Destroy everything at the end and prove zero `dqspike-*` resources remain. Write the S4, S6, S9, S10 reports and the S2/S2b addenda.
E. Apply the doc patches per the spike verdicts (ADR-011, F00:U05, F27, F17, F26, ADR-013), update the go/no-go table in docs/spikes/README.md, log in PATCH-LOG.md, then re-run the work-unit build and catalogue merge.
F. Then propose the first build wave starting with F00:U00 (freeze platform interfaces) per docs/19-build-order.md. Do not start coding.

Rules: docs and mock only until I approve coding. No secrets in chat, files, logs or commits (follow your global agent rules file; prefer IaC; no em dashes in AWS names). Mark every unverified claim. Writers own their files; shared catalogues change through docs/catalogs/addenda then merge.py. Never touch company AWS resources other than the dqspike-* ones you create; never modify AWS profiles. No git commits or pushes (all three Draqen repos have 0 commits) without my explicit approval.
---
