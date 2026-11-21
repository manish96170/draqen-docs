# ADR-001 addendum: environments

Status: **Accepted** (rewritten Nov 20 2026 after the owner decision "Neon is the default database for all environments including production")
- **dev:** Neon (Free plan project is enough for a single developer; one branch per PR/session, copy-on-write, TTL 3 days). Local: docker compose Postgres.
- **staging:** Neon Launch (realistic seed needs more than the Free 1 GB), scale to zero outside test hours, `main` branch plus per-run branches.
- **prod:** Neon, **Scale plan** for hosted production (SLA, SOC 2, 30-day instant restore, Private Networking option), pooled project shared by all pooled companies, one project per silo company (ADR-013). Our own production region `aws-us-west-2`, DR project `aws-us-east-1`.
- **Alternatives kept selectable:** `rds`, `rds-proxy` (customer wants the database in their VPC or account, region Neon lacks such as `ap-south-1`, or a compliance rule against a third-party database), `pg` (container, single VM, on-prem).
- **Pending:** the owner has not yet created the Neon project or `NEON_API_KEY`; Neon behaviour is UNMEASURED until spike S4 (Neon arm) and S8 H14 run. Details: ADR-011 section 5, `pricing-and-cost-model.md`, F27.
- Neon facts V = read Nov 20 2026 on neon.com; free-plan limits: 100 projects, 100 CU-hours and 1 GB per project, 10 branches, 6-hour history.
