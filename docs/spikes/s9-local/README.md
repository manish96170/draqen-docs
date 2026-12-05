# S9 local scratch (spike code and raw per-run results)

Used for `../reports/S9-local-report.md`. Everything runs against two throwaway Postgres containers named `dqs9-src` and `dqs9-dst` on a Docker network `dqs9-net` (trust auth, ports bound to 127.0.0.1 only, no secrets). Start them with the flags in `env.sh`, then:

- `sql/00_roles.sql`, `sql/setup_db.sh <container> <db> <variant>`: roles and schema (`10_schema.sql`, `11_variant.sql` replica identity A/B/C/D, `12_rls_grants.sql` FORCE RLS, fence functions), `20_gen.sql` data generator, `30_walbench.sql`, `40_verify.sql`, `50_catalog_scan.sql`.
- `h2.sh`, `h5.sh`, `h1_versions.sh`, `h4h5h7.sh`: H2 error matrix, H5 role matrix, H1 on PG 15/17, H4/H5/H7 checks.
- `harness/`: Go program `s9h` (load, router with resolver cache and pool set, publication/subscription, cut-over, rollback, abort, fallback). `run_one.sh` wraps one run; `batch*.sh` are the sequences that were run; `summ.py`, `gap.py` summarise `results/*.json`.
- `results/`: one JSON per run (the acked-write journals are not tracked) and the text logs of the H1, H2, H4, H5, H7 steps. Files `h6_*`, `h8_*`, `h10_*`, `h13_*` are the first run (weaker oracle); `v3_*` are the final H6/H8/H9 results.

Paths are relative to this folder (`<DRAQEN_ROOT>/docs/spikes/s9-local`). The harness was built with **Go 1.27.1** (that is what `harness/go.mod` requires; lower the `go` line to build with an older toolchain, untested) and `pgx` v5 (`go mod tidy`).

Revision 2: `pgflags.txt` has the container flags of the final runs (`track_commit_timestamp=on` is needed by the oracle). `batchH.sh` produced the final `v3_*` results; `h7.sh` re-ran H7. `results/superseded/` holds the `v2d_*` runs that exposed the client-clock drain bug; `results/h4h5h7_first_run_H7_superseded.txt` is the first H7 attempt whose '15 mismatching lines' were a comparison artefact (see the report). All scripts source `common.sh`, which refuses container names without the `dqs9-` prefix; `run_one.sh` cleans up only the objects of its own run.
