# Sanitise report (pre private push)

Counts are approximate hits in tracked files. No secret values appear here.

| Category | Action | Hits |
|---|---|---|
| AWS account id (spike briefs, HANDOFF, prompts, spikes README) | replaced by `<SPIKE_AWS_ACCOUNT_ID>`; real value kept in untracked `LOCAL-PRIVATE.md` | 12 |
| Absolute local paths | replaced by `<DRAQEN_ROOT>` / `<LOCAL_PATH>` | ~76 |
| Workspace dir name (company-style parent folder) | `<WORKSPACE>` | ~65 |
| Company issue key prefix in examples (`ENC-123`, `ENC` team) | generalised to `DQ` | ~170 |
| Company-internal script, account alias and team names | generalised (script prefix dropped, alias removed, "Demo") | ~15 |
| Customer name in import notes | "a large customer" | 4 |
| Company product/org name in docs | "Example Org" / removed | 2 |
| Global agent rules file path | "your global agent rules file" | 3 |
| Company e-mail addresses, domains | none found | 0 |
| AKIA/ASIA keys, gh tokens, sk- keys, xox tokens, private key blocks | none found | 0 |
| NEON_ values with content | none (only env var names) | 0 |
| Connection strings with credentials | none (one masked `***` example) | 0 |
| Linear/Jira workspace URLs | only public linear.app and generic `<site>.atlassian.net` | 0 |

Excluded from tracking: `draqen-ui/egm-review/**/set/` (duplicated review snapshots), `.opencode/` (local agent config with absolute paths), `spikes-work/`.

Built output (`dist/`, `node_modules/`, `test-results/`, `playwright-report/`) is gitignored in every repo.

Unresolved: none known. Owner should still skim docs for company-specific business context.
